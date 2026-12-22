"""Compile a checked, structured gate lesson from its evidence, in source order.

This is a domain adapter: scene boundaries follow source roles, never a saved
storyboard. Unknown material disables aggregation so the ordinary path retains it.
"""
from dataclasses import dataclass
import re

from .director import MotionPlan
from .gate_lesson import (expected_rows, explicit_relation, gate_expression_lines, presentation,
                          relation_rule, role_for, spoken_expression, teaching_body)


@dataclass
class GateTeachingScene:
    starts: list[int]
    kind: str
    script: str
    order: list[int]

    def motion(self, gate):
        return MotionPlan(kind=self.kind, title=gate.upper() + " gate", gate=gate,
                          rows=[list(r) for r in expected_rows(gate)], order=self.order)


def gate_teaching_plan(blocks, lesson):
    if not lesson:
        return None
    groups = []
    gate = lesson.gate
    for block in blocks:
        if block.start == lesson.metadata_start:
            continue  # validated checklist is planning metadata
        if block.kind == "code":
            return None
        _, spoken, spec = presentation(block, lesson)
        description = lesson.objectives.get(block.start)
        role = role_for(description) if description else None
        order = []
        if block.kind == "heading" and re.search(rf"(?i)\b{gate}\s+gate\b", block.text):
            kind, script = "gate_rule", ""  # title is represented by the gate heading
        elif role == "definition" or relation_rule(block.text, gate) or explicit_relation(block.text, gate):
            kind = "gate_rule"
            script = teaching_body(block.text)
            script = re.sub(r"(?i)\b(high|low)\s*\(([01])\)", lambda m: m[1].lower() + ", or " +
                            ("one" if m[2] == "1" else "zero"), script)
        elif role == "expression" and gate_expression_lines(block.text):
            kind = "gate_circuit"
            lines = gate_expression_lines(block.text)
            script = teaching_body(block.text)
            for line in lines:
                script = script.replace(line, spoken_expression(line, gate))
            if gate in ("xor", "xnor"):
                branch = ("not A with B, and A with not B" if gate == "xor" else
                          "not A with not B, and A with B")
                script += (" Follow the two AND branches: " + branch +
                           ". The final OR combines their results.")
        elif role == "table" and spec and spec.get("gate") == gate:
            kind, script = "gate_table", spoken
        elif spec and spec.get("mode") in ("row", "sequence"):
            kind, script = "gate_step", spoken
            order = [spec["row"]] if spec["mode"] == "row" else spec["order"]
        elif role == "application" and spec and spec.get("mode") == "compare":
            kind, script = "gate_compare", spoken
        else:
            return None
        if groups and groups[-1].kind == kind:
            group = groups[-1]
            group.starts.append(block.start)
            group.script = " ".join(s for s in (group.script, script) if s)
            group.order.extend(order)
        else:
            groups.append(GateTeachingScene([block.start], kind, script, order))
    if (not groups or any(not g.script or len(g.script) > 600 for g in groups)
            or len(groups) > 16 or any(len(g.order) > 4 for g in groups)):
        return None
    return groups


def circuit_objects(gate):
    """Draw a checked two-branch circuit with one identity per input.

    Coordinates are on the existing 960 by 480 teaching canvas. Connections
    terminate at the corresponding gate ports; crossings have no junction dot.
    """
    from .cinematic import gate_outline, path, pose, track, txt
    if gate not in ("xor", "xnor"):
        raise ValueError("A verified exclusive gate is required")
    objects = []

    def appear(x, y, start, end, scale=1):
        if start == 0:
            return [pose(0, x, y, scale=scale), pose(1, x, y, scale=scale)]
        return [pose(0, x, y, scale=scale, opacity=0), pose(start, x, y, scale=scale, opacity=0),
                pose(end, x, y, scale=scale), pose(1, x, y, scale=scale)]

    def wire(name, points, signal, start, end, stage):
        poses = [pose(0, 0, 0, reveal=0), pose(start, 0, 0, reveal=0),
                 pose(end, 0, 0), pose(1, 0, 0)]
        objects.append(path("cwire." + name, points, poses, signal=signal, stroke="#58e2c3",
                            layer=1, pulse_stage=stage, pulse_count=4))

    def bit(name, signal, x, y, start=0, end=.1):
        ps = appear(x, y, start, end)
        objects.append(track("cbit." + name, "circle", ps, radius=23, signal=signal,
                             fill="#142e37", stroke="#58e2c3", layer=4))
        objects.append(track("cbit." + name + ".value", "text", ps, signal=signal, value_text=True,
                             font_size=25, stroke="#edf4ff", layer=6))
        objects.append(txt("cbit." + name + ".label", signal,
            [p.model_copy(update={"y": p.y-36}) for p in ps], font_size=20, stroke="#c7bbff", layer=6))

    def shape(name, kind, signal, x, y, start, end):
        ps = appear(x, y, start, end, .48)
        objects.append(path("cgate." + name, gate_outline(kind), ps, closed=True,
                            fill="#202c48", stroke="#a99aff", signal=signal, layer=3))
        objects.append(txt("cgate." + name + ".name", kind.upper(), appear(x, y, start, end),
                           font_size=19, stroke="#edf4ff", layer=6))
        if kind == "not":
            objects.append(track("cgate." + name + ".bubble", "circle", appear(x+47, y, start, end),
                                 radius=6, signal=signal, fill="#202c48", layer=4))

    bit("a", "A", 65, 130)
    bit("b", "B", 65, 340)
    shape("na", "not", "notA", 245, 90, .08, .18)
    shape("nb", "not", "notB", 245, 380, .08, .18)
    shape("first", "and", "term1", 485, 155, .25, .35)
    shape("second", "and", "term2", 485, 305, .25, .35)
    shape("join", "or", "Y", 710, 230, .46, .56)
    bit("y", "Y", 885, 230, .55, .65)
    wire("a.inv", [(88,130),(155,130),(155,90),(203,90)], "A", .16,.23,0)
    wire("b.inv", [(88,340),(155,340),(155,380),(203,380)], "B", .16,.23,0)
    wire("na.first", [(299,90),(390,90),(390,135),(443,135)], "notA", .34,.43,1)
    wire("a.second", [(88,130),(170,130),(170,252),(400,252),(400,285),(443,285)],
         "A", .22,.34,0)
    if gate == "xor":
        wire("b.first", [(88,340),(120,340),(120,215),(415,215),(415,175),(443,175)],
             "B", .22,.34,0)
        wire("nb.second", [(299,380),(390,380),(390,325),(443,325)], "notB", .34,.43,1)
        formula = "Y = A′B + AB′"
    else:
        wire("nb.first", [(299,380),(350,380),(350,175),(443,175)], "notB", .34,.43,1)
        wire("b.second", [(88,340),(120,340),(120,270),(415,270),(415,325),(443,325)],
             "B", .22,.34,0)
        formula = "Y = A′B′ + AB"
    wire("first.join", [(531,155),(605,155),(605,212),(682,212)], "term1", .44,.54,2)
    wire("second.join", [(531,305),(625,305),(625,248),(682,248)], "term2", .44,.54,2)
    wire("join.y", [(756,230),(862,230)], "Y", .56,.65,3)
    objects.append(txt("cformula", formula, appear(480, 430, .70, .82), font_size=38,
                       stroke="#c7bbff", layer=6))
    return objects


def teaching_storyboard(scene, gate, concept_ids, objective_ids):
    from .cinematic import storyboard
    from .logic_scene import logic_storyboard
    motion = scene.motion(gate)
    if scene.kind == "gate_circuit" and gate not in ("xor", "xnor"):
        return logic_storyboard(motion, scene.script, concept_ids, objective_ids)
    board = storyboard(motion, narration=scene.script, concept_ids=concept_ids, objective_ids=objective_ids)
    return polish_gate_board(board)


def polish_gate_board(board):
    from .cinematic import gate_story
    motion = board.motion
    gate = motion.gate
    if motion.kind == "gate_circuit" and gate in ("xor", "xnor"):
        return board.model_copy(update={"objects": circuit_objects(gate)})
    if motion.kind == "gate_rule":
        # Keep the gate visible while its input relationship changes.
        intro = gate_story(motion.model_copy(update={"kind": "gate_intro"}))
        caption = [o for o in gate_story(motion).objects if o.id == "rule.caption"]
        return board.model_copy(update={"objects": [o for o in intro.objects if o.id != "intro.caption"] + caption})
    return board
