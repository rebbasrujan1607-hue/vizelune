import asyncio
from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.ai.contracts import SemanticOutput
from backend.app.contracts.consistency import validate_bundle
from backend.app.intelligence import compile_intelligence, plan_intelligence
from backend.app.intelligence.knowledge import key, polynomial, organize
from backend.app.intelligence.models import IntelligenceInput, SemanticFixture, SupportingMaterial
from backend.app.intelligence.parsing import blocks, parse_input
from backend.app.intelligence.review import restore_source_parts, review
from backend.app.intelligence.records import records
from backend.app.orchestration.orchestrator import execute_plan
from backend.app.orchestration.registry import registry
from experiments.intelligence_demo import examples


def data(text, **kw):
    return IntelligenceInput(job_id=uuid4(), explanation=text, **kw)


@pytest.fixture(scope="module")
def snapshot():
    return registry()


@pytest.mark.parametrize("name", ["java_threads", "digital_logic", "mathematics", "science", "mixed"])
def test_cross_domain_plans(name, snapshot):
    original = examples()[name]
    result = plan_intelligence(original, snapshot=snapshot)
    assert result.review_passed, result.findings
    assert result.original.explanation == original.explanation
    assert not validate_bundle(result.decision.bundle)
    assert all(row.state == "planned" for row in result.decision.coverage)
    assert not result.execution_ready
    assert "".join(b.text for b in result.blocks if b.source_id == "src_primary") == original.explanation
    execution = compile_intelligence(result, snapshot, None, uuid4())
    assert not execution.unresolved
    assert execution.job_id == original.job_id


def test_local_capabilities_are_conditional(snapshot):
    java = plan_intelligence(examples()["java_threads"], snapshot=snapshot)
    assert any(a.responsibility == "E08" for a in java.annotations)
    assert any(a.responsibility == "E13" for a in java.annotations)
    assert any(c.capability == "code_analysis" for s in java.decision.bundle.scene_plan.scenes for c in s.contributions)
    digital = plan_intelligence(examples()["digital_logic"], snapshot=snapshot)
    assert any(a.responsibility == "E10" and "Ideal and" in a.text for a in digital.annotations)
    math = plan_intelligence(examples()["mathematics"], snapshot=snapshot)
    assert set(math.math_operations.values()) == {"simplify"}
    assert any(c.capability == "math_calculation" for s in math.decision.bundle.scene_plan.scenes for c in s.contributions)
    assert not java.semantic_results and not digital.semantic_results


def test_no_provider_or_worker_called_by_planning(monkeypatch, snapshot):
    from backend.app.ai.provider import OpenAIProvider
    import backend.app.orchestration.orchestrator as orchestrator
    async def forbidden(*args, **kwargs):
        pytest.fail("Planning must remain offline")
    monkeypatch.setattr(OpenAIProvider, "generate", forbidden)
    monkeypatch.setattr(orchestrator, "execute_plan", forbidden)
    plan_intelligence(data("An example with TODO context."), snapshot=snapshot)


@pytest.mark.parametrize("text", ["\n  \n", "", "x" * 1_000_001])
def test_invalid_primary_rejected(text):
    with pytest.raises(ValidationError):
        data(text)


def test_lossless_unicode_fences_and_long_content(snapshot):
    text = "\n# 概念 😀\n\nDefinition: α is a symbol.\n\n```java\nclass A {\n}\n```\n\n" + "é" * 7200
    parsed = blocks(text, "src_primary")
    assert "".join(b.text for b in parsed) == text
    assert all(text[b.start:b.end] == b.text for b in parsed)
    assert any(b.kind == "code" and b.language == "java" for b in parsed)
    assert any(b.continued for b in parsed)
    result = plan_intelligence(data(text), snapshot=snapshot)
    assert not result.review_passed and any(f.category == "ambiguity" for f in result.findings)


def test_limit_blocks_fails_without_truncating(snapshot):
    original = data("\n\n".join(f"# Topic {i}\nText." for i in range(201)))
    result = plan_intelligence(original, snapshot=snapshot)
    assert result.decision is None and result.original == original
    assert result.findings[0].category == "coverage"


def test_selective_support_and_missing_mapping(snapshot):
    result = plan_intelligence(examples()["mixed"], snapshot=snapshot)
    assert {b.source_id for b in result.blocks} == {"src_primary", "src_notes"}
    assert "src_unused" not in {r.source_id for c in result.decision.bundle.concepts for r in c.source_references}
    bad = data("A mutex protects state.", supporting=[SupportingMaterial(source_id="src_note", label="Note",
               kind="unavailable", primary_starts=[0])])
    assert not plan_intelligence(bad, snapshot=snapshot).review_passed


def test_explicit_objectives_and_dependencies(snapshot):
    result = plan_intelligence(data("# Base\nA base.\n\n# Child\nRequires: Base\nObjective: Explain child.\nObjective: Compare child."), snapshot=snapshot)
    base, child = result.prepared.concepts
    assert child.prerequisites == [base.concept_id]
    assert [o.description for o in child.learning_objectives] == ["Explain child.", "Compare child."]
    assert result.decision.order.index(base.concept_id) < result.decision.order.index(child.concept_id)
    assert result.review_passed


def test_contradiction_and_missing_prerequisite_remain_unresolved(snapshot):
    result = plan_intelligence(data("The switch is open.\n\nThe switch is not open.\n\nRequires: Missing"), snapshot=snapshot)
    assert {f.category for f in result.findings} >= {"possible_contradiction", "dependency"}
    assert not result.review_passed
    assert all(r.state == "assistance_required" for r in result.semantic_results)
    with pytest.raises(ValueError, match="unresolved"):
        compile_intelligence(result, snapshot, None, uuid4())


def test_unsafe_or_unsupported_code_never_executed(snapshot):
    result = plan_intelligence(data("```ruby\nputs 'hello'\n```"), snapshot=snapshot)
    assert any(f.category == "syntax" for f in result.findings)
    assert not result.review_passed
    assert result.semantic_results[0].task == "code_explanation"


@pytest.mark.parametrize("state", ["refusal", "model_unavailable", "invalid_output", "fixture_validated"])
def test_semantic_fixture_validation_and_uncertainty(state, snapshot):
    original = data("The boundary is unclear. TODO")
    primary, _, _ = parse_input(original)
    cid, oid = key("con", primary[0]), key("obj", primary[0])
    output = None
    fixture_state = state
    if state in ("invalid_output", "fixture_validated"):
        fixture_state = "output"
        output = SemanticOutput(items=[{"concept_id": cid, "objective_ids": [oid],
            "source_ids": ["src_primary" if state == "fixture_validated" else "src_foreign"],
            "text": "The boundary needs review."}], unresolved_objective_ids=[])
    fixture = SemanticFixture(primary_start=0, task="knowledge_synthesis", state=fixture_state, output=output)
    result = plan_intelligence(original, fixtures=[fixture], snapshot=snapshot)
    assert result.semantic_results[0].state == state
    assert result.semantic_results[0].model == "gpt-6-luna"
    assert not result.review_passed
    if state == "fixture_validated":
        assert any(a.provenance == "model_interpretation" and a.verification == "unverified" for a in result.annotations)


def test_local_sufficiency_skips_semantic_fixture(snapshot):
    fixture = SemanticFixture(primary_start=0, task="concept_extraction", state="refusal")
    result = plan_intelligence(data("A square has four equal sides."), fixtures=[fixture], snapshot=snapshot)
    assert result.semantic_results[0].state == "not_needed"
    assert result.review_passed


def test_uninterpreted_instructions_block_without_loss(snapshot):
    result = plan_intelligence(data("A square has four sides.", instructions="Use a specific teaching style."), snapshot=snapshot)
    assert result.original.instructions == "Use a specific teaching style."
    assert not result.review_passed and result.decision.unresolved


def test_bounded_correction_requires_followup(snapshot):
    original = data("A square has four sides.")
    primary, selected, _ = parse_input(original)
    prepared, _, _, _ = organize(original, primary, selected)
    prepared.structures[0].parts.clear()
    assert restore_source_parts(prepared, primary) == [key("con", primary[0])]
    assert restore_source_parts(prepared, primary) == []
    from backend.app.decision.planner import plan
    decision = plan(prepared, capability_snapshot=snapshot)
    assert review(prepared, primary, selected, decision) == []
    cid = key("con", primary[0])
    requests, results, corrections, corrected = records(original.job_id, primary, selected, decision, [], {cid})
    assert results[0].state == "failed" and results[1].state == "passed"
    assert corrections[0].max_attempts == 1 and corrected[0].status == "resolved"
    assert corrected[0].followup_validation_id == requests[1].validation_id
    _, _, _, corrected = records(original.job_id, primary, selected, decision,
        [type("FindingStub", (), {"concept_id": cid})()], {cid})
    assert corrected[0].status == "unresolved"


@pytest.mark.parametrize("expr,valid", [("x^2 + 2*x", True), ("x - 3", True), ("f(x)", False),
                                         ("x**100", False), ("__import__('os')", False)])
def test_bounded_polynomial_parser(expr, valid):
    assert (polynomial(expr) is not None) is valid


def test_compiled_screen_executes_through_e07(tmp_path, snapshot):
    result = plan_intelligence(data("A square has four equal sides."), snapshot=snapshot)
    execution = compile_intelligence(result, snapshot, None, uuid4())
    report, _ = asyncio.run(execute_plan(execution, snapshot, tmp_path))
    assert report.status == "success"
    assert all(t.state == "succeeded" for t in report.tasks.values())


@pytest.mark.parametrize("name", ["java_threads", "mathematics"])
def test_compiled_technical_tasks_execute_locally(name, tmp_path, snapshot):
    result = plan_intelligence(examples()[name], snapshot=snapshot)
    execution = compile_intelligence(result, snapshot, None, uuid4())
    report, _ = asyncio.run(execute_plan(execution, snapshot, tmp_path))
    assert report.status == "success", [(t.task_id, t.reason) for t in report.tasks.values()]


def test_async_fixture_path_and_failed_review(snapshot):
    from backend.app.intelligence import plan_intelligence_async
    fixture = SemanticFixture(primary_start=0, task="quality_review", state="refusal")
    result = asyncio.run(plan_intelligence_async(data("A square has four equal sides."),
        fixtures=[fixture], snapshot=snapshot))
    assert result.semantic_results[0].state == "refusal" and not result.review_passed
    assert result.validation_results[0].state == "failed"


def test_unclosed_code_fence_and_unsupported_math_block_execution(snapshot):
    for text in ("```java\nclass A {}", "Simplify: sin(x)"):
        result = plan_intelligence(data(text), snapshot=snapshot)
        assert not result.review_passed
        assert result.findings


def test_optional_local_narration_is_prepared_only_when_available(snapshot):
    if not snapshot.entries["narration_specification"].available:
        pytest.skip("Local Kokoro capability unavailable")
    result = plan_intelligence(data("A square has four equal sides.", language="en-US"), snapshot=snapshot)
    execution = compile_intelligence(result, snapshot, None, uuid4())
    caps = {t.request.capability for t in execution.tasks}
    assert {"narration_specification", "subtitle_specification"} <= caps
    voice = next(t for t in execution.tasks if t.request.capability == "narration_specification")
    assert voice.request.payload.content == "A square has four equal sides."


def test_explicit_mind_map_uses_existing_e13(snapshot, tmp_path):
    if not snapshot.entries["mind_map_specification"].available:
        pytest.skip("Local diagram capability unavailable")
    result = plan_intelligence(data("# Base\nA base concept.\n\n# Child\nRequires: Base\nMind map: show the prerequisite."),
                               snapshot=snapshot)
    execution = compile_intelligence(result, snapshot, None, uuid4())
    assert any(t.request.capability == "mind_map_specification" for t in execution.tasks)
    report, _ = asyncio.run(execute_plan(execution, snapshot, tmp_path))
    assert report.status == "success"
