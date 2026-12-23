"""Reusable E12 logic compositions built from verified gate states.

The layout is domain specific; teaching selection and scene contracts are not.
"""
from types import SimpleNamespace

from .cinematic import Storyboard
from .creative_contract import CreativeScene, compile_scene
from .general_direction import guide_authored_scene


def signal_aliases(text):
    """Accept only explicit, bounded source definitions of A, B and Y."""
    import re
    found = re.findall(r"\b([ABY]) represents (?:the )?([A-Za-z][A-Za-z ]{0,23})(?=[;.\n]|$)", text)
    aliases = {signal: label.strip() for signal, label in found}
    return aliases if len(found) == 3 and set(aliases) == {"A", "B", "Y"} else None


def label_signals(board, aliases):
    """Show named application signals as checked indicator lamps."""
    from .cinematic import path, pose, track
    objects = []
    for obj in board.objects:
        signal = {"label.a": "A", "label.b": "B", "label.y": "Y"}.get(obj.id)
        if signal:
            obj = obj.model_copy(update={"text": f"{signal}: {aliases[signal]}", "font_size": 16})
        objects.append(obj)
        if obj.id not in ("signal.a", "signal.b", "signal.y") or obj.shape != "circle" or not obj.signal:
            continue
        end = obj.poses[-1]
        x, y, signal = end.x, end.y, obj.signal
        poses = [pose(0, x, y), pose(1, x, y)]
        objects.append(track(f"lamp.{signal.lower()}.rim", "circle", poses, radius=36,
                             signal=signal, stroke_width=2, layer=3))
        # Rays appear only for rows in which this actual signal is high.
        column = {"A": 0, "B": 1, "Y": -1}[signal]
        for row_index, row in enumerate(board.motion.rows):
            if not row[column]:
                continue
            for ray, points in enumerate(([(x-29,y+29),(x-36,y+36)],
                                           [(x+29,y+29),(x+36,y+36)])):
                objects.append(path(f"lamp.{signal.lower()}.{row_index}.{ray}", points, [pose(0, 0, 0), pose(1, 0, 0)],
                    signal=signal, row_index=row_index, active_only=True, stroke_width=3, layer=4))
    return Storyboard.model_validate({**board.model_dump(), "objects": objects})


def complement_circuit(motion, narration, concept_ids, objective_ids):
    """Expand a complemented gate into its verified base gate and inverter."""
    from .cinematic import (CameraPose, Storyboard, gate_outline, path, pose, track, txt)
    base = "or" if motion.gate == "nor" else "and"
    objects = []

    def appear(x, y, start=0, end=.1):
        return ([pose(0, x, y), pose(1, x, y)] if not start else
                [pose(0, x, y, opacity=0), pose(start, x, y, opacity=0),
                 pose(end, x, y), pose(1, x, y)])

    def bit(name, signal, x, y):
        objects.append(track(name, "circle", appear(x, y), radius=26, signal=signal,
                             fill="#142e37", stroke="#58e2c3", layer=4))
        objects.append(track(name+".value", "text", appear(x, y), signal=signal, value_text=True,
                             font_size=25, stroke="#edf4ff", layer=6))
        objects.append(txt(name+".label", signal, appear(x, y-40), font_size=20,
                           stroke="#c7bbff", layer=6))

    def gate(name, kind, signal, x, start, end):
        objects.append(path(name, gate_outline(kind), appear(x, 230, start, end), closed=True,
                             fill="#202c48", stroke="#a99aff", signal=signal, layer=3))
        objects.append(txt(name+".label", kind.upper(), appear(x, 230, start, end),
                           font_size=23, stroke="#edf4ff", layer=6))
        if kind == "not":
            objects.append(track(name+".bubble", "circle", appear(x+101, 230, start, end),
                                 radius=7, signal=signal, fill="#202c48", layer=4))

    def wire(name, points, signal, start, end, stage):
        poses = [pose(0, 0, 0, reveal=0), pose(start, 0, 0, reveal=0),
                 pose(end, 0, 0), pose(1, 0, 0)]
        objects.append(path(name, points, poses, signal=signal, stroke="#58e2c3",
                             layer=1, pulse_stage=stage, pulse_count=3))

    bit("input.a", "A", 90, 155)
    bit("input.b", "B", 90, 305)
    gate("base", base, "term1", 410, .06, .18)
    gate("invert", "not", "Y", 670, .30, .43)
    bit("output", "Y", 875, 230)
    wire("wire.a", [(116,155),(210,155),(210,195),(326,195)], "A", .18, .27, 0)
    wire("wire.b", [(116,305),(210,305),(210,265),(326,265)], "B", .18, .27, 0)
    wire("wire.base", [(505,230),(578,230)], "term1", .43, .55, 1)
    wire("wire.y", [(778,230),(849,230)], "Y", .55, .68, 2)
    objects.append(txt("formula", f"Y = NOT (A {base.upper()} B)", appear(480, 410, .68, .80),
                       font_size=34, stroke="#c7bbff", layer=6))
    return Storyboard(motion=motion, objective="Trace the base operation and inversion",
        relationships=[f"{base.upper()} combines the inputs", "NOT inverts the intermediate result"],
        strategy="construct", continuity="gate.circuit", narration=narration,
        concept_ids=list(concept_ids), objective_ids=list(objective_ids), objects=objects,
        camera=[CameraPose(at=0, x=480, y=240), CameraPose(at=1, x=480, y=240)])


def logic_storyboard(motion, narration, concept_ids, objective_ids, advice=None):
    gate = motion.gate
    if not gate:
        raise ValueError("A verified gate is required")
    if motion.kind == "gate_circuit" and gate in ("nor", "nand"):
        return complement_circuit(motion, narration, concept_ids, objective_ids)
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
