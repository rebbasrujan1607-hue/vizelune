from uuid import uuid4

import pytest

from backend.app.generation.pipeline import build
from backend.app.generation.quality_standards import CRITERIA, assess_scene
from backend.app.intelligence.cinematic import Storyboard
from backend.app.intelligence.general_direction import DirectorBrief, automatic_scene, compile_direction_scene
from backend.app.intelligence import plan_intelligence
from backend.app.intelligence.models import IntelligenceInput
from backend.app.orchestration.registry import registry
from experiments.general_creative_director import catalog, request_for
from tests.intelligence.test_gate_lesson import LESSON, INSTRUCTIONS


PARAPHRASED = """# XOR gate

The XOR gate outputs one when inputs differ.
The output is low when the inputs are equal.

Y = A'B + AB'"""

SHORT = "An XOR gate outputs 1 when inputs differ. It outputs 0 when inputs are equal."

AND = """# AND gate

The AND gate is high only when both inputs are high.

Y = AB"""

MATH = """# Linear relationship

y = 2x + 1"""

STACK = """```python
stack = []
stack.append(3)
stack.append(7)
stack.pop()
```"""


def brief(items):
    scenes = []
    for item in items:
        method = item["available_methods"][0]
        labels = [] if method in ("logic", "formula", "code", "graph") else [item["text"][:12]]
        scenes.append(dict(source=item["id"], method=method, strategy="construct", labels=labels,
                           focus="focal", motion="progressive", transition="cut",
                           rationale="Use the source and a suitable local teaching method."))
    return DirectorBrief.model_validate({"scenes": scenes})


@pytest.mark.parametrize("text,expected", [
    (LESSON, "logic"), (PARAPHRASED, "logic"), (SHORT, "logic"), (AND, "logic"),
    (MATH, "formula"), (STACK, "code"),
    ("# Photosynthesis\n\nPlants use light energy to make sugars.", "statement"),
    ("# Ocean currents\n\nWarm water moves toward cooler regions.", "statement"),
])
def test_held_out_catalog_and_source_bound_compilation(text, expected):
    row = (text, INSTRUCTIONS if text == LESSON else "")
    items = catalog(row)
    assert expected in {m for item in items for m in item["available_methods"]}
    direction = brief(items)
    direction.validate_references(request_for(row))
    resolved = direction.resolve(items)
    resolved.validate_single_scenes({i["concept_id"]:i["text"] for i in items},
                                    [i["concept_id"] for i in items])
    _, execution, renders, _ = build(uuid4(), *row, [], registry(), general_direction=resolved)
    assert len(renders) == len(items) and not execution.unresolved
    assert all(t.arguments["storyboard"] for t in execution.tasks if t.request.capability == "render_manifest")


def test_reject_changed_source_labels_and_order():
    items = catalog(("A comparison has two alternatives. The first is smaller.", ""))
    data = brief(items).model_dump()
    data["scenes"][0]["labels"] = ["invented claim"]
    with pytest.raises(ValueError, match="exact source"):
        DirectorBrief.model_validate(data).validate_references(request_for(("A comparison has two alternatives. The first is smaller.", "")))
    data = brief(items).model_dump()
    data["scenes"][0]["source"] = "s99"
    with pytest.raises(ValueError, match="Source order"):
        DirectorBrief.model_validate(data).validate_references(request_for(("A comparison has two alternatives. The first is smaller.", "")))


def test_short_gate_contradiction_blocks_planning():
    result = plan_intelligence(IntelligenceInput(job_id=uuid4(),
        explanation="An XOR gate outputs 0 when inputs differ."))
    assert not result.review_passed


def test_generic_visuals_are_source_bound_and_quality_is_not_a_score():
    text = "First collect observations. Then compare the observations."
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=text))
    p = plan.learning_profiles[0]
    scene = automatic_scene(p.concept_id, text, p)
    board = compile_direction_scene(scene, [p.concept_id], p.objectives, text)
    assert Storyboard.model_validate(board.model_dump()) == board
    checks = {c.criterion:c.state for c in assess_scene(board, {p.concept_id:text}, layout=[], timing=True)}
    assert set(checks) == set(CRITERIA)
    assert checks["conceptual_accuracy"] == "unverified"
    assert checks["narration_quality"] == "unverified"
    assert checks["text_readability"] == "partial"


def test_default_plain_scene_uses_reusable_visuals():
    _, execution, _, _ = build(uuid4(), "First collect observations. Then compare the observations.", "",
                               [], registry())
    board = next(t.arguments["storyboard"] for t in execution.tasks if t.request.capability == "render_manifest")
    assert board["motion"]["kind"] == "concept"
    assert any(o["id"].startswith("v.") for o in board["objects"])


@pytest.mark.parametrize("gate", ["and", "or", "nand", "nor", "xor", "xnor", "not"])
@pytest.mark.parametrize("kind", ["gate_intro", "gate_circuit", "gate_table", "gate_step"])
def test_reusable_logic_scene_has_valid_layout_and_canonical_states(gate, kind):
    from backend.app.engines.cinematic_render import layout_report
    from backend.app.engines.cinematic_state import evaluate, logical_signals
    from backend.app.intelligence.director import MotionPlan
    from backend.app.intelligence.gate_lesson import expected_rows
    from backend.app.intelligence.logic_scene import logic_storyboard

    rows = [list(r) for r in expected_rows(gate)]
    motion = MotionPlan(kind=kind, title="Gate lesson", gate=gate, rows=rows)
    board = logic_storyboard(motion, "Source explanation.", ["con_test"], ["obj_test"])
    assert not layout_report(board, 300, [(0, 0)])
    for i, row in enumerate(rows):
        assert logical_signals(motion, i)["Y"] == row[-1]
        items = evaluate(board, 240, 300, [(0, i)])
        assert all(o["signal"] in (0, 1) for o in items if o.get("role"))
    assert board.motion.rows == rows


def test_short_gate_table_conflict_is_rejected():
    source = "# XOR gate\n\n| A | B | Y |\n|---|---|---|\n| 0 | 1 | 0 |"
    plan = plan_intelligence(IntelligenceInput(job_id=uuid4(), explanation=source))
    assert not plan.review_passed


def test_guidance_preserves_authored_geometry_and_logic():
    from backend.app.intelligence.general_direction import guide_authored_scene
    from backend.app.intelligence.director import MotionPlan
    from backend.app.intelligence.gate_lesson import expected_rows
    from backend.app.intelligence.logic_scene import logic_storyboard
    from types import SimpleNamespace

    motion = MotionPlan(kind="gate_table", title="Gate", gate="xor",
                        rows=[list(r) for r in expected_rows("xor")])
    board = logic_storyboard(motion, "Explain the table.", ["con_test"], ["obj_test"])
    guide = SimpleNamespace(focus="focal", motion="progressive", strategy="construct", transition="fade")
    changed = guide_authored_scene(board, [guide])
    assert changed.motion == board.motion and changed.narration == board.narration
    assert [o.id for o in changed.objects] == [o.id for o in board.objects]
    assert changed.camera != board.camera and changed.transition == "fade"


def test_grouped_direction_preserves_all_source_and_coverage():
    from backend.app.intelligence.general_direction import GroupedDirectorBrief

    row = ("Heat moves from a warmer object.\n\nInsulation slows the transfer of heat.", "")
    items = catalog(row)
    assert len(items) == 2
    plan = GroupedDirectorBrief.model_validate({"scenes": [{
        "sources": [i["id"] for i in items], "method": "relationship", "strategy": "construct",
        "labels": ["Heat moves", "Insulation slows"], "focus": "spatial", "motion": "progressive",
        "transition": "cut", "rationale": "Connect the two source statements."
    }]})
    plan.validate_references(request_for(row))
    direction = plan.resolve(items)
    result, execution, renders, _ = build(uuid4(), *row, [], registry(), general_direction=direction)
    assert len(renders) == 1
    assert result.decision.bundle.scene_plan.scenes[0].concept_ids == [i["concept_id"] for i in items]
    assert all(c.scene_ids for c in result.decision.coverage if c.state == "planned")
    assert not execution.unresolved


def test_grouped_direction_rejects_domain_merging():
    from backend.app.intelligence.general_direction import GroupedDirectorBrief

    row = (AND, "")
    items = catalog(row)
    data = {"scenes": [{"sources": [i["id"] for i in items], "method": "logic", "strategy": "trace",
        "labels": [], "focus": "balanced", "motion": "steady", "transition": "cut",
        "rationale": "Trace the verified gate state."}]}
    with pytest.raises(ValueError, match="Method is unavailable|Grouped visual"):
        GroupedDirectorBrief.model_validate(data).validate_references(request_for(row))


def test_creative_service_accepts_valid_grouped_direction():
    import asyncio
    from types import SimpleNamespace
    from backend.app.intelligence.creative_service import execute_direction
    from backend.app.intelligence.general_direction import GroupedDirectorBrief
    from backend.app.intelligence.models import IntelligenceInput

    data = IntelligenceInput(job_id=uuid4(), explanation="Heat moves from a warmer object.\n\n"
                             "Insulation slows the transfer of heat.")

    class StubService:
        async def execute(self, request, authorization, *, output_type, instructions):
            output = output_type.model_validate({"scenes": [{"sources": ["s0", "s1"],
                "method": "relationship", "strategy": "construct", "labels": ["Heat moves", "Insulation slows"],
                "focus": "spatial", "motion": "progressive", "transition": "cut",
                "rationale": "Connect the two source statements."}]})
            assert output_type is GroupedDirectorBrief
            output.validate_references(request)
            return SimpleNamespace(output=output)

    direction, _ = asyncio.run(execute_direction(data, registry(), StubService(), object()))
    assert len(direction.scenes) == 1 and len(direction.scenes[0].sources) == 2


def test_creative_service_requires_explicit_authorization():
    import asyncio
    from backend.app.intelligence.creative_service import execute_direction
    from backend.app.intelligence.models import IntelligenceInput

    data = IntelligenceInput(job_id=uuid4(), explanation="An observation is recorded.")
    with pytest.raises(ValueError, match="authorization"):
        asyncio.run(execute_direction(data, registry(), None, None))


def test_directed_generation_passes_validated_direction_to_existing_runner(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from backend.app.intelligence import creative_service
    from backend.app.generation import runner
    from backend.app.intelligence.models import IntelligenceInput

    data = IntelligenceInput(job_id=uuid4(), explanation="Heat moves from warm to cool.")
    direction, usage = SimpleNamespace(scenes=[]), object()
    monkeypatch.setattr(creative_service, "execute_direction", AsyncMock(return_value=(direction, usage)))
    generate = AsyncMock(return_value={"validation": "passed_structural"})
    monkeypatch.setattr(runner, "generate", generate)

    async def run():
        return await creative_service.generate_with_direction(
            data, [], "storage", asyncio.Event(), AsyncMock(), registry(), object(), object())

    report, result = asyncio.run(run())
    assert report["validation"] == "passed_structural" and result is usage
    assert generate.await_args.kwargs["general_direction"] is direction


def test_review_checks_source_objective_links_and_does_not_certify():
    from backend.app.intelligence.creative_service import CreativeReview, review_request
    from backend.app.intelligence.models import IntelligenceInput

    data = IntelligenceInput(job_id=uuid4(), explanation="Heat moves from warm to cool.")
    req = review_request(data, registry(), ["Heat moves from warm to cool."])
    obj = req.required_objective_ids[0]
    review = CreativeReview.model_validate({"findings": [{"source_ids": ["src_s0"],
        "objective_ids": [obj], "category": "clarity", "suggestion": "Explain the transfer."}],
        "unresolved_objective_ids": []})
    review.validate_references(req)
    review.findings[0].source_ids = ["src_draft"]
    with pytest.raises(ValueError, match="references"):
        review.validate_references(req)


def test_reviewed_narration_edits_preserve_cues():
    from backend.app.intelligence.creative_service import revise_authored_narration
    from tests.intelligence.test_creative_contract import fixture_direction

    direction = fixture_direction([f"con_{i}" for i in range(10)])
    changed = revise_authored_narration(direction, [("First example shows the verified input and output.",
                                                     "First example shows the verified output.")])
    assert changed.scenes[0].beats[0].cue == direction.scenes[0].beats[0].cue
    assert changed.scenes[0].beats[0].narration != direction.scenes[0].beats[0].narration
    with pytest.raises(ValueError, match="exactly one"):
        revise_authored_narration(direction, [("verified input and output.", "verified output.")])
