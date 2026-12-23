from uuid import uuid4

import pytest

from backend.app.generation.pipeline import build
from backend.app.intelligence.cinematic import storyboard
from backend.app.intelligence.director import MotionPlan
from backend.app.intelligence.recovery_direction import continuation, continue_linear
from backend.app.veim.recovery_run import Choice, compile_choice, trie_for
from backend.app.orchestration.registry import registry


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return [ord(c) for c in text]


def test_finite_grammar_and_source_validation():
    root = trie_for(CharacterTokenizer())
    for intent in ("content", "instruction_only", "mixed", "unknown"):
        text = f'{{"intent":"{intent}","method":"definition"}}'
        node = root
        for c in text:
            node = node[ord(c)]
        assert None in node
        assert Choice.model_validate_json(text).intent == intent
    result = compile_choice("Explain a concept.", '{"intent":"content","method":"definition"}')
    assert result["unresolved"] and result["semantic_status"] == "unverified"


def test_checked_graph_continuity_and_boundaries():
    motion = MotionPlan(kind="linear", title="Line", slope=-2, intercept=3)
    assert continuation("The slope controls the change.", motion, 1) == (motion, "change")
    assert continuation("At x one the line is lower.", motion, 1) == (motion, "points")
    assert continuation("A different line has slope 4.", motion, 1) is None
    assert continuation("The slope is lower.", motion, 0) is None
    board = storyboard(motion)
    points = continue_linear(board, "points")
    assert {"sample.0", "sample.1", "sample.2"} <= {o.id for o in points.objects}
    assert {o.text for o in points.objects if o.id.startswith("sample.label")} == {
        "(0, 3)", "(1, 1)", "(2, -1)"}
    assert "slope.steps" in {o.id for o in continue_linear(board, "change").objects}
    with pytest.raises(ValueError):
        continue_linear(board, "invented")


def test_research_direction_does_not_change_default_plan():
    source = "# Linear relationship\n\ny = -2x + 3\n\nThe line falls as x increases."
    normal = build(uuid4(), source, "", [], registry())
    research = build(uuid4(), source, "", [], registry(), recovery_direction=True)
    assert len(normal[2]) == len(research[2])
    assert normal[0].original.explanation == research[0].original.explanation == source
    def boards(result):
        return [t.arguments["storyboard"] for t in result[1].tasks
                if t.request.capability == "render_manifest" and t.arguments.get("storyboard")]
    assert not any(o["id"].startswith("sample.") for b in boards(normal) for o in b["objects"])
    assert any(o["id"].startswith("sample.") for b in boards(research) for o in b["objects"])
