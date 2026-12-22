import json
from pathlib import Path

import pytest

from backend.app.veim.dataset_v3 import dimension_mapping, prepare
from backend.app.veim.pretrained import Draft, compile_draft, validate_output, benchmark_rows
from backend.app.veim.trace import Trace, replay, correct_comparison
from backend.app.veim.trace_demo import build
from backend.app.veim.trace_adapters import analyze_source, trace_evidence
from backend.app.veim.quality import assess_trace_requirement

ROOT = Path(__file__).resolve().parents[2]


def test_trace_fixtures_replay_and_keep_identity():
    for name in ("scan", "selection", "queue"):
        trace = build(name)
        states = replay(trace)
        assert len(states) == len(trace.steps) + 1
        assert all(set(s["ids"]) == {e.id for e in trace.elements} for s in states)
        assert not analyze_source(trace)["syntax_errors"]
        assert trace_evidence(trace)["execution"] == "declarative_only"
    assert replay(build("selection"))[-1]["values"] == [1, 2, 5, 7]
    assert replay(build("queue"))[-1]["active"] == [4, 4]
    assert replay(build("queue"))[-1]["pointers"]["front"] == 4


def test_trace_rejects_false_comparison_and_bad_range():
    data = build("scan").model_dump()
    step = next(s for s in data["steps"] if s["op"] == "compare")
    step["result"] = "equal"
    with pytest.raises(ValueError, match="Comparison"):
        Trace.model_validate(data)
    index = next(i for i, s in enumerate(data["steps"]) if s["op"] == "compare")
    corrected, evidence = correct_comparison(data, index)
    assert evidence["status"] == "requires_render_validation"
    assert corrected.steps[index].result != "equal"
    data = build("queue").model_dump()
    next(s for s in data["steps"] if s["op"] == "range")["bounds"] = (3, 2)
    with pytest.raises(ValueError, match="range"):
        Trace.model_validate(data)


def test_source_is_display_data_and_not_executed(tmp_path):
    marker = tmp_path / "must_not_exist"
    data = build("scan").model_dump()
    data["source_lines"][0] = f"open('{marker.name}', 'w')"
    Trace.model_validate(data)
    assert not marker.exists()


def test_draft_rejects_unlinked_or_instruction_evidence():
    draft = {"intent": "content", "category": "definition", "objectives": [{"quote": "Invented fact",
        "outcome": "Explain", "method": "definition", "visual": "text", "capabilities": ["screen_content"]}]}
    assert not validate_output("A cell has a membrane.", json.dumps(draft))["valid"]
    draft["objectives"][0]["quote"] = "Explain a cell."
    assert not validate_output("Explain a cell.", json.dumps(draft))["valid"]
    draft["objectives"][0]["quote"] = "A cell has a membrane."
    assert compile_draft("A cell has a membrane.", Draft.model_validate(draft)).status == "needs_review"


def test_candidate_splits_and_dimension_mapping():
    rows, excluded = prepare()
    assert not {r["family"] for r in rows["train"]} & {r["family"] for r in rows["validation"]}
    assert "stack_1" in excluded and "queue_1" in excluded
    assert len(dimension_mapping()) == 60
    assert all(r["blueprint"]["status"] in ("needs_review", "needs_content") for rs in rows.values() for r in rs)
    manifest = json.loads((ROOT / "data/veim/blueprints_v3/manifest.json").read_text())
    assert manifest["counts"] == {k: len(v) for k, v in rows.items()}
    assert len({r["id"] for r in benchmark_rows()}) == len(benchmark_rows())


def test_dynamic_requirement_cannot_pass_as_text_or_unlinked_trace(monkeypatch):
    source = "A loop visits each item."
    draft = Draft.model_validate({"intent": "content", "category": "process", "objectives": [{
        "quote": source, "outcome": "Trace each visit", "method": "sequence",
        "visual": "sequence", "capabilities": ["code_trace"]}]})
    blueprint = compile_draft(source, draft)
    assert assess_trace_requirement(blueprint, "obj_0").state == "failed"
    assert assess_trace_requirement(blueprint, "obj_0", build("scan"), "unused.mp4").state == "failed"
    # A matching source still needs actual decoded validation, not a plan alone.
    trace = build("scan")
    data = trace.model_dump()
    data["source_lines"] = [source]
    for step in data["steps"]:
        step["line"] = 0
    linked = Trace.model_validate(data)
    monkeypatch.setattr("backend.app.veim.trace_render.validate", lambda *_: {"state": "passed", "states_checked": 7})
    assert assess_trace_requirement(blueprint, "obj_0", linked, "test.mp4").state == "passed"
