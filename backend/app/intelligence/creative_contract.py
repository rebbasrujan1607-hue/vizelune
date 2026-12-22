"""Typed creative direction. Coordinates are data; only trusted primitives render."""
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import ConceptId, Model
from .cinematic import (Anchor, CameraPose, Storyboard, gate_outline, path, pose, track, txt)
from .director import MotionPlan
from .gate_lesson import expected_rows

Topic = Literal["definition", "circuit", "expression", "table", "changes", "application"]
SourceAlias = Literal["s0","s1","s2","s3","s4","s5","s6","s7","s8","s9",
                      "s10","s11","s12","s13","s14","s15"]
Binding = Literal["none", "A", "B", "Y", "notA", "notB", "term1", "term2",
                  "main_gate", "notA_gate", "notB_gate", "and1_gate", "and2_gate", "or_gate",
                  "expression", "table", "expected", "observed", "mismatch"]


class CreativeNode(Model):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,23}$")
    kind: Literal["bit", "gate", "label", "formula", "table"]
    binding: Binding
    label: str = Field(max_length=28)
    x: float = Field(ge=45, le=915)
    y: float = Field(ge=45, le=410)
    from_x: float = Field(ge=45, le=915)
    from_y: float = Field(ge=45, le=410)
    scale: float = Field(ge=.65, le=1.65)
    enter: float = Field(ge=0, le=.9)
    settle: float = Field(ge=.05, le=.98)
    layer: int = Field(ge=1, le=8)
    tone: Literal["primary", "signal", "muted"]

    def timing_and_binding(self):
        allowed = {
            "bit": {"A", "B", "Y", "notA", "notB", "term1", "term2", "expected", "observed", "mismatch"},
            "gate": {"main_gate", "notA_gate", "notB_gate", "and1_gate", "and2_gate", "or_gate"},
            "label": {"none"}, "formula": {"expression"}, "table": {"table"},
        }
        if self.binding not in allowed[self.kind] or self.settle <= self.enter:
            raise ValueError("Invalid primitive binding or timing")
        if self.kind == "label":
            if not self.label.strip() or not all(c.isalpha() or c in " ,:-" for c in self.label):
                raise ValueError("Labels must be short plain language")
        elif self.label:
            raise ValueError("Only label primitives accept text")
        return self


class CreativeEdge(Model):
    source: str
    target: str
    route: Literal["straight", "elbow"]
    start: float = Field(ge=0, le=.95)
    finish: float = Field(ge=.05, le=1)


class TeachingBeat(Model):
    row: int = Field(ge=0, le=3)
    narration: str = Field(min_length=24, max_length=180)
    cue: str = Field(min_length=8, max_length=50)


class CreativeScene(Model):
    concept_ids: list[ConceptId] = Field(min_length=1, max_length=10)
    topics: list[Topic] = Field(min_length=1, max_length=4)
    teaching_goal: str = Field(min_length=10, max_length=180)
    metaphor: str = Field(max_length=140)
    nodes: list[CreativeNode] = Field(min_length=2, max_length=18)
    edges: list[CreativeEdge] = Field(max_length=18)
    beats: list[TeachingBeat] = Field(min_length=1, max_length=4)
    camera_x: float = Field(ge=360, le=600)
    camera_y: float = Field(ge=190, le=280)
    zoom: float = Field(ge=1, le=1.12)
    transition: Literal["cut", "fade"]
    acceptance: list[str] = Field(min_length=1, max_length=4)


class CreativeDirection(Model):
    strategy: str = Field(min_length=20, max_length=400)
    scenes: list[CreativeScene] = Field(min_length=4, max_length=8)

    def validate_references(self, request):
        # The single source excerpt carries the ordered source concept IDs.
        import json
        catalog = next(e for e in request.excerpts if e.source_id == "src_catalog")
        ids = json.loads(catalog.text)["concept_ids"]
        if not set(c for s in self.scenes for c in s.concept_ids) <= set(ids):
            raise ValueError("Unknown source concept")

    def validate_lesson(self, concept_ids):
        if [c for s in self.scenes for c in s.concept_ids] != concept_ids:
            raise ValueError("Every source concept must appear once, in source order")
        topics = {t for s in self.scenes for t in s.topics}
        if topics != {"definition", "circuit", "expression", "table", "changes", "application"}:
            raise ValueError("All lesson topics are required")
        rows_seen = set()
        for scene in self.scenes:
            for node in scene.nodes:
                node.timing_and_binding()
            nodes = {n.id:n for n in scene.nodes}
            if len(nodes) != len(scene.nodes):
                raise ValueError("Duplicate object identity")
            bindings = {n.binding for n in scene.nodes}
            rows = [b.row for b in scene.beats]
            rows_seen.update(rows)
            narration = " ".join(b.narration for b in scene.beats)
            last = -1
            for beat in scene.beats:
                at = narration.find(beat.cue)
                if not beat.narration.startswith(beat.cue) or at <= last or narration.count(beat.cue) != 1:
                    raise ValueError("Narration cues must uniquely anchor ordered beats")
                last = at
            if "definition" in scene.topics and not {"A","B","Y","main_gate"} <= bindings:
                raise ValueError("Definition needs a gate and its signals")
            if "expression" in scene.topics and "expression" not in bindings:
                raise ValueError("Expression must be visible")
            if "table" in scene.topics and ("table" not in bindings or rows != [0,1,2,3]):
                raise ValueError("Table must show all four ordered states")
            if "changes" in scene.topics and len(set(rows)) < 2:
                raise ValueError("Changes require multiple states")
            if "application" in scene.topics and (not {"expected","observed","mismatch"} <= bindings
                                                   or len({r == 0 or r == 3 for r in rows}) < 2):
                raise ValueError("Application must show both match and mismatch")
            pairs = set()
            allowed_pairs = {
                ("A","main_gate"),("B","main_gate"),("expected","main_gate"),("observed","main_gate"),
                ("main_gate","Y"),("main_gate","mismatch"),
                ("A","notA_gate"),("B","notB_gate"),("notA_gate","and1_gate"),("B","and1_gate"),
                ("A","and2_gate"),("notB_gate","and2_gate"),("and1_gate","or_gate"),
                ("and2_gate","or_gate"),("or_gate","Y"),
            }
            for edge in scene.edges:
                if edge.source not in nodes or edge.target not in nodes or edge.source == edge.target:
                    raise ValueError("Invalid connection")
                a, b = nodes[edge.source], nodes[edge.target]
                if not max(a.settle,b.settle) <= edge.start < edge.finish:
                    raise ValueError("Connections must follow object placement")
                if a.kind not in ("bit","gate") or b.kind not in ("bit","gate"):
                    raise ValueError("Connections require signals or gates")
                pair = (a.binding,b.binding)
                if pair not in allowed_pairs or pair in pairs:
                    raise ValueError("Invalid or duplicate logical connection")
                pairs.add(pair)
            if "circuit" in scene.topics:
                required = {("A","notA_gate"),("B","notB_gate"),("notA_gate","and1_gate"),
                            ("B","and1_gate"),("A","and2_gate"),("notB_gate","and2_gate"),
                            ("and1_gate","or_gate"),("and2_gate","or_gate"),("or_gate","Y")}
                if not required <= pairs:
                    raise ValueError("The XOR sum of products circuit is incomplete")
            if any(n.binding in ("notA_gate","notB_gate","and1_gate","and2_gate","or_gate")
                   for n in scene.nodes) and "circuit" not in scene.topics:
                raise ValueError("Internal gates require circuit validation")
        if rows_seen != {0,1,2,3}:
            raise ValueError("All XOR states must be represented")
        return self


class DraftScene(CreativeScene):
    concept_ids: list[SourceAlias] = Field(min_length=1, max_length=10)


class DraftCreativeDirection(Model):
    strategy: str = Field(min_length=20, max_length=400)
    scenes: list[DraftScene] = Field(min_length=4, max_length=8)

    def validate_references(self, request):
        import json
        catalog = next(e for e in request.excerpts if e.source_id == "src_catalog")
        aliases = {b["id"] for b in json.loads(catalog.text)["source_blocks"]}
        if not {c for s in self.scenes for c in s.concept_ids} <= aliases:
            raise ValueError("Unknown source alias")

    def resolve(self, ids):
        """Expand short model-facing aliases and repair mechanical cue formatting."""
        aliases = {f"s{i}":cid for i,cid in enumerate(ids)}
        data = self.model_dump()
        for scene in data["scenes"]:
            scene["concept_ids"] = [aliases[c] for c in scene["concept_ids"]]
            for node in scene["nodes"]:
                if node["kind"] != "label":
                    node["label"] = ""
            for beat in scene["beats"]:
                if not beat["narration"].startswith(beat["cue"]):
                    beat["cue"] = " ".join(beat["narration"].split()[:4])[:50]
        return CreativeDirection.model_validate(data)


BIT_BINDINGS = {"A":"A","B":"B","Y":"Y","notA":"notA","notB":"notB","term1":"term1",
                "term2":"term2","expected":"A","observed":"B","mismatch":"Y"}
GATE_OUTPUT = {"main_gate":"Y","notA_gate":"notA","notB_gate":"notB","and1_gate":"term1",
               "and2_gate":"term2","or_gate":"Y"}
COLORS = {"primary":"#c7bbff","signal":"#58e2c3","muted":"#aabbd0"}


def compile_scene(scene, concept_ids, objective_ids, gate="xor"):
    """Translate validated primitives into the existing E12/E23 storyboard."""
    objects, nodes = [], {n.id:n for n in scene.nodes}
    def depth(node_id, visiting=frozenset()):
        if node_id in visiting:
            raise ValueError("Cyclic creative connections")
        parents = [e.source for e in scene.edges if e.target == node_id]
        return 1 + max(depth(p,visiting | {node_id}) for p in parents) if parents else 0
    def poses(n):
        return [pose(0,n.from_x,n.from_y,scale=n.scale,opacity=0),
                pose(n.enter if n.enter > 0 else .001,n.from_x,n.from_y,scale=n.scale,opacity=0),
                pose(n.settle,n.x,n.y,scale=n.scale),pose(1,n.x,n.y,scale=n.scale)]
    def add_text(id, text, x, y, size, color, layer, ps=None, **kw):
        objects.append(txt(id,text,ps or [pose(0,x,y),pose(1,x,y)],font_size=size,stroke=color,layer=layer,**kw))
    for n in scene.nodes:
        ps, col, ident = poses(n), COLORS[n.tone], "c."+n.id
        if n.kind == "bit":
            signal = BIT_BINDINGS[n.binding]
            objects.append(track(ident,"circle",ps,radius=27,signal=signal,stroke=col,fill="#142e37",layer=n.layer))
            add_text(ident+".value","",0,0,27,"#edf4ff",min(9,n.layer+1),ps,signal=signal,value_text=True)
            label = {"expected":"Expected","observed":"Observed","mismatch":"Mismatch"}.get(n.binding,n.binding)
            lp = [p.model_copy(update={"y":p.y-49*p.scale}) for p in ps]
            add_text(ident+".label",label,0,0,22,col,min(9,n.layer+1),lp)
        elif n.kind == "gate":
            kind = (gate if n.binding == "main_gate" else "not" if n.binding.startswith("not")
                    else "and" if n.binding.startswith("and") else "or")
            signal = GATE_OUTPUT[n.binding]
            objects.append(path(ident,gate_outline(kind),ps,closed=True,fill="#202c48",stroke=col,
                                signal=signal,glow=True,layer=n.layer))
            if kind in ("xor", "xnor"):
                arc = [(-100+40*__import__("math").sin(__import__("math").pi*i/24),-72+144*i/24) for i in range(25)]
                objects.append(path(ident+".arc",arc,ps,stroke=col,layer=n.layer))
            if kind in ("not", "nand", "nor", "xnor"):
                bp = [p.model_copy(update={"x":p.x+99*p.scale}) for p in ps]
                objects.append(track(ident+".bubble","circle",bp,radius=8,stroke=col,fill="#202c48",layer=n.layer))
            add_text(ident+".name",kind.upper(),0,0,26,"#edf4ff",min(9,n.layer+1),ps)
            if n.binding in ("and1_gate","and2_gate") and "circuit" in scene.topics:
                first = n.binding == "and1_gate"
                tp = [p.model_copy(update={"y":p.y+86*p.scale}) for p in ps]
                add_text(ident+".term","A′B" if first else "AB′",0,0,24,
                         "#58e2c3" if first else "#c7bbff",min(9,n.layer+1),tp)
        elif n.kind == "label":
            add_text(ident,n.label,0,0,30,col,n.layer,ps)
        elif n.kind == "formula":
            if "circuit" not in scene.topics:
                formulas = {"xor":"Y = A′B + AB′", "xnor":"Y = A′B′ + AB", "and":"Y = AB",
                            "or":"Y = A + B", "nand":"Y = (AB)′", "nor":"Y = (A + B)′",
                            "not":"Y = A′"}
                add_text(ident,formulas[gate],0,0,40,col,n.layer,ps)
            else:
                # Match the two product terms to the labels beneath their gates.
                from ..engines.cinematic_render import font
                parts = [("Y = ",col),("A′B","#58e2c3"),(" + ",col),("AB′","#c7bbff")]
                widths = [font(40).getlength(text)/2 for text,_ in parts]
                cursor = -sum(widths)/2
                for j, ((text,color),width) in enumerate(zip(parts,widths)):
                    dx = cursor+width/2
                    fp = [p.model_copy(update={"x":p.x+dx*p.scale}) for p in ps]
                    add_text(ident+f".part{j}",text,0,0,40,color,n.layer,fp)
                    cursor += width
        elif n.kind == "table":
            # The table's values are generated from the same verified rows as the signals.
            headers = ["A","Y"] if gate == "not" else ["A","B","Y"]
            for r, values in enumerate([headers, *expected_rows(gate)]):
                if r:
                    rp = [p.model_copy(update={"x":p.x,"y":p.y+(r-2)*43*p.scale}) for p in ps]
                    objects.append(path(f"{ident}.row{r}",[(-84,-18),(84,-18),(84,18),(-84,18)],rp,
                                        closed=True,fill="#173e48",stroke="#3d9b93",layer=max(0,n.layer-1),
                                        row_index=r-1,active_only=True))
                for c, value in enumerate(values):
                    dx, dy = (c-(len(headers)-1)/2)*55, (r-2)*43
                    tp = [p.model_copy(update={"x":p.x+dx*p.scale,"y":p.y+dy*p.scale}) for p in ps]
                    add_text(f"{ident}.r{r}c{c}",str(value),0,0,25,col,min(9,n.layer+1),tp,
                             row_index=r-1 if r else None)
    for i, edge in enumerate(scene.edges):
        a,b = nodes[edge.source],nodes[edge.target]
        signal = BIT_BINDINGS.get(a.binding) or GATE_OUTPUT.get(a.binding)
        if not signal:
            raise ValueError("Connection source has no verified signal")
        from .creative_geometry import route
        points = route(a,b,signal,scene.nodes,edge.route)
        ps = [pose(0,0,0,reveal=0),pose(edge.start,0,0,reveal=0),
              pose(edge.finish,0,0,reveal=1),pose(1,0,0)]
        # Avoid duplicate initial keyframes when an edge starts at zero.
        if edge.start == 0:
            ps.pop(1)
        stage = depth(a.id)
        count = max(depth(e.source) for e in scene.edges)+1
        objects.append(path(f"wire.{i}",points,ps,signal=signal,stroke="#58e2c3",layer=0,
                            pulse_stage=stage,pulse_count=count,glow=True))
    narration = " ".join(b.narration for b in scene.beats)
    anchors = [Anchor(at=at,phrase=phrase) for at,phrase in
               ((.22,"A-prime"),(.46,"Each AND path"),(.71,"the OR combines"))
               if phrase in narration] if "circuit" in scene.topics else []
    motion = MotionPlan(kind="gate_step",title=gate.upper()+" teaching scene",gate=gate,
                        rows=[list(r) for r in expected_rows(gate)],order=[b.row for b in scene.beats])
    # A restrained push toward the teaching focus keeps the authored framing
    # while leaving the caption band and canvas margins intact.
    push = .025 if "circuit" in scene.topics else .04
    camera = [CameraPose(at=0,x=scene.camera_x,y=scene.camera_y,zoom=scene.zoom),
              CameraPose(at=.68,x=scene.camera_x,y=scene.camera_y,zoom=scene.zoom+push),
              CameraPose(at=1,x=scene.camera_x,y=scene.camera_y,zoom=scene.zoom+push)]
    return Storyboard(motion=motion,objective=scene.teaching_goal[:120],
        relationships=["All signal values follow the verified gate truth table"],
        strategy="trace",continuity="gate."+gate,narration=narration,concept_ids=concept_ids,
        objective_ids=objective_ids,objects=objects,anchors=anchors,
        camera=camera,
        state_cues=[{"phrase":b.cue,"row":b.row} for b in scene.beats],transition=scene.transition)
