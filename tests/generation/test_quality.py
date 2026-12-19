from uuid import uuid4

import pytest

from backend.app.engines.media import aligned_cues
from backend.app.engines.text_render import code_tokens, diagram_panel
from backend.app.generation.pipeline import GenerationError, build
from backend.app.generation.quality import audit, explicit_gate_claim, python_structure, verify_gate
from backend.app.orchestration.math_validation import verify
from backend.app.orchestration.registry import registry


def test_gate_check_is_independent_and_detects_wrong_claim():
    rows = [[0, 0, 0], [0, 1, 0], [1, 0, 0], [1, 1, 1]]
    assert verify_gate("and", rows)
    assert not verify_gate("and", [*rows[:-1], [1, 1, 0]])
    assert not verify_gate("and", rows[:-1])
    assert explicit_gate_claim("For inputs one and zero, the output is one.", "and") is False
    assert explicit_gate_claim("For inputs one and zero, the output is zero.", "and") is True
    assert explicit_gate_claim("A gate is useful.", "and") is None


def test_source_must_reach_render_and_narration_not_just_plan():
    plan, execution, renders, _ = build(uuid4(), "A stack removes the last item first.", None, [], registry())
    voice = next(t for t in execution.tasks if t.request.capability == "narration_specification")
    text = voice.request.payload.content
    results = {voice.task_id: {"data": {"duration_us": 2_000_000}},
               renders[0]: {"data": {"manifest": {"frames": 48, "fps": 24,
                   "layers": [{"text": text, "y": 60}],
                   "cues": [{"text": text, "start": 0, "end": 48}]}}}}
    evidence = audit(plan, execution, results, renders)
    row = next(iter(evidence["objectives"].values()))[0]
    assert row["source_present"] and row["render_manifest"] and row["narration_script"]
    assert row["semantic_correctness"] == "unverified"
    results[renders[0]]["data"]["manifest"]["layers"][0]["text"] = "A fabricated claim"
    with pytest.raises(GenerationError, match="missing"):
        audit(plan, execution, results, renders)
    results[renders[0]]["data"]["manifest"]["layers"][0]["text"] = text
    results[renders[0]]["data"]["manifest"]["cues"][0]["end"] = 49
    with pytest.raises(GenerationError, match="subtitle"):
        audit(plan, execution, results, renders)


def test_caption_timing_requires_complete_monotonic_model_tokens():
    tokens = [{"text": "Hello", "start_us": 100_000, "end_us": 400_000},
              {"text": "world.", "start_us": 500_000, "end_us": 900_000}]
    cues, timing = aligned_cues("Hello world.", 1_000_000, tokens)
    assert timing == "model predicted token timing"
    assert cues == [{"text": "Hello world.", "start_us": 100_000, "end_us": 900_000}]
    for bad in (tokens[:1], [tokens[1], tokens[0]], [{**tokens[0], "end_us": 2_000_000}, tokens[1]]):
        cues, timing = aligned_cues("Hello world.", 1_000_000, bad)
        assert timing.startswith("estimated") and cues[0]["end_us"] == 1_000_000


def test_polynomial_result_is_checked_without_evaluation():
    args = {"operation": "simplify", "tree": ["add", ["pow", ["symbol", "x"], 2],
                                               ["mul", ["int", 2], ["symbol", "x"]]]}
    assert verify(args, {"exact": "x**2 + 2*x"})
    with pytest.raises(ValueError, match="differs"):
        verify(args, {"exact": "x**2 + 3*x"})
    assert not verify(args, {"exact": "__import__('os')"})


def test_static_graph_and_tree_panels_are_bounded():
    assert diagram_panel({"points": [[0, 1], [1, 2], [2, 4]]}).size == (310, 264)
    tree = {"nodes": {"a": "Base", "b": "Child"}, "edges": [["a", "b", "prerequisite"]]}
    assert diagram_panel(tree).size == (310, 264)
    with pytest.raises(ValueError):
        diagram_panel({"points": [[0, 1], [1, 1]]})


def test_code_structure_and_coloring_do_not_execute_source():
    source = "class Counter:\n    def tick(self):\n        if True:\n            return 1\n"
    nodes = [{"type": kind, "start_line": line} for kind, line in
             [("class_definition", 1), ("function_definition", 2), ("if_statement", 3)]]
    assert python_structure(source, nodes)
    assert not python_structure(source, nodes[:-1])
    colors = dict(code_tokens('class A: # class'))
    assert colors["class"] != colors["# class"]
    assert list(code_tokens('"class"'))[0][1] != colors["class"]
