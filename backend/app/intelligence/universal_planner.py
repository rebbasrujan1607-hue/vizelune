"""Capability-driven composition of source assertions into trusted visual objects."""
import textwrap
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model
from .cinematic import CameraPose, UniversalEvidence
from .semantic_world import SemanticWorld, extract_world
from .universal_visual import VisualAction, VisualObject, UniversalScene, compile_visual

Layout = Literal["containment", "transfer", "transformation", "comparison", "network", "sequence", "cluster", "spatial"]


class EntityStyle(Model):
    entity: str
    glyph: Literal["circle", "rectangle", "polygon"]


class Placement(Model):
    entity: str
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class VisualChoice(Model):
    """Creative choices cannot introduce entities, claims, coordinates or code."""
    layout: Layout
    styles: list[EntityStyle] = Field(min_length=2, max_length=4)
    animation: Literal["progressive", "trace", "steady"]
    focus: str
    placements: list[Placement] = Field(default_factory=list, max_length=4)

    def check(self, world):
        ids = [s.entity for s in self.styles]
        if len(set(ids)) != len(ids) or set(ids) != {e.id for e in world.entities}:
            raise ValueError("Every source entity must be represented once")
        if self.focus not in {r.id for r in world.relations}:
            raise ValueError("Unknown focus relationship")
        if self.layout not in layouts(world):
            raise ValueError("Layout does not represent the source relationships")
        if self.layout in ("transfer", "transformation") and self.animation == "steady":
            raise ValueError("This relationship requires a visible state change")
        if self.layout == "spatial":
            positions = {p.entity: (p.x, p.y) for p in self.placements}
            if len(positions) != len(ids) or set(positions) != set(ids):
                raise ValueError("Spatial composition requires every entity")
            for i, a in enumerate(ids):
                for b in ids[i+1:]:
                    ax, ay = positions[a]
                    bx, by = positions[b]
                    if abs(ax-bx) < .23 and abs(ay-by) < .43:
                        raise ValueError("Spatial objects are too close")
            for r in world.relations:
                if len(r.objects) != 1 or positions[r.objects[0]][0]-positions[r.subject][0] < .25:
                    raise ValueError("Spatial links must run from left to right")
                ax, ay = positions[r.subject]
                bx, by = positions[r.objects[0]]
                for eid, (x,y) in positions.items():
                    if eid in (r.subject, r.objects[0]) or not ax < x < bx:
                        continue
                    line_y = ay+(by-ay)*(x-ax)/(bx-ax)
                    if abs(y-line_y) < .35:
                        raise ValueError("Spatial link crosses another object")
        elif self.placements:
            raise ValueError("Only spatial compositions accept placements")
        return self


class DraftVisualScene(Model):
    """Model-facing choices; all geometry and source identities resolve locally."""
    layout_index: int = Field(ge=0, le=3)
    glyphs: list[Literal["circle", "rectangle", "polygon"]] = Field(max_length=4)
    focus_index: int = Field(ge=0, le=2)
    animation: Literal["progressive", "trace", "steady"]
    positions: list[tuple[float, float]] = Field(default_factory=list, max_length=4)


class UniversalDirectorBrief(Model):
    scenes: list[DraftVisualScene] = Field(min_length=1, max_length=16)

    def choices(self, items):
        if len(self.scenes) != len(items):
            raise ValueError("Visual scene count differs")
        out = []
        for draft, item in zip(self.scenes, items, strict=True):
            world = extract_world(item["text"])
            options = layouts(world) if item["available_methods"][0] not in ("logic", "formula", "code", "graph") else []
            if not options:
                if draft.glyphs or draft.positions or draft.layout_index or draft.focus_index or draft.animation != "steady":
                    raise ValueError("Unavailable visual capability")
                out.append(None)
                continue
            if (draft.layout_index >= len(options) or len(draft.glyphs) != len(world.entities)
                    or draft.focus_index >= len(world.relations)):
                raise ValueError("Invalid visual choice")
            if draft.positions and len(draft.positions) != len(world.entities):
                raise ValueError("Spatial position count differs from the source")
            choice = VisualChoice(layout=options[draft.layout_index], focus=world.relations[draft.focus_index].id,
                animation=draft.animation, styles=[EntityStyle(entity=e.id, glyph=g)
                    for e,g in zip(world.entities, draft.glyphs, strict=True)],
                placements=[Placement(entity=e.id, x=p[0], y=p[1]) for e,p in
                            zip(world.entities, draft.positions)] if draft.positions else [])
            out.append(choice.check(world))
        return out

    def validate_references(self, request):
        import json
        items = json.loads(next(e.text for e in request.excerpts if e.source_id == "src_catalog"))
        self.choices(items)

    def resolve(self, items):
        from .general_direction import DirectedScene, LessonDirection, automatic_scene
        scenes = []
        for item, choice in zip(items, self.choices(items), strict=True):
            method = item["available_methods"][0]
            if choice:
                scenes.append(DirectedScene(sources=[item["concept_id"]], method="relationship",
                    strategy="construct", elements=[], links=[], focus="spatial", motion="progressive",
                    transition="fade", bridge="", rationale="Compose the explicit source relationships.",
                    universal=choice))
            elif method in ("logic", "formula", "code", "graph"):
                scenes.append(DirectedScene(sources=[item["concept_id"]], method=method,
                    strategy="construct", elements=[], links=[], focus="balanced", motion="steady",
                    transition="cut", bridge="", rationale="Use the checked local domain adapter."))
            else:
                scene = automatic_scene(item["concept_id"], item["text"], None)
                if not scene:
                    raise ValueError("No source-bound visual fallback")
                scenes.append(scene)
        return LessonDirection(scenes=scenes)


def layouts(world):
    if not 2 <= len(world.entities) <= 4 or not 1 <= len(world.relations) <= 3:
        return []
    if len(world.relations) == 1:
        kind = world.relations[0].kind
        if kind == "contains":
            return ["containment", "cluster"]
        if kind == "transfer":
            return ["transfer"]
        if kind == "transform":
            return ["transformation"]
        if kind in ("compare", "covary"):
            return ["comparison"]
    if any(r.kind in ("contains", "transfer") for r in world.relations):
        return []
    options = ["network", "sequence"] if len(world.entities) <= 3 else ["network"]
    if all(r.kind in ("cause", "requires") and len(r.objects) == 1 for r in world.relations):
        options.append("spatial")
    return options


def default_choice(world):
    options = layouts(world)
    if not options:
        return None
    return VisualChoice(layout=options[0], focus=world.relations[0].id,
        styles=[EntityStyle(entity=e.id, glyph="rectangle" if i == 0 else "circle")
                for i, e in enumerate(world.entities)], animation="progressive")


def plan_visual(world: SemanticWorld, choice: VisualChoice):
    choice.check(world)
    labels = {e.id:e.label for e in world.entities}
    styles = {s.entity:s.glyph for s in choice.styles}
    objects, actions = [], []
    progressive = choice.animation != "steady"

    def obj(id, shape, x, y, **kw):
        objects.append(VisualObject(id=id, shape=shape, x=x, y=y, **kw))
        return id

    def act(id, kind, start, end, **kw):
        if progressive:
            actions.append(VisualAction(target=id, kind=kind, start=start, end=end, **kw))

    def label(eid, x, y, width=160):
        # Separate lines remain exact source excerpts for the existing source audit.
        lines = textwrap.wrap(labels[eid], width=max(9, int(width/14)), break_long_words=False)
        if len(lines) > 4 or any(len(l) > 30 for l in lines):
            raise ValueError("Entity label cannot fit legibly")
        for i, line in enumerate(lines):
            ident = f"v_{eid}_{i}"
            # Source text tracks use a distinct prefix in the compiler below.
            obj(ident, "text", x, y+(i-(len(lines)-1)/2)*27, text=line, font_size=24,
                tone="primary", layer=6, source_entity=eid)
            act(ident, "create", .03, .16)

    def glyph(eid, x, y, width=120):
        shape = styles[eid]
        ident = "shape_" + eid
        if shape == "polygon":
            obj(ident, shape, x, y-48, width=92, height=60,
                points=[(0,-1),(1,0),(0,1),(-1,0)], tone="accent", layer=2)
        elif shape == "circle":
            obj(ident, shape, x, y-48, width=68, height=68, tone="accent", layer=2)
        else:
            obj(ident, shape, x, y-48, width=104, height=56, tone="accent", layer=2)
        act(ident, "create", .02, .18)
        label(eid, x, y+24, width-10)

    def line(id, pts, arrow=True, tone="muted", start=.2, end=.5):
        xs, ys = zip(*pts)
        x, y = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
        w, h = max(2, max(xs)-min(xs)), max(2, max(ys)-min(ys))
        norm = [((a-x)*2/w, (b-y)*2/h) for a,b in pts]
        obj(id, "arrow" if arrow else "path", x, y, width=w, height=h, points=norm, tone=tone, layer=1)
        act(id, "connect", start, end)

    # Source assertions and arbitrary glyphs are conceptual, not simulations.
    obj("scope_label", "text", 480, 24, text="Conceptual view · source claims",
        font_size=16, tone="muted", layer=7)
    relation = next(r for r in world.relations if r.id == choice.focus)
    if choice.layout == "spatial":
        positions = {p.entity: (120+720*p.x, 105+250*p.y) for p in choice.placements}
        for eid, (x,y) in positions.items():
            glyph(eid, x, y, 150)
        for i, r in enumerate(world.relations):
            x1, y1 = positions[r.subject]
            x2, y2 = positions[r.objects[0]]
            line(f"edge_{i}", [(x1+55,y1-48),(x2-55,y2-48)],
                 tone="accent" if r.id == choice.focus else "muted")
            obj(f"predicate_{i}", "text", (x1+x2)/2, (y1+y2)/2-62, text=r.predicate,
                font_size=16, tone="muted", layer=6)
            if choice.animation == "trace":
                ident = f"trace_{i}"
                obj(ident, "point", x1+55, y1-48, width=12, height=12, tone="accent", layer=5)
                act(ident, "move", .6, .88, delta=(x2-x1-110, y2-y1))
    elif choice.layout == "cluster":
        glyph(relation.subject, 480, 165, 240)
        for i, eid in enumerate(relation.objects):
            x = 480+(i-(len(relation.objects)-1)/2)*220
            glyph(eid, x, 345, 165)
            line(f"branch_{i}", [(480,230),(480,260),(x,260),(x,285)], tone="accent")
    elif choice.layout == "sequence":
        ids = [e.id for e in world.entities]
        positions = {eid: (320, 115+i*145) for i,eid in enumerate(ids)}
        for eid, (x,y) in positions.items():
            glyph(eid, x, y, 200)
        for i, r in enumerate(world.relations):
            if len(r.objects) != 1:
                raise ValueError("Sequence requires binary relationships")
            _, y1 = positions[r.subject]
            _, y2 = positions[r.objects[0]]
            x = 525+i*65
            line(f"edge_{i}", [(420,y1),(x,y1),(x,y2),(420,y2)],
                 arrow=r.kind not in ("compare", "covary"),
                 tone="accent" if r.id == choice.focus else "muted")
            obj(f"predicate_{i}", "text", 745, (y1+y2)/2, text=r.predicate,
                font_size=20, tone="muted", layer=6)
    elif choice.layout == "containment":
        obj("container", "rectangle", 480, 230, width=800, height=310, tone="muted", layer=0)
        act("container", "reveal", .02, .22)
        label(relation.subject, 480, 100, 340)
        n = len(relation.objects)
        for i, eid in enumerate(relation.objects):
            glyph(eid, 480+(i-(n-1)/2)*220, 240, 165)
    elif choice.layout == "transfer":
        origin, destination = relation.objects
        glyph(origin, 180, 220, 160)
        glyph(destination, 780, 220, 160)
        label(relation.subject, 480, 85, 260)
        line("route", [(280, 310),(680, 310)], tone="accent")
        obj("traveler", "point", 280, 310, width=18, height=18, tone="accent", layer=5)
        act("traveler", "move", .35, .82, delta=(400, 0))
    elif choice.layout == "transformation":
        origin, destination = relation.subject, relation.objects[0]
        glyph(origin, 180, 215, 160)
        glyph(destination, 780, 215, 160)
        obj("morph", "polygon", 480, 215, width=80, height=80,
            points=[(-1,-1),(1,-1),(1,1),(-1,1)],
            target_points=[(0,-1),(1,0),(0,1),(-1,0)], tone="accent", layer=3)
        act("morph", "transform", .25, .78)
        line("route", [(280, 310),(680, 310)], tone="accent")
    else:
        ids = [e.id for e in world.entities]
        n = len(ids)
        positions = {eid:(150+i*660/(n-1), 215) for i,eid in enumerate(ids)}
        for eid, (x,y) in positions.items():
            glyph(eid, x, y, min(160, 620/n))
        if choice.layout == "comparison":
            # No bar length or numeric scale is implied.
            symbol = ">" if relation.predicate == "is greater than" else "<" if relation.predicate == "is less than" else "≈"
            if relation.kind == "covary":
                symbol = "as"
                first, second = relation.predicate.split(" as ")
                for i, verb in enumerate((first, second)):
                    obj(f"change_{i}", "text", 150+i*660, 310,
                        text="↑" if verb in ("increases", "rises") else "↓",
                        font_size=32, tone="accent", layer=6)
            obj("comparison", "text", 480, 365, text=symbol, font_size=34, tone="warm", layer=6)
        else:
            for i, r in enumerate(world.relations):
                if len(r.objects) != 1:
                    raise ValueError("Network requires binary relationships")
                x1, _ = positions[r.subject]
                x2, _ = positions[r.objects[0]]
                # Separate lanes keep links out of the object shapes.
                y = 310+i*36
                line(f"edge_{i}", [(x1,285),(x1,y),(x2,y),(x2,285)],
                     arrow=r.kind not in ("compare", "covary"),
                     tone="accent" if r.id == choice.focus else "muted",
                     start=.18+i*.12, end=.4+i*.12)
                obj(f"predicate_{i}", "text", (x1+x2)/2, y+14, text=r.predicate[:40],
                    font_size=20, tone="muted", layer=6)
                if choice.animation == "trace" and r.kind not in ("compare", "covary"):
                    ident = f"trace_{i}"
                    obj(ident, "point", x1, y, width=12, height=12, tone="accent", layer=5)
                    act(ident, "move", .62, .88, delta=(x2-x1, 0))
    return UniversalScene(objects=objects, actions=actions, camera=[CameraPose(at=0,x=480,y=240),
                           CameraPose(at=1,x=480,y=240)])


def visual_positions(spec):
    positions = {}
    for obj in spec.objects:
        if obj.id.startswith(("shape_ent_", "v_ent_")):
            dx = sum(a.delta[0] for a in spec.actions if a.target == obj.id and a.kind == "move")
            dy = sum(a.delta[1] for a in spec.actions if a.target == obj.id and a.kind == "move")
            positions[obj.id] = (obj.x+dx, obj.y+dy, obj.shape)
    return positions


def continue_visual(spec, previous):
    """Reuse stable source identities across adjacent scenes when movement is small."""
    positions, objects, actions = visual_positions(spec), [], list(spec.actions)
    for obj in spec.objects:
        if obj.id.startswith(("shape_ent_", "v_ent_")):
            old = previous.get(obj.id)
            if old and old[2] == obj.shape:
                dx, dy = obj.x-old[0], obj.y-old[1]
                if 0 < abs(dx)+abs(dy) <= 35:
                    obj = obj.model_copy(update={"x": old[0], "y": old[1]})
                    actions = [a for a in actions if a.target != obj.id]
                    actions.append(VisualAction(target=obj.id, kind="move", start=0, end=.2, delta=(dx,dy)))
        objects.append(obj)
    return UniversalScene.model_validate({**spec.model_dump(), "objects": objects, "actions": actions}), positions


def universal_board(text, narration, concept_ids, objective_ids, choice=None, previous=None):
    world = extract_world(text)
    choice = choice or default_choice(world)
    if choice is None:
        return None
    spec = plan_visual(world, choice)
    if previous:
        spec, _ = continue_visual(spec, previous)
    board = compile_visual(spec, narration, concept_ids, objective_ids, "uv.world")
    evidence = UniversalEvidence(source_text=text, relations=[(r.id,r.evidence.start,r.evidence.end) for r in world.relations],
        unrepresented=[(s.start,s.end) for s in world.unparsed], unrepresented_count=world.unrepresented_count,
        object_ids=[o.id for o in spec.objects])
    return board.model_copy(update={"universal_evidence": evidence}), world, spec
