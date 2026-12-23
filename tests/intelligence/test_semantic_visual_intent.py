import copy

import pytest
from pydantic import ValidationError

from backend.app.engines.cinematic_state import evaluate
from backend.app.intelligence.semantic_visual_intent import (
    IntentError, PathIntent, ReviewedAlias, ReviewedNarration, ReviewedRelation, compile_intent, passages_for,
)


def example(source="Heat causes expansion.", source_id="lesson"):
    passages = passages_for(source, source_id)
    p = passages[0].id
    return {
        "scope":"conceptual_illustration",
        "entities":[
            {"id":"heat","kind":"process","role":"subject","term":{"passage_id":p,"quote":"Heat"},"label":"Heat"},
            {"id":"exp","kind":"state","role":"result","term":{"passage_id":p,"quote":"expansion"},"label":"expansion"}],
        "relationships":[{"id":"causes","source":"heat","target":"exp","kind":"cause","passages":[p]}],
        "objects":[{"id":"hot","entity":"heat","shape":"circle","placement":{"zone":"left"}},
                   {"id":"out","entity":"exp","shape":"rectangle","placement":{"relative_to":"hot","side":"right","gap":90}}],
        "connections":[{"id":"edge","relation":"causes","source":"hot","target":"out","directed":True}],
        "actions":[{"target":"out","kind":"move","start":.1,"end":.45,"destination":{"zone":"center"}},
                   {"target":"out","kind":"transform","start":.5,"end":.9,"target_shape":"diamond"}],
        "objectives":[{"id":"learn","description":"Identify the causal relationship","passages":[p],
                       "objects":["hot","out"],"requires_motion":True}],
        "narration":"Heat causes expansion.","narration_evidence":[p],
        "cues":[{"at":.5,"phrase":"causes expansion"}],
    }


def test_passages_are_stable_and_exact():
    text = "First sentence.\nSecond sentence!"
    p = passages_for(text, "one")
    assert p == passages_for(text, "one")
    assert p[0].id != passages_for(text, "two")[0].id
    assert all(text[s.start:s.end] == s.text for s in p)
    assert len(p) == 2


def test_connected_move_and_morph_follow_current_outline():
    intent = example()
    original = copy.deepcopy(intent)
    board, spec, audit = compile_intent(intent, "Heat causes expansion.", "lesson")
    assert intent == original
    assert len(board.connections) == 1 and board.connections[0].directed
    assert any(a.get("verification") == "explicit_source_grammar" for a in audit)
    frames = [evaluate(board, i, 101, [(0,0)]) for i in (12,45,70,90)]
    wires = [next(o for o in f if o["id"] == "uv.wire_edge") for f in frames]
    assert wires[0]["points"][1] != wires[1]["points"][1]
    assert wires[2]["points"][1] != wires[3]["points"][1]
    assert len(spec.objects) >= 5


def test_alias_requires_independent_review():
    data = example()
    data["entities"][0]["label"] = "Thermal input"
    with pytest.raises(IntentError, match="unreviewed_display_alias"):
        compile_intent(data, "Heat causes expansion.", "lesson")
    board, _, _ = compile_intent(data, "Heat causes expansion.", "lesson",
                                aliases=[ReviewedAlias("Heat", "Thermal input")])
    assert any(o.text == "Thermal input" for o in board.objects)


def test_multi_passage_needs_review_and_preserves_distinct_instances():
    source = "Heat is present. Expansion is observed."
    p, q = passages_for(source, "lesson")
    data = example()
    for e, passage, quote in zip(data["entities"], (p,q), ("Heat","Expansion")):
        e["term"] = {"passage_id":passage.id,"quote":quote}
    data["relationships"][0]["passages"] = [p.id,q.id]
    data["objectives"][0]["passages"] = [p.id,q.id]
    data["narration"] = source
    data["narration_evidence"] = [p.id,q.id]
    data["cues"] = []
    data["objects"].append({"id":"another","entity":"heat","shape":"circle","placement":{"zone":"right"}})
    with pytest.raises(IntentError, match="relationship_entailment_unverified"):
        compile_intent(data, source, "lesson")
    board, _, _ = compile_intent(data, source, "lesson",
        reviews=[ReviewedRelation("heat","exp","cause",(p.id,q.id))])
    assert len([o for o in board.objects if o.shape == "circle"]) == 2


def test_negation_and_missing_evidence_are_not_repaired():
    source = "Heat does not cause expansion."
    data = example(source)
    with pytest.raises(IntentError) as exc:
        compile_intent(data, source, "lesson")
    assert exc.value.category == "semantic_contradiction"
    data["entities"][0]["term"]["passage_id"] = "missing"
    with pytest.raises(IntentError, match="unknown_passage"):
        compile_intent(data, source, "lesson")


def test_explicit_coordinate_spaces_and_morph_topology():
    p = PathIntent(space="unit_box", vertices=[(0,0),(1,1)], target_vertices=[(0,1),(1,0)])
    assert p.normalized() == [(-1,-1),(1,1)]
    assert p.normalized(True) == [(-1,1),(1,-1)]
    with pytest.raises(ValidationError):
        PathIntent(space="normalized_box", vertices=[(0,0),(20,1)])
    with pytest.raises(ValidationError):
        PathIntent(space="unit_box", vertices=[(0,0),(1,1)], target_vertices=[(0,1),(1,0),(0,0)])


def test_missing_motion_and_simulation_are_explicit():
    data = example()
    data["actions"] = []
    with pytest.raises(IntentError, match="required_motion_missing"):
        compile_intent(data, "Heat causes expansion.", "lesson")
    data["scope"] = "verified_simulation"
    with pytest.raises(IntentError, match="specialized_adapter"):
        compile_intent(data, "Heat causes expansion.", "lesson")


def test_group_move_and_bad_layout():
    data = example()
    data["connections"] = []
    data["actions"] = [{"target":"pair","kind":"move","start":.1,"end":.8,"destination":{"zone":"center"}}]
    data["groups"] = [{"id":"pair","members":["hot","out"]}]
    for o in data["objects"]:
        o["group"] = "pair"
    board, _, audit = compile_intent(data, "Heat causes expansion.", "lesson")
    assert len([a for a in audit if "delta" in a]) == 2
    data["objects"][0]["placement"] = {"relative_to":"out","side":"left"}
    with pytest.raises(IntentError, match="cyclic_placement"):
        compile_intent(data, "Heat causes expansion.", "lesson")


def test_unavailable_transform_and_unresolved_requirements_fail_closed():
    data = example()
    data["actions"][1]["target_shape"] = None
    with pytest.raises(IntentError, match="unsupported_transform"):
        compile_intent(data, "Heat causes expansion.", "lesson")
    data["unresolved"] = ["Missing demonstration"]
    with pytest.raises(IntentError, match="declared_unresolved"):
        compile_intent(data, "Heat causes expansion.", "lesson")


def test_narration_paraphrase_requires_external_review():
    data = example()
    data["narration"] = "Heating produces expansion."
    data["cues"] = []
    with pytest.raises(IntentError, match="narration_entailment_unverified"):
        compile_intent(data, "Heat causes expansion.", "lesson")
    review = ReviewedNarration(data["narration"], tuple(data["narration_evidence"]))
    board, _, _ = compile_intent(data, "Heat causes expansion.", "lesson", narration_reviews=[review])
    assert board.narration == data["narration"]


def test_polygon_morph_and_bounded_auto_repair():
    data = example()
    data["objects"][1].update(shape="polygon", geometry={
        "space":"unit_box","vertices":[(0,0),(1,0),(1,1),(0,1)],
        "target_vertices":[(.5,0),(1,.5),(.5,1),(0,.5)]})
    data["actions"][1].pop("target_shape")
    board, _, _ = compile_intent(data, "Heat causes expansion.", "lesson")
    assert any(o.target for o in board.objects)
    data["actions"] = [{"target":"out","kind":"move","start":.1,"end":.8,
                        "destination":{"zone":"right"}}]
    data["objects"][0]["placement"] = {"zone":"left"}
    data["objects"][1]["placement"] = {"zone":"auto"}
    data["objects"].reverse()
    # The first automatic choice collides with the explicit left placement.
    _, _, audit = compile_intent(data, "Heat causes expansion.", "lesson")
    assert audit[0]["bounded_layout_repairs"]


def test_private_direction_reaches_existing_pipeline():
    from uuid import uuid4
    from backend.app.generation.pipeline import build
    from backend.app.intelligence.general_direction import LessonDirection
    from backend.app.orchestration.registry import registry
    plan, *_ = build(uuid4(), "Heat causes expansion.", "", [], registry())
    cid = plan.decision.bundle.scene_plan.scenes[0].concept_ids[0]
    direction = LessonDirection.model_validate({"scenes":[{
        "sources":[cid],"method":"relationship","strategy":"construct","elements":[],"links":[],
        "focus":"spatial","motion":"progressive","transition":"fade","bridge":"",
        "rationale":"Show the relationship with moving objects.",
        "semantic_intent":example(source_id=cid)}]})
    plan, execution, _, _ = build(uuid4(), "Heat causes expansion.", "", [], registry(),
                                  general_direction=direction)
    assert plan.visual_planning[0]["state"] == "semantic_intent"
    assert '"connections"' in execution.model_dump_json()


def test_intent_prompt_and_bad_output_are_offline():
    from experiments.semantic_visual_qwen import evaluate_result, prompt_for, render_board
    from pathlib import Path
    system, data = prompt_for("lesson", "Heat causes expansion.")
    assert "JSON schema" in system and "passages" in data
    assert evaluate_result("{", "lesson", "Heat causes expansion.")["status"] == "rejected"
    with pytest.raises(ValueError, match="Unsafe output name"):
        render_board(None, Path("/private/tmp"), "../unsafe")


def test_legacy_replay_does_not_invent_relationships():
    from experiments.semantic_visual_replay import translate
    proposal = {"mode":"visual","objects":[
        {"shape":"circle","label":"Heat","x":20,"y":40,"w":10,"h":10},
        {"shape":"rectangle","label":"expansion","x":75,"y":40,"w":10,"h":10}],
        "links":[{"a":0,"b":1,"directed":False}],"actions":[]}
    original = copy.deepcopy(proposal)
    compiled, report = translate(proposal, "Heat causes expansion.", "lesson", narration="Heat causes expansion.")
    assert compiled is None and proposal == original
    assert {i["code"] for i in report["issues"]} >= {
        "legacy_relationship_kind_unspecified","required_demonstration_has_no_dynamic_action"}
