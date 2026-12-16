"""Scheduler fault injection is synthetic; adapter smoke uses a real worker."""
import asyncio
from uuid import uuid4

import pytest

from backend.app.contracts.engines import BINDINGS, EngineRequest
from backend.app.orchestration.assets import Assets, check_signature
from backend.app.orchestration.compiler import compile_plan
from backend.app.orchestration.dependencies import ordered, resolve
from backend.app.orchestration.executor import TaskFailure
from backend.app.orchestration.models import Dependency, ExecutionPlan, Invocation, Limits, Recovery, Task, TaskRecord
from backend.app.orchestration.orchestrator import execute_plan
from backend.app.orchestration.registry import registry, validate_snapshot, verify_snapshot
from backend.app.orchestration.resources import Resources
from backend.app.orchestration.scheduler import run
from backend.app.orchestration.tracking import transition
from experiments.orchestration_demo import prepare


def task(snapshot, job, name, cap="simulation_specification", deps=(), standby=False, args=None):
    entry = snapshot.entries[cap]
    engine, kind, output = BINDINGS[cap]
    payload = {"states": [f"state_{i}" for i in range(4)]} if kind == "simulation" else {
        "representation": "animation" if cap == "animation_specification" else "screen_content",
        "description": "Counter"}
    req = EngineRequest.model_validate({"contract_version": "1.0.0", "request_id": "req_" + name,
        "job_id": job, "engine_id": engine, "capability": cap, "payload": {"kind": kind, **payload},
        "constraints": {"max_attempts": 2}, "output_kind": output, "trace_id": "trace_test"})
    return Task(task_id=req.request_id, request=req, arguments=args or {}, dependencies=list(deps),
                resource=entry.resource, timeout_seconds=entry.timeout_seconds, max_attempts=2,
                validation=entry.validation, standby=standby)


def plan_for(snapshot, job, tasks, **kw):
    return ExecutionPlan(run_id=uuid4(), job_id=job, plan_id="plan_test", snapshot_id=snapshot.snapshot_id,
                         policy_version="1.0.0", tasks=tasks, limits=Limits(backoff_seconds=0), **kw)


def dep(name, kind="data"):
    return Dependency(task_id="req_" + name, kind=kind)


def test_snapshot_reference_and_runtime():
    reference, live = registry(True), registry()
    assert len(reference.entries) == 18
    validate_snapshot(reference)
    validate_snapshot(live)
    verify_snapshot(live)
    altered = live.model_copy(deep=True)
    altered.entries["code_trace"].maturity = "verified"
    with pytest.raises(ValueError):
        validate_snapshot(altered)


def test_decision_consumes_snapshot_and_compiles():
    decision, plan, snapshot = prepare()
    assert decision.capability_snapshot_id == snapshot.snapshot_id
    assert len(plan.tasks) == 10 and not plan.unresolved
    assert len(ordered(plan.tasks)) == 10
    with pytest.raises(ValueError):
        compile_plan(decision, registry(True), {}, uuid4())


def test_missing_invocations_are_unresolved():
    decision, _, snapshot = prepare()
    plan = compile_plan(decision, snapshot, {}, uuid4())
    assert not plan.tasks and plan.unresolved


def test_graph_rejects_cycles_and_undeclared_data():
    s, job = registry(), uuid4()
    a = task(s, job, "a", deps=[dep("b")])
    b = task(s, job, "b", deps=[dep("a")])
    with pytest.raises(ValueError, match="cycle"):
        ordered([a, b])
    with pytest.raises(ValueError):
        ordered([a])
    with pytest.raises(ValueError):
        ordered([task(s, job, "a", args={"x": {"$ref": "req_missing"}})])
    with pytest.raises(ValueError):
        ordered([a, a])
    with pytest.raises(ValueError, match="producer output field"):
        ordered([task(s, job, "producer"), task(s, job, "consumer", deps=[dep("producer")],
                 args={"x": {"$ref": "req_producer", "path": ["nonexistent"]}})])
    with pytest.raises(ValueError, match="does not produce assets"):
        ordered([task(s, job, "producer"), task(s, job, "consumer", deps=[dep("producer")],
                 args={"x": {"$asset": "req_producer"}})])
    with pytest.raises(ValueError, match="Incompatible producer"):
        ordered([task(s, job, "producer"), task(s, job, "consumer",
                 deps=[dep("producer")], args={"bits": {"$ref": "req_producer", "path": ["counter"]}})])


def test_retry_blocking_and_independent_continuation(tmp_path):
    s, job = registry(), uuid4()
    tasks = [task(s, job, "retry"), task(s, job, "bad"),
             task(s, job, "blocked", deps=[dep("bad")], args={"x": {"$ref": "req_bad"}}),
             task(s, job, "good", deps=[dep("retry")], args={"x": {"$ref": "req_retry", "path": ["counter"]}})]
    calls = []
    async def injected(t, args, assets, n, *_):
        calls.append((t.task_id, n))
        if t.task_id == "req_retry" and n == 1:
            raise TaskFailure("transient")
        if t.task_id == "req_bad":
            raise TaskFailure("invalid_input")
        if t.task_id == "req_good":
            assert args["x"] == 42
        return {"data": {"counter": 42}, "assets": [], "validation": ["test"]}
    assets = Assets(tmp_path, uuid4(), job, Limits())
    report, _ = asyncio.run(run(plan_for(s, job, tasks), s, assets, executor=injected))
    assert report.status == "partial"
    assert len(report.tasks["req_retry"].attempts) == 2
    assert report.tasks["req_retry"].attempts[0].retry_scheduled
    assert not report.tasks["req_retry"].attempts[1].retry_scheduled
    assert report.tasks["req_bad"].state == "failed"
    assert report.tasks["req_blocked"].state == "blocked"
    assert report.tasks["req_good"].state == "succeeded"
    assert ("req_blocked", 1) not in calls
    assert (assets.root / "manifest.json").is_file()


def test_retry_exhaustion_does_not_retry_invalid_input(tmp_path):
    s, job = registry(), uuid4()
    async def injected(*_):
        raise TaskFailure("transient")
    assets = Assets(tmp_path, uuid4(), job, Limits())
    report, _ = asyncio.run(run(plan_for(s, job, [task(s, job, "retry")]), s, assets, executor=injected))
    assert report.status == "failed" and len(report.tasks["req_retry"].attempts) == 2


def test_recovery_allows_order_only_and_blocks_incompatible_data(tmp_path):
    s, job = registry(), uuid4()
    tasks = [task(s, job, "original", "animation_specification"),
             task(s, job, "fallback", "screen_content", standby=True),
             task(s, job, "ordered", deps=[dep("original", "order")]),
             task(s, job, "data", deps=[dep("original")], args={"x": {"$ref": "req_original"}})]
    recovery = Recovery(original="req_original", replacement="req_fallback", operation="animation",
                        method="text", preserves_objective=True, rationale="Authored static alternative")
    async def injected(t, *_):
        if t.task_id == "req_original":
            raise TaskFailure("engine")
        return {"data": {}, "assets": [], "validation": ["test"]}
    assets = Assets(tmp_path, uuid4(), job, Limits())
    report, _ = asyncio.run(run(plan_for(s, job, tasks, recoveries=[recovery]), s, assets, executor=injected))
    assert report.tasks["req_original"].recovered_by == "req_fallback"
    assert report.tasks["req_fallback"].state == "succeeded"
    assert report.tasks["req_ordered"].state == "succeeded"
    assert report.tasks["req_data"].state == "blocked"


def test_cancellation_and_resource_exclusivity(tmp_path):
    async def scenario():
        s, job = registry(), uuid4()
        cancel = asyncio.Event()
        async def slow(*_):
            cancel.set()
            await asyncio.sleep(10)
            return {}
        assets = Assets(tmp_path, uuid4(), job, Limits())
        report, _ = await run(plan_for(s, job, [task(s, job, "slow")]), s, assets, cancel, slow)
        assert report.status == "cancelled" and report.tasks["req_slow"].state == "cancelled"
        resources = Resources(2)
        async with resources.reserve("render"):
            assert resources.heavy and resources.active == 1
        assert resources.active == 0
    asyncio.run(scenario())


def test_state_transitions_are_terminal():
    record = TaskRecord(task_id="req_test")
    transition(record, "ready")
    transition(record, "running")
    transition(record, "failed")
    with pytest.raises(ValueError):
        transition(record, "succeeded")


def test_asset_isolation_and_path_checks(tmp_path):
    job = uuid4()
    a = Assets(tmp_path, uuid4(), job, Limits())
    b = Assets(tmp_path, uuid4(), job, Limits())
    src = tmp_path / "notes.txt"
    src.write_text("Notes")
    a.register_source("src_notes", src)
    with pytest.raises(ValueError):
        a.register_source("../escape", src)
    with pytest.raises(FileNotFoundError):
        b.prepare("req_test", 1, {"src_notes"})
    assert not (b.root / "tasks/req_test/1").exists()
    bad = tmp_path / "bad.png"
    bad.write_text("not an image")
    class Meta:
        media_format = "png"
        size_bytes = bad.stat().st_size
    with pytest.raises(ValueError):
        check_signature(bad, Meta())


def test_real_worker_and_output(tmp_path):
    s, job = registry(), uuid4()
    t = task(s, job, "logic", args={"gate": "and", "bits": 2, "ticks": 4})
    report, results = asyncio.run(execute_plan(plan_for(s, job, [t]), s, tmp_path))
    assert report.status == "success"
    assert results["req_logic"]["data"]["truth_table"][-1] == [1, 1, 1]
    assert "contract" in report.tasks["req_logic"].attempts[0].validation


def test_unavailable_and_invalid_input_do_not_retry(tmp_path):
    s, job = registry(), uuid4()
    t = task(s, job, "logic", args={"bits": 100})
    report, _ = asyncio.run(execute_plan(plan_for(s, job, [t]), s, tmp_path))
    assert report.tasks["req_logic"].failure == "invalid_input"
    assert len(report.tasks["req_logic"].attempts) == 1


def test_runtime_unavailability_and_resolution(monkeypatch):
    from backend.app.orchestration import registry as inventory
    from backend.app.orchestration.resolution import resolve_capability
    live = inventory.registry()
    t = task(live, uuid4(), "logic")
    monkeypatch.setattr(inventory, "dependency_present", lambda _: False)
    missing = inventory.registry()
    assert missing.snapshot_id != live.snapshot_id
    voice = missing.entries["narration_specification"]
    assert voice.maturity == "partial" and not voice.available and voice.missing_dependencies
    engine, kind, output = BINDINGS["narration_specification"]
    request = EngineRequest.model_validate({"contract_version": "1.0.0", "request_id": "req_voice",
        "job_id": t.request.job_id, "engine_id": engine, "capability": "narration_specification",
        "payload": {"kind": kind, "language": "en-US", "content": "Hello"},
        "constraints": {}, "output_kind": output, "trace_id": "trace_test"})
    assert resolve_capability(request, missing)["selected"] is None
    assert resolve_capability(request, live)["selected"] == "narration_specification"
    with pytest.raises(ValueError, match="stale"):
        inventory.verify_snapshot(live)


def test_worker_timeout_cleans_attempt(tmp_path):
    s, job = registry(), uuid4()
    t = task(s, job, "logic", args={"gate": "and", "bits": 2, "ticks": 4})
    t.timeout_seconds = 0.01
    t.max_attempts = 1
    report, _ = asyncio.run(execute_plan(plan_for(s, job, [t]), s, tmp_path))
    assert report.tasks["req_logic"].failure == "timeout"
    assert not (tmp_path / str(report.run_id) / "tasks/req_logic/1").exists()


def test_untrusted_trace_never_runs(tmp_path):
    s, job = registry(), uuid4()
    engine, kind, output = BINDINGS["code_trace"]
    req = EngineRequest.model_validate({"contract_version": "1.0.0", "request_id": "req_trace",
        "job_id": job, "engine_id": engine, "capability": "code_trace",
        "payload": {"kind": kind, "code": {"language": "python", "text": "print(1)", "purpose": "test"}},
        "constraints": {}, "output_kind": output, "trace_id": "trace_test"})
    entry = s.entries["code_trace"]
    t = Task(task_id=req.request_id, request=req, resource=entry.resource,
             timeout_seconds=entry.timeout_seconds, max_attempts=1)
    report, _ = asyncio.run(execute_plan(plan_for(s, job, [t]), s, tmp_path))
    assert report.tasks["req_trace"].failure == "unsafe"
    assert not (tmp_path / str(report.run_id) / "tasks/req_trace/1").exists()


def test_unsupported_math_and_legacy_source_rejected(tmp_path):
    s, job = registry(), uuid4()
    engine, kind, output = BINDINGS["math_calculation"]
    req = EngineRequest.model_validate({"contract_version": "1.0.0", "request_id": "req_math",
        "job_id": job, "engine_id": engine, "capability": "math_calculation",
        "payload": {"kind": kind, "expressions": [{"expression_id": "expr", "notation": "text",
            "expression": "sin(x)"}], "requested_operations": ["differentiate"]},
        "constraints": {}, "output_kind": output, "trace_id": "trace_test"})
    entry = s.entries["math_calculation"]
    t = Task(task_id=req.request_id, request=req, resource=entry.resource,
             timeout_seconds=entry.timeout_seconds, max_attempts=1,
             arguments={"tree": ["sin", ["symbol", "x"]], "operation": "differentiate"})
    report, _ = asyncio.run(execute_plan(plan_for(s, job, [t]), s, tmp_path))
    assert report.tasks["req_math"].state == "failed"
    source = tmp_path / "legacy.doc"
    source.write_bytes(b"legacy document")
    assets = Assets(tmp_path, uuid4(), job, Limits())
    with pytest.raises(ValueError, match="Unsupported source format"):
        assets.register_source("src_legacy", source)


def test_independent_polynomial_check():
    from backend.app.orchestration.math_validation import verify
    args = {"tree": ["pow", ["symbol", "x"], 2], "operation": "differentiate"}
    assert verify(args, {"exact": "2*x"})
    with pytest.raises(ValueError, match="coefficient check"):
        verify(args, {"exact": "x"})
    assert not verify({**args, "operation": "solve"}, {"exact": "0"})


def test_duplicate_catalog_keys_rejected(tmp_path, monkeypatch):
    from backend.app import capability_catalog
    catalog = tmp_path / "catalog.json"
    catalog.write_text('{"adapters":{"same":{},"same":{}}}')
    monkeypatch.setattr(capability_catalog, "CATALOG", catalog)
    with pytest.raises(ValueError, match="Duplicate capability"):
        capability_catalog.load_catalog()


def test_reviewed_fallback_runs_real_adapter_after_injected_failure(tmp_path):
    from backend.app.decision.models import DecisionInput
    from backend.app.decision.planner import plan
    from backend.app.orchestration.executor import execute
    from experiments.decision_cases import cases, make_input
    s = registry()
    raw = make_input(next(c for c in cases() if c["name"] == "water_cycle")).model_dump()
    raw["language"] = None
    raw["instructions"] = {"prohibit": ["code_first", "code_walkthrough", "execution_trace",
        "functional_simulation", "mathematical_reasoning", "animation", "diagram", "flowchart",
        "mind_map", "graph", "comparison_table", "source_illustration"]}
    raw["structures"][0]["required_operations"] = ["animation"]
    raw["structures"][0]["alternatives"] = [{"operation": "animation", "method": "text",
        "preserves_objective": True, "rationale": "Authored sequence is sufficient for this objective"}]
    decision = plan(DecisionInput.model_validate(raw), capability_snapshot=s)
    scene = decision.bundle.scene_plan.scenes[0].scene_id
    job = decision.bundle.job_id
    def inv(name, cap, args, standby=False):
        t = task(s, job, name, cap)
        req = t.request.model_copy(update={"scene_ids": [scene], "concept_ids": ["con_water_cycle"]})
        return Invocation(request=req, arguments=args, standby=standby)
    screen = inv("screen", "screen_content", {"heading": "Water cycle", "text": "Water condenses."})
    animation = inv("animation", "animation_specification", {
        "duration_us": 1000000, "layers": [{"kind": "text", "text": "Water", "x": 20, "y": 20,
                                             "start_us": 0, "end_us": 1000000}]})
    fallback = inv("fallback", "screen_content", {"heading": "Water cycle", "text": "Water condenses."}, True)
    recovery = Recovery(original="req_animation", replacement="req_fallback", operation="animation",
                        method="text", preserves_objective=True,
                        rationale="Authored sequence is sufficient for this objective")
    bindings = {(scene, "screen_content"): screen, (scene, "animation_specification"): animation}
    with pytest.raises(ValueError):
        compile_plan(decision, s, bindings, uuid4(), extras=[fallback],
                     recoveries=[recovery.model_copy(update={"rationale": "Unreviewed"})])
    execution = compile_plan(decision, s, bindings, uuid4(), extras=[fallback], recoveries=[recovery])
    altered = execution.model_copy(update={"reviewed_alternatives": []})
    with pytest.raises(ValueError, match="reviewed decision"):
        asyncio.run(execute_plan(altered, s, tmp_path))
    async def inject(t, *args):
        if t.task_id == "req_animation":
            raise TaskFailure("render")
        return await execute(t, *args)
    assets = Assets(tmp_path, execution.run_id, job, execution.limits)
    report, results = asyncio.run(run(execution, s, assets, executor=inject))
    assert report.tasks["req_animation"].failure == "render"
    assert report.tasks["req_fallback"].state == "succeeded"
    assert results["req_fallback"]["data"]["heading"] == "Water cycle"
