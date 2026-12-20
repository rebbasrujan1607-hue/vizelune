import pytest

from backend.app.ai.contracts import SemanticOutput
from backend.app.intelligence.cinematic import CreativeAdvice, storyboard
from backend.app.intelligence.director import MotionPlan, narration_cue
from backend.app.intelligence.gate_lesson import expected_rows
from backend.app.engines.cinematic_render import layout_report
from experiments.luna_cinematic_lesson import make_request, validate_advice


def scene():
    return {"concept_id":"con_demo","objectives":["obj_demo"],"kind":"gate_compare",
            "gate":"xor","rows":expected_rows("xor"),"order":[0,1],"goal":"Compare two bits",
            "strategy":"compare"}


def test_direction_is_bound_to_source_and_changes_the_executed_board():
    s = scene()
    a = CreativeAdvice(strategy="compare",focus="relationships",composition="spatial",
                       choreography="pulse",narration_style="question",rationale="Compare the bits.")
    output = SemanticOutput(items=[{"concept_id":"con_demo","objective_ids":["obj_demo"],
        "source_ids":["src_scene_01"],"text":a.model_dump_json()}],unresolved_objective_ids=[])
    advice = validate_advice(output,[s])["con_demo"]
    motion = MotionPlan(kind="gate_compare",title="XOR",gate="xor",rows=expected_rows("xor"))
    baseline, directed = storyboard(motion), storyboard(motion,advice)
    assert baseline.objects != directed.objects
    assert directed.motion == baseline.motion
    assert narration_cue(motion,advice.narration_style) == "Do the expected and observed bits match?"
    assert layout_report(directed,300,[(i*75,i) for i in range(4)]) == []
    output.items[0].source_ids = ["src_other"]
    with pytest.raises(ValueError):
        validate_advice(output,[s])


def test_request_includes_capability_catalog_and_only_luna():
    req = make_request([scene()])
    assert req.model == "gpt-6-luna"
    assert {e.source_id for e in req.excerpts} == {"src_catalog","src_scene_01"}
    assert "OPENAI_API_KEY" not in req.model_dump_json()
