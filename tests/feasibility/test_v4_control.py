"""Tests of the offline policy boundary, not an OS sandbox."""
import builtins
import io
import os
import socket
import subprocess

import pytest

from experiments.v4_feasibility.agent import FeasibilitySession, ToolDenied, tool_catalog
from experiments.v4_feasibility.control import run_control
from experiments.v4_feasibility.research import Lookup, ResearchDenied, example_research


def session(**kw):
    return FeasibilitySession("Heat causes expansion.", example_research(), **kw)


@pytest.mark.parametrize("tool,payload", [
    ("execute", {"command": "echo forbidden"}),
    ("read_file", {"path": "../../.env"}),
    ("read_credentials", {}),
    ("fetch", {"url": "http://127.0.0.1/"}),
    ("research_lookup", {"source_ids": ["file:///etc/passwd"]}),
    ("research_lookup", {"source_ids": ["http://169.254.169.254/"]}),
    ("research_lookup", {"source_ids": ["../../.env"]}),
    ("research_lookup", {"source_ids": ["fixture_heat"], "api_key": "synthetic"}),
])
def test_research_denies_unapproved_access_without_io(monkeypatch, tool, payload):
    def forbidden(*args, **kwargs):
        raise AssertionError("unexpected external access")

    s = session()
    monkeypatch.setattr(builtins, "open", forbidden)
    monkeypatch.setattr(io, "open", forbidden)
    monkeypatch.setattr(os, "open", forbidden)
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    with pytest.raises(ToolDenied):
        s.call("researcher", tool, payload)
    assert "synthetic" not in str(s.trace)
    assert s.state == "draft"


def test_roles_and_finalization_are_enforced():
    s = session()
    with pytest.raises(ToolDenied, match="permission_denied"):
        s.call("researcher", "add_object", {})
    with pytest.raises(ToolDenied, match="preview_required"):
        s.call("reviewer", "finalize", {})
    with pytest.raises(ToolDenied):
        s.call("reviewer", "revise_placement", {})
    assert s.board is None


def test_research_provenance_and_conflict():
    r = example_research()
    found = r.lookup(Lookup(source_ids=["fixture_heat", "fixture_counter"]))
    assert found["status"] == "contradiction_requires_review"
    assert found["conflicting_claims"] == ["counter_c"]
    assert found["claims"][0]["passage_id"] == "heat_p1"
    with pytest.raises(ResearchDenied):
        r.lookup(Lookup(source_ids=["fixture_heat", "fixture_heat"]))


def test_bounded_control_rejects_and_revises_geometry():
    s = run_control()
    assert s.state == "finalized" and s.board is not None
    assert s.revisions == 1
    assert any(e.get("outcome") == "geometry:objects_overlap" for e in s.trace)
    with pytest.raises(ToolDenied, match="session_finalized"):
        s.call("director", "inspect", {})


def test_edit_invalidates_preview_and_revision_budget():
    s = run_control()
    s.state = "previewed"  # trusted fixture simulates a reviewer returning the draft
    s.call("director", "revise_placement", {"object_id": "out",
           "placement": {"relative_to": "hot", "side": "right"}})
    assert s.state == "draft" and s.board is None
    with pytest.raises(ToolDenied, match="preview_required"):
        s.call("reviewer", "finalize", {})
    with pytest.raises(ToolDenied, match="revision_budget_exhausted"):
        s.call("director", "revise_placement", {"object_id": "out", "placement": {"zone": "right"}})


def test_tool_budget_and_catalog():
    s = session(max_calls=1)
    assert s.call("director", "inspect", {})["state"] == "draft"
    with pytest.raises(ToolDenied, match="tool_budget_exhausted"):
        s.call("director", "inspect", {})
    assert "execute" not in tool_catalog()
    assert tool_catalog()["finalize"]["roles"] == ["reviewer"]
    group = session()
    assert group.call("director", "add_group", {"id": "pair", "members": ["hot", "out"]})["state"] == "draft"
    assert group.call("director", "inspect", {})["counts"]["groups"] == 1
