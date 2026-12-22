"""Reusable E12 logic compositions built from verified gate states.

The layout is domain specific; teaching selection and scene contracts are not.
"""
from types import SimpleNamespace

from .cinematic import Storyboard
from .creative_contract import CreativeScene, compile_scene
from .general_direction import guide_authored_scene


def logic_storyboard(motion, narration, concept_ids, objective_ids, advice=None):
    gate = motion.gate
    if not gate:
        raise ValueError("A verified gate is required")
    nodes, edges = [], []

    def node(id, kind, binding, x, y, scale=1, enter=.01, settle=.15, label=""):
        nodes.append(dict(id=id, kind=kind, binding=binding, label=label, x=x, y=y,
                          from_x=x, from_y=y, scale=scale, enter=enter, settle=settle,
                          layer=4, tone="signal" if kind == "bit" else "primary"))

    def edge(a, b):
        by_id = {n["id"]: n for n in nodes}
        start = max(by_id[a]["settle"], by_id[b]["settle"]) + .01
        edges.append(dict(source=a, target=b, route="elbow", start=start, finish=min(.98, start+.12)))

    if motion.kind == "gate_circuit" and gate == "xor":
        topics = ["circuit", "expression"]
        for args in [
            ("a","bit","A",75,170,.9,.01,.12), ("b","bit","B",75,300,.9,.01,.12),
            ("na","gate","notA_gate",245,90,.78,.10,.23),
            ("nb","gate","notB_gate",245,340,.78,.10,.23),
            ("t1","gate","and1_gate",465,135,.78,.22,.36),
            ("t2","gate","and2_gate",465,285,.78,.22,.36),
            ("or","gate","or_gate",685,210,.78,.35,.49),
            ("y","bit","Y",865,210,.9,.48,.59),
            ("formula","formula","expression",480,410,.85,.58,.75),
        ]:
            node(*args)
        for a,b in (("a","na"),("b","nb"),("na","t1"),("b","t1"),("a","t2"),
                    ("nb","t2"),("t1","or"),("t2","or"),("or","y")):
            edge(a,b)
    else:
        table = motion.kind == "gate_table"
        compare = motion.kind == "gate_compare" and gate in ("xor", "xnor")
        topics = ["table"] if table else ["application"] if compare else ["definition"]
        if table:
            node("table","table","table",250,235,.95,.01,.18)
            node("title","label","none",250,65,.8,.01,.15,"Truth table")
            ax, bx, gx, gy, scale, yx = 540, 540, 730, 235, .72, 885
        elif compare:
            node("title","label","none",480,65,.9,.01,.15,"Compare inputs")
            ax, bx, gx, gy, scale, yx = 150, 150, 480, 235, 1.2, 845
        else:
            ax, bx, gx, gy, scale, yx = 125, 125, 480, 235, 1.3, 835
            if motion.kind == "gate_circuit":
                topics = ["expression"]
                node("formula","formula","expression",480,400,.85,.20,.40)
        ay, by = (155, 305) if not table else (165, 305)
        node("a","bit","expected" if compare else "A",ax,ay,.85,.01,.13)
        if gate != "not":
            node("b","bit","observed" if compare else "B",bx,by,.85,.01,.13)
        node("gate","gate","main_gate",gx,gy,scale,.08,.22)
        node("y","bit","mismatch" if compare else "Y",yx,gy,.85,.20,.33)
        edge("a","gate")
        if gate != "not":
            edge("b","gate")
        edge("gate","y")

    scene = CreativeScene.model_validate(dict(concept_ids=concept_ids, topics=topics,
        teaching_goal="Explain the verified input and output relationship.", metaphor="",
        nodes=nodes, edges=edges,
        beats=[dict(row=0, narration="Start with the input signals.", cue="Start with the input signals.")],
        camera_x=480, camera_y=240, zoom=1, transition="cut",
        acceptance=["Check the canonical gate states."]))
    board = compile_scene(scene, concept_ids, objective_ids, gate=gate)
    board = Storyboard.model_validate({**board.model_dump(), "motion": motion.model_dump(),
        "narration": narration, "state_cues": [], "anchors": []})
    if advice:
        guidance = SimpleNamespace(focus=advice.composition, motion=advice.choreography,
                                   strategy=advice.strategy, transition=board.transition)
        board = guide_authored_scene(board, [guidance])
    return board
