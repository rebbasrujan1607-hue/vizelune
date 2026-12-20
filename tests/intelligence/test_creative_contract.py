from uuid import uuid4

import pytest

from backend.app.generation.pipeline import build
from backend.app.intelligence.creative_contract import CreativeDirection, compile_scene
from backend.app.intelligence.creative_geometry import crosses, envelope, port, route
from backend.app.intelligence.creative_layout import correct, issues, stage_flat_choreography
from backend.app.engines.cinematic_state import evaluate, storyboard_events
from backend.app.orchestration.registry import registry
from experiments.creative_luna_director import catalog
from tests.intelligence.test_gate_lesson import LESSON


def fixture_direction(ids):
    def node(id,kind,binding,x,y,scale=.65):
        return dict(id=id,kind=kind,binding=binding,label="",x=x,y=y,from_x=x,from_y=y,
                    scale=scale,enter=.01,settle=.15,layer=4,tone="primary")
    def beat(row,word):
        return dict(row=row,cue=word+" example",narration=word+" example shows the verified input and output.")
    def scene(indices,topics,nodes,beats,edges=()):
        return dict(concept_ids=[ids[i] for i in indices],topics=topics,teaching_goal="Explain the relationship",
                    metaphor="",nodes=nodes,edges=list(edges),beats=beats,camera_x=480,camera_y=240,
                    zoom=1,transition="cut",acceptance=["Check the signal states"])
    circuit = [node("a","bit","A",80,120),node("b","bit","B",80,320),
               node("na","gate","notA_gate",230,100),node("nb","gate","notB_gate",230,350),
               node("t1","gate","and1_gate",450,150),node("t2","gate","and2_gate",450,300),
               node("or","gate","or_gate",680,220),node("y","bit","Y",875,220),
               node("expr","formula","expression",480,410)]
    pairs = [("a","na"),("na","t1"),("b","t1"),("a","t2"),("b","nb"),("nb","t2"),
             ("t1","or"),("t2","or"),("or","y")]
    edges = [dict(source=a,target=b,route="elbow",start=.2,finish=.4) for a,b in pairs]
    return CreativeDirection.model_validate(dict(strategy="Teach the input relationship through the circuit.",
        scenes=[
            scene([0,1,2],["definition"],[node("a","bit","A",100,160),node("b","bit","B",100,310),
                  node("gate","gate","main_gate",480,235),node("y","bit","Y",820,235)],[beat(0,"First")]),
            scene([3],["circuit","expression"],circuit,[beat(1,"Second")],edges),
            scene([4],["table"],[node("table","table","table",350,235),node("y","bit","Y",750,235)],
                  [beat(i,w) for i,w in enumerate(("Zero","One","Two","Three"))]),
            scene([5,6,7,8],["changes"],[node("a","bit","A",150,160),node("b","bit","B",150,310),
                  node("y","bit","Y",760,235)],[beat(i,w) for i,w in enumerate(("Alpha","Beta","Gamma","Delta"))]),
            scene([9],["application"],[node("a","bit","expected",150,180),node("b","bit","observed",150,310),
                  node("y","bit","mismatch",750,235)],[beat(0,"Match"),beat(1,"Differ")]),
        ]))


def test_creative_grouping_compiles_through_existing_e07():
    expanded = (LESSON.replace("# XOR Gate", "# XOR Gate — Digital Electronics\n\n## Concept")
        .replace("## Boolean Expression", "The output is HIGH (1) when inputs differ. "
                 "The output is LOW (0) when inputs match.\n\n## Boolean Expression")
        .replace("\nWhen A", "\n\nWhen A"))
    row = (expanded,"")
    ids = [c["id"] for c in catalog(row)]
    direction = fixture_direction(ids)
    plan,execution,renders,_ = build(uuid4(),*row,[],registry(),creative_direction=direction)
    assert len(renders) == 5 and not execution.unresolved
    assert [c for s in plan.decision.bundle.scene_plan.scenes for c in s.concept_ids] == ids
    for t in execution.tasks:
        if t.request.capability == "render_manifest":
            assert t.arguments["storyboard"]["state_cues"]


def test_direction_rejects_missing_coverage_bad_circuit_and_bad_cues():
    ids = [f"con_{i}" for i in range(10)]
    direction = fixture_direction(ids)
    direction.validate_lesson(ids)
    direction.scenes[1].edges.pop()
    with pytest.raises(ValueError,match="circuit"):
        direction.validate_lesson(ids)
    direction = fixture_direction(ids)
    direction.scenes[2].beats[1].cue = "not in narration"
    with pytest.raises(ValueError,match="cues"):
        direction.validate_lesson(ids)


def test_authored_states_use_cue_times_and_verified_bits():
    direction = fixture_direction([f"con_{i}" for i in range(10)])
    board = compile_scene(direction.scenes[2],["con_demo"],["obj_demo"])
    cues = [{"start":i*30,"end":(i+1)*30,"text":b.narration} for i,b in enumerate(direction.scenes[2].beats)]
    events = storyboard_events(board,120,cues)
    assert events == [(0,0),(30,1),(60,2),(90,3)]
    for frame,row in events:
        items = evaluate(board,frame+10,120,events)
        assert all(i["signal"] in (0,1) for i in items if i["role"])


def test_circuit_routes_use_ports_and_avoid_unrelated_objects():
    direction = fixture_direction([f"con_{i}" for i in range(10)])
    staged, _ = stage_flat_choreography(direction)
    staged, _ = correct(staged)
    scene = staged.scenes[1]
    nodes = {n.id:n for n in scene.nodes}
    from backend.app.intelligence.creative_contract import BIT_BINDINGS, GATE_OUTPUT
    for edge in scene.edges:
        a,b = nodes[edge.source],nodes[edge.target]
        signal = BIT_BINDINGS.get(a.binding) or GATE_OUTPUT[a.binding]
        points = route(a,b,signal,scene.nodes,edge.route)
        assert points[0] == port(a,"out",signal) and points[-1] == port(b,"in",signal)
        assert all(not crosses(p,q,envelope(n)) for p,q in zip(points,points[1:])
                   for n in scene.nodes if n.id not in (a.id,b.id))
    assert not issues(scene)[0]


def test_table_highlight_tracks_exactly_one_verified_row():
    direction = fixture_direction([f"con_{i}" for i in range(10)])
    board = compile_scene(direction.scenes[2],["con_demo"],["obj_demo"])
    cues = [{"start":i*30,"end":(i+1)*30,"text":b.narration} for i,b in enumerate(direction.scenes[2].beats)]
    events = storyboard_events(board,120,cues)
    for i in range(4):
        items = evaluate(board,i*30+20,120,events)
        assert [x["id"] for x in items if x["id"].startswith("c.table.row")] == [f"c.table.row{i+1}"]


def test_comparison_correction_binds_existing_gate_to_meaningful_signals():
    direction = fixture_direction([f"con_{i}" for i in range(10)])
    scene = direction.scenes[-1]
    for name in ("A","B","Y"):
        n = scene.nodes[0].model_copy(update={"id":name.lower()+"_copy","binding":name})
        scene.nodes.append(n)
    corrected, changes = correct(direction)
    assert any(c.get("type") == "bind_comparison_to_gate" for c in changes)
    assert {n.binding for n in corrected.scenes[-1].nodes} == {"expected","observed","mismatch"}


def test_circuit_branches_and_pulses_follow_verified_logic():
    direction = fixture_direction([f"con_{i}" for i in range(10)])
    direction.scenes[1].beats[0].row = 0
    staged, _ = stage_flat_choreography(direction)
    staged, changes = correct(staged)
    assert any(c.get("type") == "demonstrate_circuit_branches" for c in changes)
    scene = staged.scenes[1]
    assert [b.row for b in scene.beats] == [0,1,2,3]
    board = compile_scene(scene,scene.concept_ids,[])
    wires = [o for o in board.objects if o.id.startswith("wire.")]
    assert len(wires) == 9 and all(o.pulse_stage < o.pulse_count for o in wires)
    events = [(i*30,i) for i in range(4)]
    from backend.app.engines.cinematic_state import logical_signals
    for frame in range(120):
        row = frame//30
        truth = logical_signals(board.motion,row)
        for item in evaluate(board,frame,120,events):
            if item.get("role"):
                assert item["signal"] == truth[item["role"]]
    assert board.camera[0].zoom < board.camera[-1].zoom
