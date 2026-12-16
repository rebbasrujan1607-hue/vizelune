"""Run the authored counter workflow through the real E07 scheduler and adapters."""
import argparse
import asyncio
import json
import time
import tracemalloc
from pathlib import Path
from uuid import uuid4

from backend.app.contracts.engines import BINDINGS, EngineRequest
from backend.app.decision.models import DecisionInput
from backend.app.decision.planner import plan
from backend.app.orchestration.compiler import compile_plan
from backend.app.orchestration.models import Dependency, Invocation
from backend.app.orchestration.orchestrator import execute_plan
from backend.app.orchestration.registry import registry


def prepare(metrics=None):
    job = uuid4()
    tick = time.perf_counter_ns()
    snapshot = registry()
    if metrics is not None:
        metrics["registry_us"] = (time.perf_counter_ns() - tick) // 1000
    sentence = "A two-bit counter advances on each clock edge and wraps to zero after three."
    data = DecisionInput.model_validate({
        "job_id": job, "language": "en-US",
        "available_dependencies": ["python_local", "visual_local", "remotion_local", "kokoro_local"],
        "concepts": [{"contract_version": "1.0.0", "concept_id": "con_counter", "title": "Two-bit counter",
            "description": sentence, "importance": "core", "coverage": {"required": True},
            "learning_objectives": [{"objective_id": "obj_counter", "description": sentence,
                                     "target_concept_ids": ["con_counter"]}]}],
        "structures": [{"concept_id": "con_counter", "features": [{"feature": "state", "evidence": "Four states"}],
                        "required_operations": ["digital_logic"], "ready_operations": ["digital_logic"],
                        "logic": {"gate": "xor", "bits": 2, "ticks": 4}}],
        "instructions": {"prohibit": ["code_first", "code_walkthrough", "execution_trace", "functional_simulation",
            "mathematical_reasoning", "animation", "diagram", "flowchart", "mind_map", "graph",
            "comparison_table", "source_illustration"]},
    })
    tick = time.perf_counter_ns()
    decision = plan(data, capability_snapshot=snapshot)
    if metrics is not None:
        metrics["decision_us"] = (time.perf_counter_ns() - tick) // 1000
    scene = decision.bundle.scene_plan.scenes[0].scene_id
    assert len(decision.bundle.scene_plan.scenes) == 1
    def ref(name, *path):
        return {"$ref": "req_" + name, "path": list(path)}
    def asset(name):
        return {"$asset": "req_" + name}
    def deps(*names):
        return [Dependency(task_id="req_" + n, kind="data") for n in names]
    def invocation(name, cap, payload, args, dependencies=(), required=True):
        engine, kind, output = BINDINGS[cap]
        req = EngineRequest.model_validate({"contract_version": "1.0.0", "request_id": "req_" + name,
            "job_id": job, "engine_id": engine, "capability": cap, "scene_ids": [scene],
            "concept_ids": ["con_counter"], "payload": {"kind": kind, **payload}, "constraints": {"max_attempts": 2},
            "output_kind": output, "trace_id": "trace_counter"})
        return Invocation(request=req, arguments=args, dependencies=list(dependencies), required=required)
    def visual(rep, description):
        return {"representation": rep, "description": description}
    def layout(field, with_cues=True):
        value = {"scene_id": scene, "plan_id": decision.bundle.scene_plan.plan_id,
                 "counter": ref("logic", "counter"), "duration_us": ref("voice", "duration_us"),
                 "audio": asset("voice"), "field": field, "heading": ref("screen", "heading")}
        if with_cues:
            value["cues"] = ref("subs", "cues")
        return {"$layout": value}
    narration = {"language": "en-US", "content": sentence}
    inv = {
        (scene, "simulation_specification"): invocation("logic", "simulation_specification",
            {"states": ["state_" + str(i) for i in range(4)]}, {"gate": "xor", "bits": 2, "ticks": 4}),
        (scene, "screen_content"): invocation("screen", "screen_content", visual("screen_content", sentence),
            {"heading": "Two-bit counter", "text": sentence}),
        (scene, "narration_specification"): invocation("voice", "narration_specification", narration, {}),
        (scene, "subtitle_specification"): invocation("subs", "subtitle_specification",
            {"language": "en-US", "text": sentence}, {"duration_us": ref("voice", "duration_us")}, deps("voice")),
    }
    extras = [
        invocation("diagram", "diagram_specification", visual("diagram", "Counter state cycle"),
            {"nodes": {"zero": "00", "one": "01", "two": "10", "three": "11"},
             "edges": [["zero", "one", "clock"], ["one", "two", "clock"], ["two", "three", "clock"],
                       ["three", "zero", "clock"]]}),
        invocation("animation", "animation_specification", visual("animation", "Counter state sequence"),
            {"layers": layout("layers", False), "duration_us": ref("voice", "duration_us")}, deps("logic", "voice", "screen")),
        invocation("compose", "composition_specification", {"timeline_id": "timeline_counter"},
            {"timeline": layout("timeline"), "layers": layout("layers"), "cues": ref("subs", "cues"),
             "duration_us": ref("voice", "duration_us"), "audio_key": asset("voice"), "diagram_key": asset("diagram")},
            [*deps("logic", "voice", "subs", "diagram", "screen"), Dependency(task_id="req_animation", kind="order")]),
        invocation("sync", "timeline_specification", {"timeline_id": "timeline_counter"},
            {"timeline": ref("compose", "timeline"), "audio_key": asset("voice"), "cues": ref("subs", "cues")},
            deps("compose", "voice", "subs")),
        invocation("render", "render_manifest", {"timeline_id": "timeline_counter"},
            {"timeline": ref("sync", "timeline"), "layers": layout("layers"), "cues": ref("subs", "cues"),
             "duration_us": ref("voice", "duration_us"), "audio_key": asset("voice"), "diagram_key": asset("diagram")},
            deps("sync", "logic", "voice", "subs", "diagram", "screen")),
        invocation("validate", "validation_report", {"target": {"kind": "scene", "id": scene},
            "criteria": [{"category": "composition_quality", "criterion": "Check streams, signature and cue bounds"}]},
            {"category": "composition_quality", "checks": [
                ["signature", asset("render"), "mp4"], ["media_stream", asset("render"), "video"],
                ["media_stream", asset("render"), "audio"],
                ["subtitle_intervals", ref("subs", "cues"), ref("voice", "duration_us")],
                ["gate_table", ref("logic", "truth_table"), "xor"]]},
            deps("render", "subs", "voice", "logic")),
    ]
    tick = time.perf_counter_ns()
    execution = compile_plan(decision, snapshot, inv, uuid4(), extras=extras)
    if metrics is not None:
        metrics["compile_us"] = (time.perf_counter_ns() - tick) // 1000
    return decision, execution, snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--storage", type=Path, default=Path("storage/orchestration"))
    args = parser.parse_args()
    start = time.perf_counter()
    tracemalloc.start()
    decision, execution, snapshot = prepare()
    compile_ms = (time.perf_counter() - start) * 1000
    report, _ = asyncio.run(execute_plan(execution, snapshot, args.storage))
    # These are explicitly authored synthetic demonstration inputs, not user content.
    run_dir = args.storage / str(report.run_id)
    (run_dir / "decision.json").write_text(decision.model_dump_json(indent=2))
    (run_dir / "execution_plan.json").write_text(execution.model_dump_json(indent=2))
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(json.dumps({"run_id": str(report.run_id), "status": report.status,
                      "manifest": str(args.storage / str(report.run_id) / "manifest.json"),
                      "prepare_ms": round(compile_ms, 2), "python_peak_bytes": peak,
                      "elapsed_us": report.elapsed_us, "peak_concurrency": report.peak_concurrency}, indent=2))
    if report.status != "success":
        print({k: (v.state, v.failure, v.reason) for k, v in report.tasks.items()})
        raise SystemExit(1)


if __name__ == "__main__":
    main()
