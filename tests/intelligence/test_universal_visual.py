import asyncio
from uuid import uuid4

import pytest

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import Reply, Usage
from backend.app.ai.service import SemanticService, prepare
from backend.app.engines.cinematic_render import universal_preview
from backend.app.engines.cinematic_state import evaluate, storyboard_events
from backend.app.generation.pipeline import build
from backend.app.intelligence.cinematic import CameraPose
from backend.app.intelligence.creative_service import (
    UNIVERSAL_INSTRUCTIONS, execute_direction, universal_direction_request,
)
from backend.app.intelligence.models import IntelligenceInput
from backend.app.intelligence.semantic_world import extract_world
from backend.app.intelligence.universal_planner import UniversalDirectorBrief, default_choice, universal_board
from backend.app.intelligence.universal_visual import UniversalScene, VisualAction, VisualObject, compile_visual
from backend.app.orchestration.registry import registry


@pytest.mark.parametrize("source,kind,layout", [
    ("The bundle contains a seal and a tag.", "contains", "containment"),
    ("A courier moves from the desk to the shelf.", "transfer", "transfer"),
    ("A switch causes a signal. A signal triggers a response.", "cause", "network"),
    ("The first amount is greater than the second amount.", "compare", "comparison"),
    ("The temperature increases as the pressure increases.", "covary", "comparison"),
    ("The sample transforms into a solid.", "transform", "transformation"),
])
def test_explicit_relationships_compile_and_preview(source, kind, layout):
    board, world, spec = universal_board(source, source, ["con_a"], ["obj_a"])
    assert world.relations[0].kind == kind
    assert board.universal_evidence.scope == "source_asserted_conceptual"
    from backend.app.intelligence.universal_planner import default_choice
    assert default_choice(world).layout == layout
    assert all(source[s.start:s.end] == s.text for e in world.entities for s in e.evidence)
    assert spec.objects and universal_preview(board)[1]["preview_issues"] == []
    assert any(o.id == "scope_label" and "Conceptual" in o.text for o in spec.objects)
    events = storyboard_events(board, 121, [])
    assert evaluate(board, 100, 121, events)


@pytest.mark.parametrize("source", [
    "The switch does not cause a signal.",
    "The switch may cause a signal.",
    "Explain how the bundle works.",
    "A switch causes a switch.",
])
def test_no_invented_relationships(source):
    assert not extract_world(source).relations
    assert universal_board(source, source, ["con_a"], ["obj_a"]) is None


def test_actions_groups_and_bounds_are_declarative():
    objects = [
        VisualObject(id="group", shape="group", x=400, y=200),
        VisualObject(id="shape", shape="polygon", parent="group", x=0, y=0, width=80, height=80,
            points=[(-1,-1),(1,-1),(1,1),(-1,1)], target_points=[(0,-1),(1,0),(0,1),(-1,0)],
            filled=True),
        VisualObject(id="copy", shape="polygon", copy_of="shape", x=600, y=200,
            points=[(-1,-1),(1,-1),(1,1),(-1,1)]),
    ]
    actions = [VisualAction(target="group", kind="move", start=0, end=.2, delta=(30, 0)),
        VisualAction(target="shape", kind="transform", start=.2, end=.4),
        VisualAction(target="shape", kind="fill", start=.4, end=.55),
        VisualAction(target="shape", kind="drain", start=.55, end=.7),
        VisualAction(target="shape", kind="color", start=.7, end=.8),
        VisualAction(target="shape", kind="rotate", start=.8, end=1, degrees=30),
        VisualAction(target="copy", kind="duplicate", start=.1, end=.3)]
    spec = UniversalScene(objects=objects, actions=actions, camera=[CameraPose(at=0,x=480,y=240)])
    board = compile_visual(spec, "A conceptual illustration.", ["con_a"], ["obj_a"], "uv.test")
    shape = next(o for o in board.objects if o.id == "uv.shape")
    assert shape.poses[-1].x == 430 and shape.poses[-1].tint == 1
    assert shape.poses[-1].morph == 1
    assert shape.poses[-1].stretch_y == pytest.approx(.05)
    assert next(o for o in board.objects if o.id == "uv.copy").points == shape.points
    with pytest.raises(ValueError):
        UniversalScene(objects=[objects[0].model_copy(update={"parent": "group"})],
                       camera=[CameraPose(at=0,x=480,y=240)])
    with pytest.raises(ValueError):
        UniversalScene(objects=objects, actions=[actions[1], actions[1]], camera=spec.camera)


def test_normal_build_and_offline_director_use_real_composition(tmp_path, monkeypatch):
    source = "A switch causes a signal. A signal triggers a response."
    data = IntelligenceInput(job_id=uuid4(), explanation=source)
    request = universal_direction_request(data, registry())
    quote = prepare(request, output_type=UniversalDirectorBrief, instructions=UNIVERSAL_INSTRUCTIONS)[0]
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id="universal_visual_test",
                              request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
    class Fake:
        async def generate(self, **kwargs):
            return Reply("gpt-6-luna", "completed", False,
                '{"scenes":[{"layout_index":0,"glyphs":["polygon","circle","rectangle"],'
                '"focus_index":1,"animation":"trace"}]}', Usage(100,0,0,100,20))
    monkeypatch.setattr("backend.app.ai.pricing.pricing_current", lambda: True)
    service = SemanticService(Ledger(tmp_path / "budget.db"), Fake(), live_enabled=True)
    direction, _ = asyncio.run(execute_direction(data, registry(), service, auth, universal=True))
    assert direction.scenes[0].universal.animation == "trace"
    for selected in (None, direction):
        _, execution, _, _ = build(data.job_id, source, "", [], registry(), general_direction=selected)
        from backend.app.intelligence.cinematic import Storyboard
        boards = [Storyboard.model_validate(t.arguments["storyboard"]) for t in execution.tasks
                  if t.request.capability == "render_manifest" and t.arguments.get("storyboard")]
        assert len(boards) == 1 and boards[0].universal_evidence
        if selected:
            assert any(o.id.startswith("uv.trace_") for o in boards[0].objects)


def test_director_cannot_drop_entities_or_choose_unavailable_layout():
    items = [{"text": "A switch causes a signal.", "available_methods": ["statement"]}]
    draft = UniversalDirectorBrief.model_validate({"scenes": [{"layout_index":0, "glyphs":["circle"],
                                                               "focus_index":0, "animation":"trace"}]})
    with pytest.raises(ValueError, match="Invalid visual choice"):
        draft.choices(items)


@pytest.mark.parametrize("source,layout", [
    ("The bundle contains a seal and a tag.", "cluster"),
    ("A switch causes a signal. A signal triggers a response.", "sequence"),
])
def test_alternate_compositions_are_executable(source, layout):
    world = extract_world(source)
    choice = default_choice(world).model_copy(update={"layout": layout})
    board, _, _ = universal_board(source, source, ["con_a"], ["obj_a"], choice)
    assert universal_preview(board)[1]["preview_issues"] == []


def test_visual_components_are_bounded_and_compile():
    from backend.app.intelligence.visual_components import code_display, collection, graph, table
    objects = (table("table", [["A", "B"], ["1", "2"]], x=230, y=130)
               + graph("graph", [(0, 1), (1, 2), (2, 4)], x=650, y=150)
               + code_display("code", ["value = 1", "print(value)"], x=260, y=360)
               + collection("items", ["one", "two"], x=650, y=360))
    spec = UniversalScene(objects=objects, camera=[CameraPose(at=0, x=480, y=240)])
    board = compile_visual(spec, "An illustration.", ["con_a"], ["obj_a"], "uv.test")
    assert any(o.id == "uv.graph_curve" for o in board.objects)
    with pytest.raises(ValueError):
        graph("graph", [(0, float("nan")), (1, 2)], x=0, y=0)
    with pytest.raises(ValueError):
        code_display("code", ["a\nb"], x=0, y=0)
    with pytest.raises(ValueError):
        table("table", [["x"], ["x", "y"]], x=0, y=0)


def test_unparsed_overflow_is_reported():
    world = extract_world("A switch causes a signal. " + ("An unsupported sentence. " * 25))
    assert world.unrepresented_count == 25 and len(world.unparsed) == 20


def test_moving_relationship_cannot_be_rendered_as_steady():
    world = extract_world("A courier moves from the desk to the shelf.")
    with pytest.raises(ValueError, match="state change"):
        default_choice(world).model_copy(update={"animation": "steady"}).check(world)


def test_director_positions_reach_the_renderer_without_executable_code():
    source = "A switch causes a signal. A signal triggers a response."
    items = [{"text": source, "available_methods": ["statement"]}]
    draft = UniversalDirectorBrief.model_validate({"scenes": [{
        "layout_index": 2, "glyphs": ["rectangle", "circle", "polygon"], "focus_index": 1,
        "animation": "trace", "positions": [[0, .1], [.5, .8], [1, .2]],
    }]})
    choice = draft.choices(items)[0]
    board, _, spec = universal_board(source, source, ["con_a"], ["obj_a"], choice)
    assert any(o.id == "trace_1" for o in spec.objects)
    assert universal_preview(board)[1]["preview_issues"] == []
    bad = draft.model_copy(update={"scenes": [draft.scenes[0].model_copy(
        update={"positions": [(0, 0), (.1, 0), (1, 0)]})]})
    with pytest.raises(ValueError, match="too close|left to right"):
        bad.choices(items)


def test_association_is_not_drawn_as_a_causal_arrow():
    source = "The level rises as pressure rises. Pressure causes motion."
    world = extract_world(source)
    choice = default_choice(world).model_copy(update={"animation": "trace"})
    _, _, spec = universal_board(source, source, ["con_a"], ["obj_a"], choice)
    assert next(o for o in spec.objects if o.id == "edge_0").shape == "path"
    assert next(o for o in spec.objects if o.id == "edge_1").shape == "arrow"
    assert not any(o.id == "trace_0" for o in spec.objects)
