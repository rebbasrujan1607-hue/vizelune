from uuid import uuid4
import asyncio
import json

import pytest

from backend.app.engines.cinematic_render import render_frame, universal_preview
from backend.app.engines.cinematic_state import storyboard_events
from backend.app.generation.pipeline import GenerationError, build
from backend.app.intelligence.visual_intelligence import GenerativeDirectorBrief, compile_proposal
from backend.app.orchestration.registry import registry
from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import Reply, Usage
from backend.app.ai.service import SemanticService, prepare
from backend.app.intelligence.creative_service import execute_direction, generative_direction_request
from backend.app.intelligence.models import IntelligenceInput
from backend.app.veim.visual_generate import expand_local, indexed_words

SOURCE = "A reservoir holds water. Water flows into a pipe."


def proposal():
    return {"mode":"visual", "required":True, "reason":"demonstration", "objects":[
        {"shape":"rectangle","label":"reservoir","x":25,"y":42,"w":15,"h":15},
        {"shape":"circle","label":"water","x":72,"y":42,"w":12,"h":12}],
        "links":[{"a":0,"b":1,"directed":False,"evidence":"A reservoir holds water."}],
        "actions":[{"target":0,"kind":"create","start":0,"end":.2}],
        "anchors":["A reservoir holds water."]}


def test_different_valid_plans_change_actual_frames():
    a = proposal()
    b = proposal()
    b["objects"][1].update(shape="diamond", x=60, y=68)
    boards = [compile_proposal(p, SOURCE, SOURCE, ["con_a"], ["obj_a"])[0] for p in (a, b)]
    images = []
    for board in boards:
        board, preview = universal_preview(board)
        assert preview["preview_issues"] == []
        events = storyboard_events(board, 121, [])
        images.append(render_frame(board, 80, 121, events, [], [], scale=.5).tobytes())
    assert images[0] != images[1]


@pytest.mark.parametrize("change", ["label", "evidence", "move", "anchor"])
def test_rejects_unfounded_or_inconsistent_plans(change):
    p = proposal()
    if change == "label":
        p["objects"][0]["label"] = "invented"
    elif change == "evidence":
        p["links"][0]["evidence"] = "Water flows into a pipe."
    elif change == "move":
        p["actions"].append({"target":0,"kind":"move","start":.3,"end":.8,"dx":10})
    else:
        p["anchors"] = ["invented"]
    with pytest.raises(ValueError):
        compile_proposal(p, SOURCE, SOURCE, ["con_a"], ["obj_a"])


def test_normal_build_uses_local_proposal_and_rejects_unresolved(monkeypatch):
    monkeypatch.setenv("VIZELUNE_LOCAL_VISUAL", "1")
    monkeypatch.setattr("backend.app.intelligence.local_visual.request_visuals",
        lambda items, cancel=None: {i["id"]: {"proposal": proposal(), "attempts": [{"state":"accepted"}]} for i in items})
    plan, execution, _, _ = build(uuid4(), SOURCE, "", [], registry())
    assert plan.visual_planning[0]["state"] == "model_visual"
    assert any(t.arguments.get("storyboard", {}).get("universal_evidence", {}).get("planner") ==
               "local_or_authorized_model" for t in execution.tasks
               if t.request.capability == "render_manifest")
    monkeypatch.setattr("backend.app.intelligence.local_visual.request_visuals",
        lambda items, cancel=None: {i["id"]: {"proposal": {"mode":"unresolved","required":True,"reason":"unsupported"}} for i in items})
    with pytest.raises(GenerationError, match="required visual"):
        build(uuid4(), "A reservoir holds water.", "", [], registry())


def test_verified_adapter_cannot_be_overridden():
    brief = GenerativeDirectorBrief(scenes=[proposal()])
    with pytest.raises(ValueError, match="Verified adapter"):
        brief.check([{"text":SOURCE,"available_methods":["logic"],"concept_id":"con_a","objective_ids":["obj_a"]}])


def test_provider_schema_requires_all_object_fields():
    def check(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                assert set(node["required"]) == set(node["properties"])
                assert node["additionalProperties"] is False
            assert "default" not in node
            for value in node.values():
                check(value)
        elif isinstance(node, list):
            for value in node:
                check(value)
    check(GenerativeDirectorBrief.provider_schema())


def test_word_spans_are_resolved_from_source_without_model_quotes():
    source = "A reservoir holds water. Water flows into a pipe."
    assert [m.group() for m in indexed_words(source)][:4] == ["A", "reservoir", "holds", "water"]
    raw = json.dumps({"mode":"visual", "required":True, "reason":"demonstration", "objects":[
        {"shape":"rectangle","span":[1,1],"x":25,"y":40,"w":15,"h":15},
        {"shape":"circle","span":[3,3],"x":70,"y":40,"w":12,"h":12}],
        "links":[{"a":0,"b":1}], "actions":[]})
    expanded = expand_local(raw, source)
    assert expanded["links"][0]["evidence"] == "reservoir holds water"
    assert compile_proposal(expanded, source, source, ["con_a"], ["obj_a"])[0]
    bad = json.loads(raw)
    bad["objects"][0]["span"] = [99,99]
    with pytest.raises(ValueError, match="word indices"):
        expand_local(json.dumps(bad), source)


def test_vector_proposals_use_bounded_trusted_geometry():
    p = {"mode":"visual", "required":True, "reason":"demonstration", "objects":[
        {"shape":"polygon", "label":"reservoir", "x":40, "y":40, "w":20, "h":20,
         "points":[[-1,-1],[1,-1],[0,1]], "target_points":[[-1,-1],[1,-1],[1,1]]}],
         "actions":[{"target":0,"kind":"transform","start":0,"end":1}]}
    assert compile_proposal(p, SOURCE, SOURCE, ["con_a"], ["obj_a"])[0]
    p["objects"][0]["points"][0] = [9,9]
    with pytest.raises(ValueError):
        compile_proposal(p, SOURCE, SOURCE, ["con_a"], ["obj_a"])


def test_local_worker_does_not_start_after_cancellation(monkeypatch, tmp_path):
    from threading import Event
    from backend.app.intelligence.local_visual import request_visuals
    import backend.app.intelligence.local_visual as local
    python = tmp_path / ".venv-veim-mlx/bin/python"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setattr(local, "ROOT", tmp_path)
    monkeypatch.setattr(local.subprocess, "Popen", lambda *a, **kw: pytest.fail("worker started"))
    cancel = Event()
    cancel.set()
    with pytest.raises(asyncio.CancelledError):
        request_visuals([{"id":"scene_a"}], cancel)


def test_authorized_provider_fixture_reaches_normal_compiler(tmp_path, monkeypatch):
    from backend.app.intelligence.visual_intelligence import GenerativeDirectorBrief
    source = "A reservoir holds water."
    data = IntelligenceInput(job_id=uuid4(), explanation=source)
    request, instructions = generative_direction_request(data, registry())
    quote, _, _ = prepare(request, output_type=GenerativeDirectorBrief, instructions=instructions)
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id="universal_visual_fixture",
        request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
    p = proposal()
    p["anchors"] = [source]
    class Fake:
        async def generate(self, **kwargs):
            return Reply("gpt-6-luna", "completed", False, json.dumps({"scenes":[p]}), Usage(100,0,0,100,20))
    monkeypatch.setattr("backend.app.ai.pricing.pricing_current", lambda: True)
    service = SemanticService(Ledger(tmp_path / "budget.db"), Fake(), live_enabled=True)
    direction, _ = asyncio.run(execute_direction(data, registry(), service, auth, generative=True))
    plan, execution, _, _ = build(data.job_id, source, "", [], registry(), general_direction=direction)
    assert plan.visual_planning[0]["state"] == "model_visual"
    assert any(t.arguments.get("storyboard", {}).get("universal_evidence", {}).get("planner") ==
               "local_or_authorized_model" for t in execution.tasks if t.request.capability == "render_manifest")
