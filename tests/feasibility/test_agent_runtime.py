"""Scripted host controls test the interface, not autonomous model intelligence."""
import json

import pytest

from experiments.v4_feasibility.runtime import Reject, Runtime


def submit(runtime, tool, args=None, version=None):
    return runtime.submit(json.dumps({"version": runtime.version if version is None else version,
                                      "tool": tool, "args": args or {}}))


def test_versions_are_immutable_and_stale_actions_are_rejected():
    r = Runtime("Heat causes expansion.", "test")
    p = next(iter(r.passages))
    assert submit(r, "entity", {"passage": p, "term": "Heat", "kind": "process",
                                "role": "subject"})["id"] == "e1"
    snapshot = r.snapshot()
    snapshot["entities"].clear()
    assert "e1" in r.snapshot()["entities"]
    assert submit(r, "inspect", {"section": "scene"}, version=0)["error"] == "stale_version"
    assert r.version == 1
    assert submit(r, "finalize")["error"] == "preview_required"
    assert submit(r, "entity", {"passage": p, "term": "invented", "kind": "process",
                                "role": "subject"})["error"] == "evidence_unresolved:ambiguous_or_missing_quote"
    assert r.version == 1


def test_feedback_and_bounded_revisions():
    r = Runtime("Heat causes expansion.", "test", max_revisions=1)
    p = next(iter(r.passages))
    assert submit(r, "preview")["error"] == "missing_requirements"
    submit(r, "entity", {"passage": p, "term": "Heat", "kind": "process", "role": "subject"})
    submit(r, "object", {"entity": "e1", "shape": "circle", "placement": {"zone": "left"}})
    assert submit(r, "remove", {"id": "e1"})["error"] == "referenced_id"
    assert submit(r, "place", {"object_id": "v1", "placement": {"zone": "right"}})["ok"]
    assert submit(r, "place", {"object_id": "v1", "placement": {"zone": "left"}})["error"] == "revision_budget"
    assert submit(r, "execute", {"code": "ignored"})["error"] == "unknown_tool"
    assert r.submit("not json")["error"] == "invalid_json"
    assert len(r.trace) == r.calls


def test_cancellation_and_call_limit():
    r = Runtime("Heat causes expansion.", "test", max_calls=1)
    submit(r, "inspect", {"section": "source"})
    with pytest.raises(Reject, match="tool_budget"):
        submit(r, "inspect", {"section": "scene"})
    r.cancel()
    with pytest.raises(Reject, match="cancelled"):
        submit(r, "inspect", {"section": "scene"})


def test_host_attaches_snapshot_version_to_model_proposal():
    r = Runtime("Heat causes expansion.", "test")
    p = next(iter(r.passages))
    raw = json.dumps({"tool": "entity", "args": {"passage": p, "term": "Heat",
                                                 "kind": "process", "role": "subject"}})
    assert r.submit(raw, host_version=0)["id"] == "e1"
    assert r.submit(raw, host_version=0)["error"] == "stale_version"
    assert r.submit('{"version":1,"tool":"inspect","args":{"section":"scene"}}',
                    host_version=1)["error"] == "invalid_envelope"


def test_scripted_preview_rejection_and_placement_recovery():
    """Host regression only; this is not model-generated correction evidence."""
    r = Runtime("Heat causes expansion.", "test")
    p = next(iter(r.passages))
    for term, kind, role in (("Heat", "process", "subject"), ("expansion", "state", "result")):
        assert submit(r, "entity", {"passage": p, "term": term, "kind": kind, "role": role})["ok"]
    assert submit(r, "relation", {"source": "e1", "target": "e2", "kind": "cause",
                                  "passages": [p]})["ok"]
    for entity, shape in (("e1", "circle"), ("e2", "rectangle")):
        assert submit(r, "object", {"entity": entity, "shape": shape, "placement": {"zone": "left"}})["ok"]
    assert submit(r, "connection", {"relation": "r1", "source": "v1", "target": "v2"})["ok"]
    assert submit(r, "action", {"target": "v2", "kind": "move", "start": .2, "end": .8,
                                "destination": {"zone": "center"}})["ok"]
    assert submit(r, "objective", {"description": "Identify the causal relationship", "passages": [p],
                                   "objects": ["v1", "v2"]})["ok"]
    assert submit(r, "narration", {"passages": [p]})["ok"]
    assert submit(r, "preview")["error"] in ("geometry:objects_overlap", "geometry:invalid_connection_geometry")
    assert submit(r, "place", {"object_id": "v2", "placement": {
        "relative_to": "v1", "side": "right", "gap": 90}})["ok"]
    preview = submit(r, "preview")
    assert preview["ok"], preview
    assert len(preview["validation_ids"]) == 2
    assert r.corrections[0]["result"].status == "resolved"
    assert r.corrections[0]["result"].followup_validation_id == r.validation_id
    assert submit(r, "place", {"object_id": "v2", "placement": {
        "relative_to": "v1", "side": "right", "gap": 100}})["ok"]
    assert r.corrections[0]["result"].status == "applied" and r.validation_id is None
    assert submit(r, "finalize")["error"] == "preview_required"
    assert submit(r, "preview")["ok"]
    assert r.corrections[0]["result"].status == "resolved"
    assert submit(r, "finalize")["finalized"] and r.board is not None
