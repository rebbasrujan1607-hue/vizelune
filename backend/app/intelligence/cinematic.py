"""Declarative, source-bound cinematography. No generated code is executed."""
import math
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model
from .director import MotionPlan

Point = tuple[float, float]
Signal = Literal["A", "B", "Y", "notA", "notB", "term1", "term2"]
Color = str


class Pose(Model):
    at: float = Field(ge=0, le=1)
    x: float = Field(ge=-1500, le=2000)
    y: float = Field(ge=-1000, le=1500)
    scale: float = Field(default=1, ge=.05, le=4)
    opacity: float = Field(default=1, ge=0, le=1)
    reveal: float = Field(default=1, ge=0, le=1)
    morph: float = Field(default=0, ge=0, le=1)
    travel: float = Field(default=0, ge=0, le=1)
    rotation: float = Field(default=0, ge=-360, le=360)
    stretch_x: float = Field(default=1, ge=.05, le=4)
    stretch_y: float = Field(default=1, ge=.05, le=4)
    tint: float = Field(default=0, ge=0, le=1)
    anchor: str | None = Field(default=None, max_length=60)


class ObjectTrack(Model):
    id: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,63}$")
    shape: Literal["path", "circle", "text"]
    points: list[Point] = Field(default_factory=list, max_length=200)
    target: list[Point] = Field(default_factory=list, max_length=200)
    travel_path: list[Point] = Field(default_factory=list, max_length=100)
    text: str = Field(default="", max_length=80)
    state_labels: list[str] = Field(default_factory=list, max_length=4)
    signal: Signal | None = None
    value_text: bool = False
    radius: float = Field(default=0, ge=0, le=120)
    font_size: float = Field(default=24, ge=10, le=80)
    stroke_width: float = Field(default=3, ge=0, le=16)
    stroke: str = Field(default="#a99aff", pattern=r"^#[0-9a-fA-F]{6}$")
    fill: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    alternate_stroke: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    alternate_fill: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    closed: bool = False
    layer: int = Field(default=0, ge=0, le=9)
    row_index: int | None = Field(default=None, ge=0, le=3)
    active_only: bool = False
    glow: bool = False
    pulse_stage: int | None = Field(default=None, ge=0, le=17)
    pulse_count: int | None = Field(default=None, ge=1, le=18)
    poses: list[Pose] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def valid_track(self):
        if self.active_only and self.row_index is None:
            raise ValueError("Active-only tracks need a row index")
        if (self.pulse_stage is None) != (self.pulse_count is None) or (
            self.pulse_stage is not None and self.pulse_stage >= self.pulse_count
        ):
            raise ValueError("Invalid signal propagation stage")
        if any(a.at >= b.at for a, b in zip(self.poses, self.poses[1:])):
            raise ValueError("Object keyframes must be strictly ordered")
        if self.shape == "path" and (len(self.points) < 2 or (self.target and len(self.target) != len(self.points))):
            raise ValueError("Path transformations require matching point counts")
        if self.shape == "circle" and not self.radius:
            raise ValueError("Circle needs a radius")
        if self.travel_path and len(self.travel_path) < 2:
            raise ValueError("Travel requires at least two points")
        if self.value_text and not self.signal:
            raise ValueError("Dynamic text needs a verified signal")
        if self.state_labels and (self.shape != "text" or any(len(s) > 80 for s in self.state_labels)):
            raise ValueError("Invalid state labels")
        if any(not math.isfinite(n) or abs(n) > 2000
               for p in [*self.points, *self.target, *self.travel_path] for n in p):
            raise ValueError("Invalid path coordinates")
        return self


class CameraPose(Model):
    at: float = Field(ge=0, le=1)
    x: float = Field(ge=0, le=960)
    y: float = Field(ge=0, le=540)
    zoom: float = Field(default=1, ge=.75, le=1.35)


class Anchor(Model):
    at: float = Field(gt=0, lt=1)
    phrase: str = Field(min_length=3, max_length=60)


class StateCue(Model):
    phrase: str = Field(min_length=8, max_length=50)
    row: int = Field(ge=0, le=3)


class UniversalEvidence(Model):
    version: Literal["1.0.0"] = "1.0.0"
    source_text: str = Field(max_length=1200)
    relations: list[tuple[str, int, int]] = Field(max_length=8)
    unrepresented: list[tuple[int, int]] = Field(max_length=20)
    unrepresented_count: int = Field(default=0, ge=0)
    object_ids: list[str] = Field(max_length=60)
    scope: Literal["source_asserted_conceptual"] = "source_asserted_conceptual"
    planner: Literal["deterministic", "local_or_authorized_model"] = "deterministic"


class ConnectionBinding(Model):
    """Resolve a connector against the current geometry of two visual tracks."""
    track_id: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,63}$")
    source_id: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,63}$")
    target_id: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,63}$")
    directed: bool = False


class CreativeAdvice(Model):
    """Optional semantic advice cannot change source, states or executable code."""
    strategy: Literal["trace", "compare", "construct"]
    focus: Literal["signals", "relationships", "formula"]
    composition: Literal["balanced", "focal", "spatial"] = "balanced"
    choreography: Literal["steady", "progressive", "pulse"] = "steady"
    narration_style: Literal["direct", "causal", "question"] = "direct"
    rationale: str = Field(min_length=1, max_length=240)


class Storyboard(Model):
    version: Literal["1.0.0"] = "1.0.0"
    motion: MotionPlan
    objective: str = Field(min_length=1, max_length=120)
    relationships: list[str] = Field(min_length=1, max_length=8)
    strategy: Literal["trace", "compare", "construct"]
    focus: Literal["signals", "relationships", "formula"] = "signals"
    continuity: str = Field(pattern=r"^[a-z][a-z0-9_.]{0,63}$")
    narration: str = Field(default="", max_length=600)
    concept_ids: list[str] = Field(default_factory=list, max_length=100)
    objective_ids: list[str] = Field(default_factory=list, max_length=100)
    anchors: list[Anchor] = Field(default_factory=list, max_length=8)
    state_cues: list[StateCue] = Field(default_factory=list, max_length=4)
    transition: Literal["cut", "fade"] = "cut"
    backend: Literal["vector", "manim"] = "vector"
    objects: list[ObjectTrack] = Field(min_length=1, max_length=100)
    camera: list[CameraPose] = Field(min_length=1, max_length=12)
    universal_evidence: UniversalEvidence | None = None
    connections: list[ConnectionBinding] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def valid_storyboard(self):
        if len({o.id for o in self.objects}) != len(self.objects):
            raise ValueError("Persistent object identifiers must be unique")
        tracks = {o.id: o for o in self.objects}
        wires = {c.track_id for c in self.connections}
        if len(wires) != len(self.connections):
            raise ValueError("Duplicate connection binding")
        for c in self.connections:
            if (len({c.track_id, c.source_id, c.target_id}) != 3
                    or any(k not in tracks for k in (c.track_id, c.source_id, c.target_id))
                    or c.source_id in wires or c.target_id in wires
                    or tracks[c.track_id].shape != "path"
                    or any(tracks[k].shape != "circle" and
                           not (tracks[k].shape == "path" and tracks[k].closed)
                           for k in (c.source_id, c.target_id))):
                raise ValueError("Invalid connection endpoints")
        if any(a.at >= b.at for a, b in zip(self.camera, self.camera[1:])):
            raise ValueError("Camera keyframes must be strictly ordered")
        if any(a.at >= b.at for a,b in zip(self.anchors,self.anchors[1:])) or any(
                a.phrase.casefold() not in self.narration.casefold() for a in self.anchors):
            raise ValueError("Visual anchors must follow the narration")
        if self.state_cues:
            positions = [self.narration.find(c.phrase) for c in self.state_cues]
            if (not self.motion.gate or any(p < 0 for p in positions)
                    or any(a >= b for a,b in zip(positions,positions[1:]))
                    or any(self.narration.count(c.phrase) != 1 for c in self.state_cues)
                    or [c.row for c in self.state_cues] != self.motion.order):
                raise ValueError("State cues must follow the verified narration and rows")
        if not self.motion.gate and any(o.signal for o in self.objects):
            raise ValueError("Signal bindings require a verified gate")
        if any(o.state_labels and (not self.motion.gate or len(o.state_labels) != len(self.motion.rows))
               for o in self.objects):
            raise ValueError("State labels must cover the verified gate rows")
        if any((o.signal == "term2" and self.motion.gate not in ("xor", "xnor")) or
               (o.signal == "term1" and self.motion.gate not in ("xor", "xnor", "nor", "nand"))
               for o in self.objects):
            raise ValueError("This gate has no verified sum of products")
        return self


def blend(a, b, t):
    t = max(0, min(1, t))
    t = t*t*t*(t*(t*6-15)+10)  # zero velocity and acceleration at joins
    return a+(b-a)*t


def interpolate(keys, at, fields):
    if at <= keys[0].at:
        return {f: getattr(keys[0], f) for f in fields}
    for a, b in zip(keys, keys[1:]):
        if at <= b.at:
            t = (at-a.at)/(b.at-a.at)
            return {f: blend(getattr(a, f), getattr(b, f), t) for f in fields}
    return {f: getattr(keys[-1], f) for f in fields}


def gate_outline(gate="or", samples=24):
    """Equal point counts permit an OR outline to morph into the circuit output."""
    def bez(a, b, c, d):
        return [tuple((1-t)**3*a[j]+3*(1-t)**2*t*b[j]+3*(1-t)*t*t*c[j]+t**3*d[j]
                      for j in (0, 1)) for t in (i/samples for i in range(samples))]
    if gate in ("and", "nand"):
        return (bez((-88,-72), (-30,-72), (0,-72), (10,-72))
                + bez((10,-72), (123,-72), (123,72), (10,72))
                + bez((10,72), (-30,72), (-60,72), (-88,72))
                + bez((-88,72), (-88,25), (-88,-25), (-88,-72)))
    if gate == "not":
        return (bez((-88,-72), (-25,-48), (30,-20), (95,0))
                + bez((95,0), (30,20), (-25,48), (-88,72))
                + bez((-88,72), (-88,25), (-88,-25), (-88,-72)))
    return (bez((-88,-72), (5,-86), (62,-45), (95,0))
            + bez((95,0), (62,45), (5,86), (-88,72))
            + bez((-88,72), (-49,25), (-49,-25), (-88,-72)))


def pose(at, x, y, **kw):
    return Pose(at=at, x=x, y=y, **kw)


def track(id, shape, poses, **kw):
    return ObjectTrack(id=id, shape=shape, poses=poses, **kw)


def path(id, points, poses, **kw):
    return track(id, "path", poses, points=points, **kw)


def txt(id, text, poses, **kw):
    return track(id, "text", poses, text=text, **kw)


def gate_story(motion, advice=None):
    """Plan from conceptual relationships; shared IDs carry the gate across shots."""
    gate, kind = motion.gate, motion.kind
    expanded = kind == "gate_circuit" and gate in ("xor", "xnor")
    table, compare = kind == "gate_table", kind == "gate_compare"
    hold_end = .90 if expanded else .82
    strategy = "construct" if expanded or table else "compare" if compare or kind == "gate_rule" else "trace"
    if advice and advice.strategy == strategy and (advice.focus != "formula" or expanded):
        focus = advice.focus
    else:
        focus = "formula" if expanded else "relationships" if table or compare or kind == "gate_rule" else "signals"
    compact = lambda x, y, **kw: [pose(0, x, y, **kw), pose(1, x, y, **kw)]
    circle = lambda id, signal, poses: track(id, "circle", poses, radius=28, signal=signal,
                                              stroke="#58e2c3", fill="#142e37", layer=4)
    text_value = lambda id, signal, poses: track(id, "text", poses, signal=signal, value_text=True,
                                                 font_size=27, stroke="#eaf3ff", layer=6)
    # A and B move, rather than being replaced by a different scene.
    targets = [(140, 163), (140, 307), (480, 235), (820, 235)]
    if table:
        targets = [(610, 165), (610, 305), (746, 235), (875, 235)]
    if expanded:
        targets = [(88, 120), (88, 192), (700, 235), (875, 235)]
    objs = []
    unary = gate == "not"
    for i, (name, signal) in enumerate((("a", "A"), ("b", "B"))):
        if unary and i == 1:
            continue
        origin = (140, 235) if unary else ((140, 163) if i == 0 else (140, 307))
        dest = targets[i]
        ps = ([pose(0, *origin), pose(.32, *dest), pose(hold_end, *dest), pose(1, *origin)]
              if expanded or table else compact(*origin))
        objs.append(circle("signal."+name, signal, ps))
        objs.append(text_value("value."+name, signal, ps))
        label_ps = [p.model_copy(update={"y": p.y-42}) for p in ps]
        if expanded:
            label_ps = [pose(0,140,origin[1]-42),pose(.32,35,dest[1]),
                        pose(hold_end,35,dest[1]),pose(1,140,origin[1]-42)]
        objs.append(txt("label."+name, name.upper(), label_ps, font_size=19, stroke="#a99aff", layer=6))
    core_start = (480, 235)
    core_end = targets[2]
    core_ps = ([pose(0, *core_start), pose(.32, *core_end, scale=.63 if expanded else .64),
                pose(hold_end, *core_end, scale=.63 if expanded else .64), pose(1, *core_start)]
               if expanded or table else compact(*core_start))
    outline = gate_outline("or" if expanded else gate)
    objs.append(path("logic.core", outline, core_ps, closed=True, fill="#202c48", stroke="#a99aff", layer=3))
    if gate in ("xor", "xnor"):
        arc = [(-100 + 40*math.sin(math.pi*i/24), -72+144*i/24) for i in range(25)]
        arc_ps = [p.model_copy(update={"opacity": 0 if expanded and .32 <= p.at <= hold_end else 1}) for p in core_ps]
        objs.append(path("logic.exclusive", arc, arc_ps, stroke="#a99aff", layer=3))
    if gate in ("nand", "nor", "not", "xnor"):
        bubble_ps = [p.model_copy(update={"x": p.x+99*p.scale, "opacity": (
            0 if expanded and .32 <= p.at <= hold_end else 1)}) for p in core_ps]
        objs.append(track("logic.bubble", "circle", bubble_ps, radius=8,
                          stroke="#a99aff", fill="#202c48", layer=4))
    name_ps = [p.model_copy(update={"opacity": 0 if expanded and .32 <= p.at <= hold_end else 1}) for p in core_ps]
    objs.append(txt("logic.name", gate.upper(), name_ps, font_size=31, stroke="#edf4ff", layer=5))
    out_ps = ([pose(0, 820, 235), pose(.32, *targets[3]), pose(hold_end, *targets[3]), pose(1, 820, 235)]
              if expanded or table else compact(820, 235))
    objs.extend([circle("signal.y", "Y", out_ps), text_value("value.y", "Y", out_ps),
                 txt("label.y", "Y", [p.model_copy(update={"y": p.y-42}) for p in out_ps],
                     font_size=19, stroke="#a99aff", layer=6)])
    # Wires morph between matched endpoints, and are hidden while the circuit is open.
    for i, name in enumerate(("a", "b")):
        if unary and i == 1:
            continue
        dy = 0 if unary else (-37 if i == 0 else 37)
        start = [(0,0), (1,0)]
        # Wires use their own local coordinates; endpoint motion is encoded as a morph.
        x0, y0 = (140, 235) if unary else (140, 163 if i == 0 else 307)
        x1, y1 = targets[i] if expanded or table else (x0, y0)
        inlet = 392 if gate in ("and","nand","not") else 414
        base = [(x0+28, y0), (300, y0), (inlet, 235+dy)]
        scale = .63 if expanded else .64
        target = ([(x1+28, y1), (x1+42, y1), (core_end[0]-65*scale,235+dy*scale)]
                  if expanded or table else base)
        ps = ([pose(0, 0, 0), pose(.32, 0, 0, morph=1, opacity=0 if expanded else 1),
               pose(hold_end, 0, 0, morph=1, opacity=0 if expanded else 1), pose(1, 0, 0)]
              if expanded or table else [pose(0,0,0)])
        objs.append(path("wire."+name, base, ps, target=target, signal=name.upper(),
                         stroke="#58e2c3", layer=1))
    out_base = [(570,235), (690,235), (792,235)]
    out_target = [(760,235), (810,235), (847,235)] if expanded else (
        [(807,235), (825,235), (847,235)] if table else out_base)
    wire_ps = ([pose(0,0,0), pose(.32,0,0,morph=1), pose(hold_end,0,0,morph=1), pose(1,0,0)]
               if expanded or table else [pose(0,0,0)])
    objs.append(path("wire.y", out_base, wire_ps, target=out_target, signal="Y", stroke="#58e2c3", layer=1))
    if expanded:
        objs.extend(circuit_tracks(gate))
        objs.append(txt("logic.or.name", "OR", [pose(0,480,235,opacity=0),pose(.12,480,235,opacity=0),
            pose(.32,700,235,scale=.63),pose(.90,700,235,scale=.63),
            pose(.98,700,235,scale=.63,opacity=0),
            pose(1,480,235,opacity=0)],
            font_size=31,stroke="#edf4ff",layer=5))
    if table:
        objs.extend(table_tracks(motion))
    if compare:
        objs = [o for o in objs if o.id not in ("label.a","label.b")]
        objs.extend([txt("compare.expected", "Expected · A", compact(140, 115), font_size=20, stroke="#aabbd0"),
                     txt("compare.observed", "Observed · B", compact(140, 355), font_size=20, stroke="#aabbd0"),
                     txt("compare.rule", "Mismatch flag" if gate == "xor" else "Match flag",
                         compact(820, 305), font_size=21, stroke="#aabbd0")])
    if kind in ("gate_rule", "gate_step", "gate_compare"):
        rows = motion.rows
        if gate in ("xor", "xnor") and kind != "gate_step":
            labels = [f"{a} {'=' if a == b else '≠'} {b}  →  Y = {y}" for a,b,y in rows]
        elif unary:
            labels = [f"NOT {a}  =  {y}" for a,y in rows]
        else:
            operator = {"and":"AND","or":"OR","nand":"NAND","nor":"NOR",
                        "xor":"XOR","xnor":"XNOR"}[gate]
            labels = [f"{a} {operator} {b}  =  {y}" for a,b,y in rows]
        # The explanatory equation and the circuit use the same verified row.
        ps = ([pose(0,480,385,opacity=0),pose(.25,480,385,opacity=0),
               pose(.52,480,385),pose(.88,480,385),pose(1,480,385,opacity=0)]
              if kind == "gate_step" else compact(480,385))
        objs.append(track("rule.caption","text",ps,state_labels=labels,font_size=32,
                          stroke="#c7bbff",layer=6))
    if kind == "gate_intro":
        objs.append(txt("intro.caption","One input · one output" if unary else "Two inputs · one output",
                         compact(480,385),font_size=24,stroke="#aabbd0"))
    if kind == "gate_rule" and gate in ("xor", "xnor"):
        objs = comparison_focus(objs, motion)
    if focus == "signals":
        objs = [o.model_copy(update={"stroke_width": min(16, o.stroke_width*1.4)})
                if o.signal and o.shape == "path" and not o.closed else o for o in objs]
    elif focus == "formula":
        objs = [o.model_copy(update={"font_size": min(80, o.font_size*1.12)})
                if o.id.startswith("formula.") else o for o in objs]
    cy = 252 if focus == "formula" else 240
    camera = [CameraPose(at=0,x=480,y=240), CameraPose(at=.36,x=480,y=cy,zoom=1.02),
              CameraPose(at=.72,x=480,y=cy,zoom=1.02), CameraPose(at=1,x=480,y=240)]
    goals = {
        "gate_intro": "Identify the input signals and the gate output",
        "gate_rule": "Explain how the input rule determines the output",
        "gate_circuit": "Connect the internal operations to the Boolean expression" if expanded else
                        "Trace the inputs through the gate to its output",
        "gate_table": "Construct the truth table from verified input combinations",
        "gate_step": "Trace one input combination through to its output",
        "gate_compare": "Use the gate to compare two binary values",
    }
    relations = (["The two product terms feed the final OR operation",
                  "Each complemented input is inverted before its AND operation",
                  "The product terms become the two terms of the expression"] if expanded else
                 ["Each truth table row pairs its inputs with the verified gate output",
                  "The highlighted row and visible signals share one logical state"] if table else
                 ["The comparison output follows the verified gate rule",
                  "Expected and observed values feed the same comparison"] if compare else
                 ["Inputs determine the output through the verified Boolean rule",
                  "Persistent signals retain their identities across the teaching sequence"])
    return Storyboard(motion=motion, objective=f"{gate.upper()}: {goals[kind]}",
        relationships=relations,
        strategy=strategy, focus=focus, continuity="gate."+gate, objects=objs, camera=camera)


def comparison_focus(objects, motion):
    """Move the persistent gate into a focused equality comparison and back."""
    destinations = {"a":(280,170,1.5),"b":(680,170,1.5),"y":(480,325,1.35)}
    wires = {"a":[(322,170),(365,170),(447,170)],
             "b":[(638,170),(595,170),(513,170)],
             "y":[(480,205),(480,245),(480,287)]}
    for obj in objects:
        prefix, _, suffix = obj.id.partition(".")
        if prefix in ("signal","value","label") and suffix in destinations:
            x,y,scale = destinations[suffix]
            if prefix == "label":
                y -= 42*scale
            first = obj.poses[0]
            obj.poses = [first,pose(.32,x,y,scale=scale),pose(.82,x,y,scale=scale),
                         pose(1,first.x,first.y,scale=first.scale)]
        elif prefix == "wire" and suffix in wires:
            obj.target = wires[suffix]
            obj.poses = [pose(0,0,0),pose(.32,0,0,morph=1),pose(.82,0,0,morph=1),pose(1,0,0)]
        elif prefix == "logic":
            first = obj.poses[0]
            obj.poses = [first,pose(.06,first.x,first.y,opacity=0),
                         pose(.94,first.x,first.y,opacity=0),pose(1,first.x,first.y)]
    labels = ["=" if a == b else "≠" for a,b,_ in motion.rows]
    symbol = [pose(0,480,170,opacity=0),pose(.15,480,170,opacity=0),pose(.32,480,170),
              pose(.78,480,170),pose(.93,480,170,opacity=0),pose(1,480,170,opacity=0)]
    objects.append(track("compare.symbol","text",symbol,state_labels=labels,
                         font_size=42,stroke="#c7bbff",layer=6))
    return objects


def appearing(x=0, y=0, **kw):
    return [pose(0, x, y, opacity=0, **kw), pose(.12, x, y, opacity=0, **kw),
            pose(.32, x, y, **kw), pose(.82, x, y, **kw), pose(1, x, y, opacity=0, **kw)]


def circuit_tracks(gate):
    """Expand the gate into two product terms and a final OR."""
    objs = []
    def visible(x=0, y=0):
        return [pose(0,x,y,opacity=0),pose(.30,x,y,opacity=0),pose(.44,x,y),
                pose(.90,x,y),pose(.98,x,y,opacity=0),pose(1,x,y,opacity=0)]
    def line(id, points, signal):
        objs.append(path(id, points, visible(), signal=signal, stroke="#58e2c3", layer=1))
    def shape(id, points, x, y, signal, name):
        objs.append(path(id, points, visible(x,y), closed=True, fill="#202c48",
                         stroke="#a99aff", signal=signal, layer=3))
        objs.append(txt(id+".name", name, visible(x,y+6), font_size=17, stroke="#edf4ff", layer=6))
    def source(id, signal, y):
        ps = [pose(0, 140, 163 if signal == "A" else 307, opacity=0),
              pose(.30, 88, y, opacity=0), pose(.44, 88, y), pose(.90, 88, y),
              pose(.98, 88, y, opacity=0), pose(1, 140, 163 if signal == "A" else 307, opacity=0)]
        objs.append(track(id, "circle", ps, radius=28, signal=signal, fill="#142e37",
                          stroke="#58e2c3", layer=4))
        objs.append(track(id+".value", "text", ps, signal=signal, value_text=True,
                          font_size=27, stroke="#edf4ff", layer=6))
        objs.append(txt(id+".label", signal, [p.model_copy(update={"y":p.y-42}) for p in ps],
                        font_size=19, stroke="#a99aff", layer=6))
        origin_y = 121 if signal == "A" else 265
        objs[-1].poses = [pose(0,140,origin_y,opacity=0),pose(.32,88,y-42,opacity=0),
                          pose(.45,88,y-42),pose(.90,88,y-42),pose(.98,88,y-42,opacity=0),
                          pose(1,140,origin_y,opacity=0)]
    source("branch.a", "A", 288)
    source("branch.b", "B", 360)
    inv = [("one.a", 120, "notA"), ("two.b", 360, "notB")]
    if gate == "xnor":
        inv = [("one.a", 120, "notA"), ("one.b", 192, "notB")]
    triangle = [(-26,-24), (30,0), (-26,24)]
    for name, y, signal in inv:
        shape("invert."+name, triangle, 240, y, signal, "NOT")
        objs.append(track("invert."+name+".bubble","circle",visible(275,y),radius=6,
                          signal=signal,stroke="#a99aff",fill="#202c48",layer=4))
    and_shape = gate_outline("and", 10)
    and_shape = [(x*.43,y*.43) for x,y in and_shape]
    for i, y in enumerate((156,324)):
        shape("product."+str(i+1), and_shape, 465, y, "term"+str(i+1), "AND")
    # Paths start/end at the same coordinates as their bound objects.
    line("net.one.a", [(116,120),(214,120)], "A")
    line("net.one.a.out", [(270,120),(409,120),(427,143)], "notA")
    if gate == "xor":
        line("net.one.b", [(116,192),(409,192),(427,169)], "B")
        line("net.two.a", [(116,288),(409,288),(427,311)], "A")
        line("net.two.b", [(116,360),(214,360)], "B")
        line("net.two.b.out", [(270,360),(409,360),(427,337)], "notB")
    else:
        line("net.one.b", [(116,192),(214,192)], "B")
        line("net.one.b.out", [(270,192),(409,192),(427,169)], "notB")
        line("net.two.a", [(116,288),(409,288),(427,311)], "A")
        line("net.two.b", [(116,360),(409,360),(427,337)], "B")
    line("net.term.one", [(506,156),(585,156),(659,211)], "term1")
    line("net.term.two", [(506,324),(585,324),(659,259)], "term2")
    # Product labels become the formula tokens.
    for i, (label, y, dest) in enumerate(zip(("A′B", "AB′") if gate == "xor" else ("A′B′", "AB"),
                                              (156,324), (405,555))):
        ps = [pose(0,535,y-54,opacity=0), pose(.30,535,y-54,opacity=0),
              pose(.46,535,y-54), pose(.62,550+i*90,395), pose(.76,dest,426),
              pose(.80,dest,426), pose(.96,dest,426), pose(1,dest,426,opacity=0)]
        objs.append(txt("formula.term"+str(i+1), label, ps, font_size=26, stroke="#c7bbff", layer=6))
    for id, text, x in (("equals","Y =",315),("plus","+",480)):
        ps = [pose(0,x,426,opacity=0),pose(.76,x,426,opacity=0),pose(.80,x,426),
              pose(.96,x,426),pose(1,x,426,opacity=0)]
        objs.append(txt("formula."+id, text, ps, font_size=27, stroke="#edf4ff", layer=6))
    return objs


def table_tracks(motion):
    objs = []
    headers = ("A", "Y") if motion.gate == "not" else ("A", "B", "Y")
    xs = (145,350) if len(headers) == 2 else (115,255,395)
    for x, header in zip(xs, headers):
        objs.append(txt("table.head."+header.lower(), header, appearing(x,105),
                        font_size=25, stroke="#a99aff", layer=6))
    for i, row in enumerate(motion.rows):
        y = 165+i*72
        for j, val in enumerate(row):
            objs.append(txt(f"table.r{i}.c{j}", str(val), appearing(xs[j],y),
                            font_size=30, stroke="#edf4ff", layer=6, row_index=i))
        objs.append(path(f"table.rule{i}", [(-165,0),(165,0)], appearing(255,y+27),
                         stroke="#405673", stroke_width=1, layer=1, row_index=i))
    return objs


def linear_story(motion):
    m, b = motion.slope, motion.intercept
    lo, hi = min(-2*m+b, 2*m+b, 0)-1, max(-2*m+b, 2*m+b, 0)+1
    px = lambda x: 180+(x+2)*145
    py = lambda y: 395-(y-lo)*280/(hi-lo)
    objs = []
    still = lambda x,y: [pose(0,x,y), pose(1,x,y)]
    objs.extend([path("axis.x", [(px(-2),py(0)),(px(2),py(0))], still(0,0), stroke="#607690"),
                 path("axis.y", [(px(0),115),(px(0),405)], still(0,0), stroke="#607690"),
                 txt("axis.x.label","x",still(px(2)+18,py(0)),font_size=20),
                 txt("axis.y.label","y",still(px(0)-18,105),font_size=20)])
    for x in (-2,-1,0,1,2):
        objs.append(txt("tick.x."+str(x+2), str(x), still(px(x),418),font_size=17,stroke="#aabbd0"))
    for i in range(5):
        y = lo+(hi-lo)*i/4
        objs.append(path("grid."+str(i), [(px(-2),py(y)),(px(2),py(y))],still(0,0),
                         stroke="#34445d",stroke_width=1))
        objs.append(txt("tick.y."+str(i),f"{y:g}",still(145,py(y)),font_size=16,stroke="#aabbd0"))
    line = [(px(-2),py(-2*m+b)),(px(2),py(2*m+b))]
    objs.append(path("function.line",line,[pose(0,0,0,reveal=0),pose(.22,0,0,reveal=0),
                      pose(.85,0,0),pose(1,0,0)],stroke="#a99aff",stroke_width=5,layer=2))
    points = [pose(0,px(-2),py(-2*m+b),opacity=0),pose(.22,px(-2),py(-2*m+b)),
              pose(.85,px(2),py(2*m+b),travel=1),pose(1,px(2),py(2*m+b),travel=1)]
    objs.append(track("function.point","circle",points,travel_path=line,radius=7,
                      fill="#58e2c3",stroke="#58e2c3",layer=4))
    objs.append(txt("formula.general","y = mx + b",
        [pose(0,830,185),pose(.25,830,185),pose(.42,830,185,opacity=0),pose(1,830,185,opacity=0)],
        font_size=27,stroke="#a99aff",layer=6))
    objs.append(txt("formula.value",f"y = {m:g}x {'+' if b >= 0 else '−'} {abs(b):g}",
        [pose(0,830,185,opacity=0),pose(.25,830,185,opacity=0),pose(.42,830,185),pose(1,830,185)],
        font_size=27,stroke="#edf4ff",layer=6))
    objs.append(txt("formula.slope",f"Slope  {m:g}",still(830,250),font_size=20,stroke="#58e2c3"))
    objs.append(txt("formula.intercept",f"Intercept  {b:g}",still(830,295),font_size=20,stroke="#aabbd0"))
    return Storyboard(motion=motion,objective="Connect a linear formula to its graph",
        relationships=["Slope controls the change in y as x increases","Intercept is the value at x = 0"],
        strategy="construct",continuity="linear.graph",objects=objs,
        camera=[CameraPose(at=0,x=480,y=240),CameraPose(at=1,x=480,y=240)])


def stack_story(motion):
    objs = []
    still = lambda x,y: [pose(0,x,y),pose(1,x,y)]
    for i, line in enumerate(motion.code_lines):
        objs.append(txt("code.line"+str(i),line,still(240,130+i*45),font_size=22,
                        stroke="#edf4ff",layer=5))
    objs.append(txt("stack.label","Stack · top at the last value",still(680,105),
                    font_size=20,stroke="#a99aff"))
    pushes, active = [], []
    for i, op in enumerate(motion.operations):
        if op.startswith("push "):
            pushes.append((i,op[5:]))
            active.append(i)
        else:
            active.pop()
    count = len(motion.operations)
    for index, value in pushes:
        ps = [pose(0,680,125,opacity=0)]
        active = []
        for step, op in enumerate(motion.operations):
            if op.startswith("push "):
                active.append(step)
            else:
                active.pop()
            at = (step+1)/(count+1)
            if index in active:
                y = 390-active.index(index)*43
                ps.append(pose(at,680,y))
            else:
                ps.append(pose(at,680,125,opacity=0))
        ps.append(pose(1,ps[-1].x,ps[-1].y,opacity=ps[-1].opacity))
        objs.append(txt("stack.value"+str(index),value,ps,font_size=29,stroke="#58e2c3",layer=5))
    return Storyboard(motion=motion,objective="Trace last in, first out operations",
        relationships=["Append adds the top value","Pop removes the most recently appended value"],
        strategy="trace",continuity="stack.trace",objects=objs,
        camera=[CameraPose(at=0,x=480,y=240),CameraPose(at=1,x=480,y=240)])


def storyboard(motion, advice=None, narration="", concept_ids=(), objective_ids=()):
    if motion.kind == "concept":
        raise ValueError("Concept scenes require the source bound direction compiler")
    if motion.kind == "array_trace":
        from .array_scene import array_story
        return array_story(motion, narration, concept_ids, objective_ids)
    if advice is not None:
        advice = CreativeAdvice.model_validate(advice)
    base = (gate_story(motion, advice) if motion.gate else
            linear_story(motion) if motion.kind == "linear" else stack_story(motion))
    if motion.gate and advice and advice.composition == "spatial" and motion.kind == "gate_compare":
        objects = [o for o in base.objects if o.id not in
                   ("compare.expected","compare.observed","compare.rule")]
        objects = comparison_focus(objects,motion)
        def comparison_label(x0,y0,x1):
            return [pose(0,x0,y0),pose(.05,x0,y0),pose(.18,x0,y0,opacity=0),
                    pose(.32,x1,90,opacity=0),pose(.44,x1,90),pose(.70,x1,90),
                    pose(.82,x1,90,opacity=0),pose(.94,x0,y0,opacity=0),pose(1,x0,y0)]
        objects.extend([
            txt("compare.expected","Expected",comparison_label(140,115,280),
                font_size=22,stroke="#c7bbff",layer=6),
            txt("compare.observed","Observed",comparison_label(140,355,680),
                font_size=22,stroke="#c7bbff",layer=6),
            track("compare.result","text",appearing(480,426),
                state_labels=["Match" if a == b else "Mismatch" for a,b,_ in motion.rows],
                font_size=25,stroke="#58e2c3",layer=6)])
        base = base.model_copy(update={"objects":objects})
    if advice and advice.composition == "focal":
        # Keep the expanded circuit inside the frame while enlarging compact views.
        zoom = 1.02 if motion.kind in ("gate_circuit","gate_table") else 1.08
        base = base.model_copy(update={"camera":[CameraPose(at=0,x=480,y=240),
            CameraPose(at=.38,x=480,y=240,zoom=zoom),CameraPose(at=.75,x=480,y=240,zoom=zoom),
            CameraPose(at=1,x=480,y=240)]})
    if advice and advice.composition in ("focal","spatial"):
        objects = [o.model_copy(update={"font_size":min(80,o.font_size*1.12)})
                   if o.shape == "text" and not o.value_text and not o.id.endswith(".label")
                   else o for o in base.objects]
        base = base.model_copy(update={"objects":objects})
    if advice and advice.choreography == "pulse":
        objects = [o.model_copy(update={"stroke_width":min(16,o.stroke_width*1.35)})
                   if o.signal and o.shape == "path" and not o.closed else o for o in base.objects]
        base = base.model_copy(update={"objects":objects})
    if advice and advice.choreography == "progressive" and motion.kind == "gate_circuit":
        objects = []
        for obj in base.objects:
            delay = (.14 if obj.id.startswith("net.term") else .08 if obj.id.startswith("product.")
                     else 0)
            if delay and len(obj.poses) == 6:
                poses = [p.model_copy(update={"at":p.at+delay}) if p.at in (.30,.44) else p
                         for p in obj.poses]
                obj = obj.model_copy(update={"poses":poses})
            objects.append(obj)
        base = base.model_copy(update={"objects":objects})
    if not motion.gate and advice and advice.strategy == base.strategy:
        # Advice changes emphasis and framing only; geometry and verified data
        # remain controlled by the local director.
        focus = advice.focus if motion.kind == "linear" or advice.focus != "formula" else base.focus
        if focus == "formula" and motion.kind == "linear":
            objects = [o.model_copy(update={"font_size":min(80,o.font_size*1.12)})
                       if o.id.startswith("formula.") and o.shape == "text" else o for o in base.objects]
        elif focus == "signals":
            objects = [o.model_copy(update={"stroke_width":min(16,o.stroke_width*1.4)})
                       if o.id == "function.line" else o for o in base.objects]
        else:
            objects = base.objects
        camera = [CameraPose(at=0,x=480,y=240),CameraPose(at=.5,x=480,y=240,zoom=1.02),
                  CameraPose(at=1,x=480,y=240)]
        base = base.model_copy(update={"focus":focus,"objects":objects,"camera":camera})
    phrases = [( .32, "An apostrophe means NOT"), (.67, "The plus sign means OR")]
    anchors = [Anchor(at=at, phrase=phrase) for at, phrase in phrases
               if motion.kind == "gate_circuit" and phrase.casefold() in narration.casefold()]
    return Storyboard.model_validate({**base.model_dump(), "narration": narration,
        "concept_ids": list(concept_ids), "objective_ids": list(objective_ids), "anchors": anchors})
