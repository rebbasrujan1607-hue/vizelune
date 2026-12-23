from uuid import uuid4

import pytest

from backend.app.generation.pipeline import GenerationError, build
from backend.app.intelligence.array_teaching import search_directions, search_narration
from backend.app.intelligence.cinematic import Storyboard
from backend.app.intelligence.creative_service import direction_catalog, direction_request
from backend.app.intelligence.director import MotionPlan
from backend.app.intelligence.general_direction import DirectorBrief
from backend.app.intelligence.gate_lesson import expected_rows
from backend.app.intelligence.logic_scene import complement_circuit, signal_aliases
from backend.app.intelligence.models import IntelligenceInput
from backend.app.intelligence.recovery_direction import continuation, continue_linear
from backend.app.orchestration.registry import registry
from backend.app.veim.trace import replay
from experiments.product_first_benchmarks import PARAPHRASE, SOURCES


def boards(source):
    _, execution, _, _ = build(uuid4(), source, "", [], registry())
    return [Storyboard.model_validate(t.arguments["storyboard"]) for t in execution.tasks
            if t.request.capability == "render_manifest" and t.arguments.get("storyboard")]


@pytest.mark.parametrize("source", [SOURCES["linear-search"], PARAPHRASE])
def test_search_compiles_checked_states_from_source(source):
    scenes = [b for b in boards(source) if b.motion.kind == "array_trace"]
    assert [b.motion.trace_mode for b in scenes] == ["walk", "walk", "code", "cost"]
    first, missing = (replay(b.motion.trace) for b in scenes[:2])
    assert first[-1]["found"] == 2
    assert missing[-1]["found"] is None
    assert sum(s["op"] == "compare" for s in missing) == 4
    assert len(scenes[0].anchors) == 3
    assert any(o.id == "pointer" for o in scenes[0].objects)
    assert any(o.id.startswith("cost.bar") for o in scenes[-1].objects)
    assert "At index two" in scenes[0].narration


def test_unrecognized_lists_do_not_become_search_traces():
    from types import SimpleNamespace
    block = SimpleNamespace(text="A list contains items = [1, 2] and target = 2.", kind="explanation", start=0)
    assert search_directions([block]) == {}
    block.text = "Linear search uses items = [1, 2, 3, 4, 5, 6, 7] and target = 2."
    assert search_directions([block]) == {}


@pytest.mark.parametrize("gate", ["nor", "nand"])
def test_complement_circuit_uses_the_checked_base_and_inverter(gate):
    motion = MotionPlan(kind="gate_circuit", title=gate.upper(), gate=gate,
                        rows=[list(r) for r in expected_rows(gate)])
    board = complement_circuit(motion, "Follow the signals.", ["con_a"], ["obj_a"])
    objects = {o.id: o for o in board.objects}
    assert objects["base.label"].text == ("OR" if gate == "nor" else "AND")
    assert objects["invert.label"].text == "NOT"
    assert objects["wire.base"].signal == "term1"
    assert objects["wire.y"].signal == "Y"


def test_normal_slope_path_keeps_the_checked_graph_and_physical_domain():
    scenes = boards(SOURCES["negative-slope"])
    ids = {o.id for b in scenes for o in b.objects}
    assert {"sample.0", "sample.1", "slope.steps", "domain.segment"} <= ids
    motion = MotionPlan(kind="linear", title="Line", slope=-2, intercept=3)
    assert continuation("A different line has slope 4.", motion, 1) is None
    assert continuation("The line starts at x = 0 and stops at zero when empty.", motion, 1) == (motion, "bounded")


def test_explicit_signal_labels_and_instruction_only_abstention():
    assert signal_aliases("A represents the first alarm; B represents the second alarm; Y represents the clear signal.") == {
        "A": "first alarm", "B": "second alarm", "Y": "clear signal"}
    with pytest.raises(GenerationError, match="needs source content"):
        build(uuid4(), "Explain linear search.", "", [], registry())


@pytest.mark.parametrize("source", [SOURCES["nor-gate"], SOURCES["negative-slope"]])
def test_validated_direction_can_affect_normal_scenes_without_a_provider(source):
    import re

    data = IntelligenceInput(job_id=uuid4(), explanation=source, language="en-US")
    items = direction_catalog(data, registry())
    scenes = []
    for item in items:
        method = item["available_methods"][0]
        labels = [] if method in ("logic", "formula", "code", "graph") else [
            re.search(r"[A-Za-z][A-Za-z ]{0,18}", item["text"])[0].strip()]
        scenes.append({"source": item["id"], "method": method, "labels": labels, "strategy": "trace",
                       "focus": "focal", "motion": "progressive", "transition": "fade",
                       "rationale": "Follow the source and checked signal states."})
    brief = DirectorBrief.model_validate({"scenes": scenes})
    brief.validate_references(direction_request(data, registry()))
    direction = brief.resolve(items)
    _, execution, _, _ = build(data.job_id, data.explanation, "", [], registry(), general_direction=direction)
    boards = [t.arguments["storyboard"] for t in execution.tasks
              if t.request.capability == "render_manifest" and t.arguments.get("storyboard")]
    assert all(b["transition"] == "fade" for b in boards)
    assert any(b["camera"][0]["zoom"] > 1 for b in boards)


def test_explicit_contradictory_examples_are_rejected():
    with pytest.raises(GenerationError, match="search result conflicts"):
        build(uuid4(), "Linear search checks in order.\n\nFor items = [1, 2] and target = 2, no item matches.",
              "", [], registry())
    motion = MotionPlan(kind="linear", title="Line", slope=-2, intercept=3)
    with pytest.raises(ValueError, match="stated point"):
        continuation("The line has slope minus two. At x = 1 the value is 9.", motion, 1)
