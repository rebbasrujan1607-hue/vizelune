import asyncio
import json
import sqlite3
from uuid import uuid4

import pytest

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.errors import AIError, ReferenceError
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import Reply, Usage
from backend.app.ai.service import SemanticService, prepare
from backend.app.engines.cinematic_render import layout_report
from backend.app.engines.cinematic_state import storyboard_events
from backend.app.generation.pipeline import build
from backend.app.intelligence.cinematic import Storyboard
from backend.app.intelligence.creative_service import (
    INDEXED_INSTRUCTIONS, direction_catalog, execute_direction, indexed_direction_request, label_options,
)
from backend.app.intelligence.general_direction import IndexedDirectorBrief
from backend.app.intelligence.models import IntelligenceInput
from backend.app.orchestration.registry import registry
from experiments.product_first_benchmarks import SOURCES


def fixture_brief(items):
    scenes = []
    for item in items:
        domain = item["available_methods"][0] in ("logic", "formula", "code", "graph")
        labels = label_options(item["text"])
        scenes.append(dict(method_index=0, label_indices=[] if domain else list(range(min(2, len(labels)))),
                           strategy="construct", focus="balanced", motion="progressive", transition="fade",
                           rationale="Reveal the source relationship in a readable order."))
    return {"scenes": scenes}


class Provider:
    def __init__(self, body):
        self.body, self.calls = body, 0

    async def generate(self, **kwargs):
        self.calls += 1
        return Reply("gpt-6-luna", "completed", False, json.dumps(self.body), Usage(100, 0, 0, 100, 20))


@pytest.mark.parametrize("source", SOURCES.values())
def test_indexed_direction_compiles_through_normal_pipeline(source, tmp_path, monkeypatch):
    monkeypatch.setattr("backend.app.ai.pricing.pricing_current", lambda: True)
    data = IntelligenceInput(job_id=uuid4(), explanation=source)
    items = direction_catalog(data, registry())
    request = indexed_direction_request(data, registry())
    quote, _, _ = prepare(request, output_type=IndexedDirectorBrief, instructions=INDEXED_INSTRUCTIONS)
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id="creative_closure_test",
                              request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
    provider = Provider(fixture_brief(items))
    service = SemanticService(Ledger(tmp_path / "ledger.db"), provider, live_enabled=True)
    direction, _ = asyncio.run(execute_direction(data, registry(), service, auth, indexed=True))
    _, execution, renders, _ = build(data.job_id, source, "", [], registry(), general_direction=direction)
    assert renders and not execution.unresolved and provider.calls == 1
    for task in execution.tasks:
        if task.request.capability != "render_manifest" or not task.arguments.get("storyboard"):
            continue
        board = Storyboard.model_validate(task.arguments["storyboard"])
        frames = 300
        events = storyboard_events(board, frames, [])
        assert not layout_report(board, frames, events)


@pytest.mark.parametrize("change,reason", [
    (lambda b: b["scenes"].pop(), "scene_count"),
    (lambda b: b["scenes"][0].update(method_index=3), "unavailable_method"),
    (lambda b: b["scenes"][0].update(label_indices=[99]), "label_index"),
    (lambda b: b["scenes"][0].update(label_indices=[0, 0]), "duplicate_label"),
])
def test_rejections_are_precise_and_do_not_retain_source(change, reason, tmp_path, monkeypatch):
    monkeypatch.setattr("backend.app.ai.pricing.pricing_current", lambda: True)
    source = (SOURCES["nor-gate"] if reason == "unavailable_method" else
              "A sequence has a first item. Next comes another item.\n\nThe final item completes the sequence.")
    data = IntelligenceInput(job_id=uuid4(), explanation=source)
    items = direction_catalog(data, registry())
    body = fixture_brief(items)
    change(body)
    request = indexed_direction_request(data, registry())
    quote, _, _ = prepare(request, output_type=IndexedDirectorBrief, instructions=INDEXED_INSTRUCTIONS)
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id="creative_closure_test",
                              request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
    service = SemanticService(Ledger(tmp_path / "ledger.db"), Provider(body), live_enabled=True)
    with pytest.raises(AIError) as err:
        asyncio.run(execute_direction(data, registry(), service, auth, indexed=True))
    assert err.value.diagnostic["reason"] == reason
    assert "sequence" not in str(err.value.diagnostic)
    with sqlite3.connect(tmp_path / "ledger.db") as db:
        assert db.execute("SELECT status FROM reservations").fetchone() == ("settled",)


def test_phase_budget_counts_settled_and_uncertain_atomically(tmp_path):
    ledger = Ledger(tmp_path / "ledger.db", phase_budget=(("product_first_", "creative_closure_"), 20_000_000))
    def auth(name, limit):
        return SpendAuthorization(scope="cinematic_upgrade", approval_id=name, request_digest="a"*64,
                                  max_request_nanos=limit)
    ledger.reserve(15_000_000, "gpt-6-luna", auth("product_first_old", 15_000_000))
    with pytest.raises(AIError, match="budget_exhausted"):
        ledger.reserve(5_000_001, "gpt-6-luna", auth("creative_closure_new", 6_000_000))
    ledger.reserve(5_000_000, "gpt-6-luna", auth("creative_closure_new", 5_000_000))


def test_composition_is_source_bound_and_preserves_full_narration():
    from backend.app.intelligence.general_direction import automatic_scene, compose_teaching_scene
    text = "A larger pressure causes more flow. Therefore the liquid moves faster."
    scene = automatic_scene("con_test", text, None)
    assert scene.method == "relationship"
    board = compose_teaching_scene(scene, ["con_test"], ["obj_test"], text)
    assert board.narration == text
    assert any(o.id.startswith("flow.") for o in board.objects)
    assert not layout_report(board, 300, storyboard_events(board, 300, []))


def test_explicit_changing_quantities_are_linked_not_fragmented():
    from backend.app.intelligence.general_direction import automatic_scene, compose_teaching_scene
    text = "# Linear relationship\n\nAs x increases, y decreases."
    scene = automatic_scene("con_test", text, None)
    # The generic fallback never invents a relationship from a heading.
    assert all(e.quote in text and "Linear relationship" not in e.quote for e in scene.elements)
    scene = automatic_scene("con_test", "A negative slope means that y decreases as x increases.", None)
    assert scene.method == "relationship"
    assert [e.quote for e in scene.elements] == ["y decreases", "x increases"]
    board = compose_teaching_scene(scene, ["con_test"], ["obj_test"], "y decreases as x increases.")
    assert any(o.id.startswith("flowpoint.") for o in board.objects)
    assert not layout_report(board, 300, storyboard_events(board, 300, []))


def test_named_application_lamps_follow_verified_gate_states():
    from backend.app.engines.cinematic_state import evaluate
    from backend.app.intelligence.logic_scene import label_signals, logic_storyboard
    from backend.app.intelligence.gate_teaching import polish_gate_board
    from backend.app.intelligence.director import MotionPlan
    from backend.app.intelligence.gate_lesson import expected_rows
    motion = MotionPlan(kind="gate_rule", title="NOR", gate="nor", rows=[list(r) for r in expected_rows("nor")])
    board = label_signals(polish_gate_board(logic_storyboard(motion, "Compare the signals.", ["con_a"], ["obj_a"])),
                          {"A": "first alarm", "B": "second alarm", "Y": "clear signal"})
    for i, row in enumerate(motion.rows):
        objects = evaluate(board, 0, 300, [(0, i)])
        ids = {o["id"] for o in objects}
        for signal, value in zip(("a", "b", "y"), row):
            assert (f"lamp.{signal}.{i}.0" in ids) == bool(value)
