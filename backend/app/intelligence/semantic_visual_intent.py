"""Bounded semantic visual intents compiled to the existing universal compositor.

Source grounding is mechanical; relationship entailment is accepted only from
the explicit source grammar or a separately trusted review. No model code runs.
"""
import hashlib
import math
import re
from dataclasses import dataclass
from typing import Literal

from PIL import ImageFont
from pydantic import Field, ValidationError, model_validator

from ..contracts.common import Model
from .cinematic import Anchor, CameraPose, ConnectionBinding, UniversalEvidence
from .semantic_world import extract_world, identity, stable_id
from .universal_visual import UniversalScene, VisualAction, VisualObject, compile_visual

Key = str
Kind = Literal["cause", "contains", "transfer", "transform", "compare", "covary", "requires", "association"]
Shape = Literal["circle", "rectangle", "diamond", "polygon", "path", "text", "math"]
Category = Literal["mechanical", "evidence_unresolved", "semantic_contradiction",
                   "unsupported", "geometry", "educational_incomplete"]
KEY = r"^[a-z][a-z0-9_]{0,23}$"


class IntentError(ValueError):
    def __init__(self, category: Category, code: str, location: str = ""):
        self.category, self.code, self.location = category, code, location
        super().__init__(f"{category}:{code}" + (f":{location}" if location else ""))


class Passage(Model):
    id: str
    start: int
    end: int
    text: str


def passages_for(source: str, source_id: str = "source") -> list[Passage]:
    if len(source) > 12000 or not source.strip():
        raise IntentError("evidence_unresolved", "source_outside_bounds")
    result = []
    for m in re.finditer(r"\S(?:.*?)(?:[.!?](?=\s|$)|(?=\n|$))", source):
        raw = m.group().rstrip()
        start, end = m.start(), m.start()+len(raw)
        digest = hashlib.sha256(f"{source_id}:{start}:{end}:{raw}".encode()).hexdigest()[:16]
        result.append(Passage(id="p_"+digest, start=start, end=end, text=raw))
    if not result or len(result) > 96:
        raise IntentError("evidence_unresolved", "passage_count_outside_bounds")
    return result


class EvidenceRef(Model):
    passage_id: str
    quote: str = Field(min_length=1, max_length=240)
    occurrence: int | None = Field(default=None, ge=0, le=31)


class IntentEntity(Model):
    id: str = Field(pattern=KEY)
    kind: Literal["concept", "object", "quantity", "process", "state", "agent", "location", "unknown"]
    role: Literal["subject", "reference", "example", "condition", "result", "unknown"]
    term: EvidenceRef
    label: str = Field(min_length=1, max_length=40)


class IntentRelation(Model):
    id: str = Field(pattern=KEY)
    source: str = Field(pattern=KEY)
    target: str = Field(pattern=KEY)
    kind: Kind
    passages: list[str] = Field(min_length=1, max_length=4)


class CanvasPosition(Model):
    space: Literal["canvas_percent", "inset_percent"]
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)

    def resolve(self):
        return ((960*self.x/100, 460*self.y/100) if self.space == "canvas_percent"
                else (100+760*self.x/100, 70+320*self.y/100))


class Placement(Model):
    """One initial canvas zone or a position relative to another visual object."""
    zone: Literal["auto", "left", "center", "right", "top", "bottom"] | None = None
    relative_to: str | None = Field(default=None, pattern=KEY)
    side: Literal["left", "right", "above", "below"] | None = None
    canvas: CanvasPosition | None = None
    gap: float = Field(default=36, ge=16, le=100)

    @model_validator(mode="after")
    def valid(self):
        if (sum(v is not None for v in (self.zone, self.relative_to, self.canvas)) != 1
                or (self.relative_to is None) != (self.side is None)):
            raise ValueError("Placement needs a zone or a relative object and side")
        return self


class PathIntent(Model):
    space: Literal["normalized_box", "unit_box"]
    vertices: list[tuple[float, float]] = Field(min_length=2, max_length=32)
    target_vertices: list[tuple[float, float]] = Field(default_factory=list, max_length=32)

    @model_validator(mode="after")
    def valid(self):
        low = -1 if self.space == "normalized_box" else 0
        if any(not math.isfinite(v) or not low <= v <= 1 for p in
               [*self.vertices, *self.target_vertices] for v in p):
            raise ValueError("Path vertices outside declared coordinate space")
        if self.target_vertices and len(self.target_vertices) != len(self.vertices):
            raise ValueError("Path morph needs corresponding vertices")
        return self

    def normalized(self, target=False):
        points = self.target_vertices if target else self.vertices
        return [(2*x-1, 2*y-1) for x, y in points] if self.space == "unit_box" else points


class IntentObject(Model):
    id: str = Field(pattern=KEY)
    entity: str = Field(pattern=KEY)
    shape: Shape
    placement: Placement
    size: Literal["small", "medium", "large"] = "medium"
    dimensions: tuple[float, float] | None = None
    geometry: PathIntent | None = None
    group: str | None = Field(default=None, pattern=KEY)
    show_label: bool = True

    @model_validator(mode="after")
    def valid(self):
        if (self.shape in ("polygon", "path")) != (self.geometry is not None):
            raise ValueError("Only polygon and path objects require explicit geometry")
        if self.dimensions and any(not math.isfinite(v) or not 8 <= v <= 160 for v in self.dimensions):
            raise ValueError("Explicit dimensions outside bounds")
        if self.shape == "polygon" and self.geometry:
            start = self.geometry.normalized()
            end = self.geometry.normalized(True) or start
            for step in range(17):
                t = step/16
                points = [(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for a,b in zip(start,end)]
                if not _simple_polygon(points):
                    raise ValueError("Polygon morph must preserve a simple nonzero outline")
        return self


class IntentAction(Model):
    target: str = Field(pattern=KEY)
    kind: Literal["create", "move", "scale", "transform", "highlight", "reveal", "fade"]
    start: float = Field(ge=0, lt=1)
    end: float = Field(gt=0, le=1)
    destination: Placement | None = None
    scale: float | None = Field(default=None, ge=.6, le=1.6)
    target_shape: Literal["rectangle", "diamond"] | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.end <= self.start:
            raise ValueError("Action interval must increase")
        if (self.kind == "move") != (self.destination is not None):
            raise ValueError("Move needs a destination")
        if (self.kind == "scale") != (self.scale is not None):
            raise ValueError("Scale needs a factor")
        if self.target_shape and self.kind != "transform":
            raise ValueError("Target shape requires a transform")
        return self


class IntentConnection(Model):
    id: str = Field(pattern=KEY)
    relation: str = Field(pattern=KEY)
    source: str = Field(pattern=KEY)
    target: str = Field(pattern=KEY)
    directed: bool = False


class IntentGroup(Model):
    id: str = Field(pattern=KEY)
    members: list[str] = Field(min_length=2, max_length=12)


class IntentObjective(Model):
    id: str = Field(pattern=KEY)
    description: str = Field(min_length=5, max_length=160)
    passages: list[str] = Field(min_length=1, max_length=4)
    objects: list[str] = Field(min_length=1, max_length=12)
    requires_visual: bool = True
    requires_motion: bool = False


class NarrationCue(Model):
    at: float = Field(gt=0, lt=1)
    phrase: str = Field(min_length=3, max_length=60)


class SemanticVisualIntent(Model):
    version: Literal["1.0.0"] = "1.0.0"
    scope: Literal["conceptual_illustration", "verified_simulation"]
    entities: list[IntentEntity] = Field(min_length=1, max_length=12)
    relationships: list[IntentRelation] = Field(default_factory=list, max_length=12)
    objects: list[IntentObject] = Field(min_length=1, max_length=16)
    groups: list[IntentGroup] = Field(default_factory=list, max_length=8)
    connections: list[IntentConnection] = Field(default_factory=list, max_length=12)
    actions: list[IntentAction] = Field(default_factory=list, max_length=24)
    objectives: list[IntentObjective] = Field(min_length=1, max_length=12)
    narration: str = Field(min_length=10, max_length=600)
    narration_evidence: list[str] = Field(min_length=1, max_length=8)
    cues: list[NarrationCue] = Field(default_factory=list, max_length=8)
    unresolved: list[str] = Field(default_factory=list, max_length=12)


def _simple_polygon(points):
    if len(points) < 3 or len(set(points)) != len(points):
        return False
    edges = list(zip(points, [*points[1:], points[0]]))
    area = sum(a[0]*b[1]-b[0]*a[1] for a,b in edges)
    if abs(area) < 1e-6:
        return False
    cross = lambda a,b,c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    for i,(a,b) in enumerate(edges):
        for j,(c,d) in enumerate(edges):
            if j <= i or j == i+1 or (i == 0 and j == len(edges)-1):
                continue
            if cross(a,b,c)*cross(a,b,d) <= 0 and cross(c,d,a)*cross(c,d,b) <= 0:
                return False
    return True


@dataclass(frozen=True)
class ReviewedAlias:
    source_term: str
    display_label: str


@dataclass(frozen=True)
class ReviewedRelation:
    """Trusted review supplied outside model output; attests source entailment only."""
    source: str
    target: str
    kind: str
    passages: tuple[str, ...]


@dataclass(frozen=True)
class ReviewedNarration:
    text: str
    passages: tuple[str, ...]


def resolve_ref(ref, passages):
    p = passages.get(ref.passage_id)
    if not p:
        raise IntentError("evidence_unresolved", "unknown_passage", ref.passage_id)
    matches = list(re.finditer(r"(?<!\w)" + re.escape(ref.quote) + r"(?!\w)", p.text, re.I))
    if ref.occurrence is not None:
        if ref.occurrence >= len(matches):
            raise IntentError("evidence_unresolved", "ambiguous_or_missing_quote", p.id)
        m = matches[ref.occurrence]
        return (p.start+m.start(), p.start+m.end(), m.group())
    if len(matches) != 1:
        raise IntentError("evidence_unresolved", "ambiguous_or_missing_quote", p.id)
    m = matches[0]
    return (p.start+m.start(), p.start+m.end(), m.group())


def _unique(items, field):
    result = {x.id: x for x in items}
    if len(result) != len(items):
        raise IntentError("mechanical", "duplicate_id", field)
    return result


def _relation_evidence(r, terms, passages, reviews):
    ids = set(r.passages)
    if len(ids) != len(r.passages) or not ids <= passages.keys():
        raise IntentError("evidence_unresolved", "unknown_or_duplicate_passage", r.id)
    if any(not any(lo >= passages[p].start and hi <= passages[p].end for p in ids)
           for lo, hi, _ in (terms[r.source], terms[r.target])):
        raise IntentError("evidence_unresolved", "endpoint_outside_evidence", r.id)
    verbs = {"cause":"cause|produce|trigger", "contains":"contain|include",
             "transform":"transform into|change into", "requires":"require|depend on",
             "transfer":"move|flow|travel|pass"}
    if r.kind in verbs:
        negated = (r"(?<!\w)" + re.escape(terms[r.source][2]) +
                   r"\s+(?:does|do|did)\s+not\s+(?:" + verbs[r.kind] +
                   r")\s+(?:the\s+)?" + re.escape(terms[r.target][2]) + r"(?!\w)")
        if any(re.search(negated, passages[p].text, re.I) for p in ids):
            raise IntentError("semantic_contradiction", "source_negates_relationship", r.id)
    for review in reviews:
        if (review.source, review.target, review.kind, set(review.passages)) == (r.source, r.target, r.kind, ids):
            return "trusted_source_review"
    # Match only explicit affirmative relations, never semantic similarity.
    for pid in r.passages:
        p = passages[pid]
        world = extract_world(p.text)
        entities = {e.id: e.label for e in world.entities}
        for rel in world.relations:
            if (len(rel.objects) == 1 and rel.kind == r.kind and
                identity(entities[rel.subject]) == identity(terms[r.source][2]) and
                identity(entities[rel.objects[0]]) == identity(terms[r.target][2])):
                return "explicit_source_grammar"
    raise IntentError("evidence_unresolved", "relationship_entailment_unverified", r.id)


def _measure(text):
    from ..engines.motion import font_config
    font = ImageFont.truetype(font_config()[0], 22)
    return max(24, font.getlength(text)+8), 28


def compile_intent(intent, source, source_id="source", *, aliases=(), reviews=(), narration_reviews=()):
    """Return a trusted storyboard, visual spec and audit. Never mutate the intent."""
    try:
        intent = SemanticVisualIntent.model_validate(intent)
    except ValidationError as exc:
        raise IntentError("mechanical", "invalid_intent_schema") from exc
    auto = [o.id for o in intent.objects if o.placement.zone == "auto"]
    attempts = []
    choices = ({oid:zone} for oid in auto for zone in ("center","right","top","bottom","left"))
    overrides = {}
    for attempt in range(3):
        try:
            board, spec, audit = _compile_intent(intent, source, source_id, aliases=aliases,
                reviews=reviews, narration_reviews=narration_reviews, overrides=overrides)
            if attempts:
                audit.insert(0, {"bounded_layout_repairs":attempts, "placements":overrides})
            return board, spec, audit
        except ValidationError as exc:
            raise IntentError("geometry", "visual_contract_rejected") from exc
        except IntentError as exc:
            if (not auto or attempt == 2 or exc.category != "geometry" or exc.code not in
                    ("objects_overlap","object_outside_safe_area","connection_crosses_object",
                     "invalid_connection_geometry")):
                exc.repairs = attempts
                raise
            attempts.append({"reason":exc.code,"location":exc.location})
            overrides = next(choices)
    raise AssertionError("Unreachable")


def _compile_intent(intent, source, source_id, *, aliases, reviews, narration_reviews, overrides):
    if intent.scope != "conceptual_illustration":
        raise IntentError("unsupported", "verified_simulation_requires_specialized_adapter")
    if intent.unresolved:
        raise IntentError("educational_incomplete", "declared_unresolved")
    if len(source) > 1200:
        raise IntentError("unsupported", "scene_source_exceeds_evidence_contract")
    passages = {p.id:p for p in passages_for(source, source_id)}
    entities = _unique(intent.entities, "entities")
    objects = _unique(intent.objects, "objects")
    relations = _unique(intent.relationships, "relationships")
    groups = _unique(intent.groups, "groups")
    if groups.keys() & objects.keys():
        raise IntentError("mechanical", "ambiguous_action_identity")
    _unique(intent.connections, "connections")
    _unique(intent.objectives, "objectives")
    terms, audit = {}, []
    approved_aliases = {(a.source_term.casefold(), a.display_label.casefold()) for a in aliases}
    for e in entities.values():
        terms[e.id] = resolve_ref(e.term, passages)
        term = terms[e.id][2]
        if e.label.casefold() != term.casefold() and (term.casefold(), e.label.casefold()) not in approved_aliases:
            raise IntentError("evidence_unresolved", "unreviewed_display_alias", e.id)
        audit.append({"entity":e.id, "span":list(terms[e.id][:2]), "source_term":term, "label":e.label})
    for r in relations.values():
        if r.source not in entities or r.target not in entities or r.source == r.target:
            raise IntentError("semantic_contradiction", "invalid_relationship_endpoints", r.id)
        audit.append({"relation":r.id, "evidence":r.passages,
                      "verification":_relation_evidence(r, terms, passages, reviews)})
    if (len(set(intent.narration_evidence)) != len(intent.narration_evidence)
            or not set(intent.narration_evidence) <= passages.keys()):
        raise IntentError("evidence_unresolved", "narration_passage_missing")
    normalize = lambda s: " ".join(s.casefold().split())
    quoted = " ".join(passages[p].text for p in intent.narration_evidence)
    if normalize(intent.narration) != normalize(quoted) and not any(
            normalize(r.text) == normalize(intent.narration) and r.passages == tuple(intent.narration_evidence)
            for r in narration_reviews):
        raise IntentError("evidence_unresolved", "narration_entailment_unverified")
    audit.append({"narration_evidence":intent.narration_evidence,
                  "verification":"exact_source_or_trusted_review"})
    for o in objects.values():
        if o.entity not in entities:
            raise IntentError("mechanical", "unknown_entity", o.id)
        if o.group and (o.group not in groups or o.id not in groups[o.group].members):
            raise IntentError("mechanical", "unknown_group", o.id)
    for g in groups.values():
        if len(set(g.members)) != len(g.members) or any(
                m not in objects or objects[m].group != g.id for m in g.members):
            raise IntentError("mechanical", "invalid_group_members", g.id)
    for objective in intent.objectives:
        if (not set(objective.passages) <= passages.keys() or not set(objective.objects) <= objects.keys()):
            raise IntentError("educational_incomplete", "objective_reference_missing", objective.id)
        if objective.requires_visual and all(objects[o].shape in ("text","math") for o in objective.objects):
            raise IntentError("educational_incomplete", "required_visual_missing", objective.id)
        if not any(terms[objects[o].entity][0] >= passages[p].start and
                   terms[objects[o].entity][1] <= passages[p].end
                   for o in objective.objects for p in objective.passages):
            raise IntentError("educational_incomplete", "objective_source_not_linked", objective.id)
        if objective.requires_motion and not any(
                (a.target in objective.objects or a.target in groups and
                 set(groups[a.target].members) & set(objective.objects)) and a.kind in (
                    "move", "scale", "transform", "reveal") for a in intent.actions):
            raise IntentError("educational_incomplete", "required_motion_missing", objective.id)
    dimensions = {}
    for o in objects.values():
        label = entities[o.entity].label
        tw, th = _measure(label)
        base = {"small":64, "medium":90, "large":120}[o.size]
        if o.shape in ("text", "math"):
            dimensions[o.id] = (tw, th)
        else:
            dimensions[o.id] = o.dimensions or (base, base if o.shape == "circle" else base*.65)
            if o.shape == "circle" and dimensions[o.id][0] != dimensions[o.id][1]:
                raise IntentError("geometry", "circle_dimensions_differ", o.id)
        if tw > 300:
            raise IntentError("geometry", "label_too_wide", o.id)
    zones = {"left":(200,230), "center":(480,230), "right":(760,230), "top":(480,100), "bottom":(480,365)}
    positions = {}
    def place(oid, stack=()):
        if oid in positions:
            return positions[oid]
        if oid in stack:
            raise IntentError("geometry", "cyclic_placement", oid)
        p = objects[oid].placement
        if oid in overrides:
            pos = zones[overrides[oid]]
        elif p.canvas:
            pos = p.canvas.resolve()
        elif p.zone:
            if p.zone != "auto":
                pos = zones[p.zone]
            else:
                w,h = dimensions[oid]
                pos = next(((x,y) for x,y in zones.values() if all(
                    abs(x-a) >= (w+dimensions[k][0])/2+24 or abs(y-b) >= (h+dimensions[k][1])/2+44
                    for k,(a,b) in positions.items())), None)
                if pos is None:
                    raise IntentError("geometry", "no_free_zone", oid)
        else:
            other = p.relative_to
            if other not in objects:
                raise IntentError("geometry", "unknown_placement_anchor", oid)
            x,y = place(other, (*stack, oid))
            w,h = dimensions[oid]
            ow,oh = dimensions[other]
            pos = ((x+(1 if p.side=="right" else -1)*(w/2+ow/2+p.gap), y)
                   if p.side in ("left","right") else
                   (x, y+(1 if p.side=="below" else -1)*(h/2+oh/2+p.gap)))
        positions[oid] = pos
        return pos
    for oid in objects:
        place(oid)
    # Resolve relative anchors against actual automatic placements.
    def destination(p, oid):
        if p.canvas:
            return p.canvas.resolve()
        if p.relative_to:
            if p.relative_to not in positions:
                raise IntentError("geometry", "unknown_placement_anchor", oid)
            x,y = positions[p.relative_to]
            w,h = dimensions[oid]
            ow,oh = dimensions[p.relative_to]
            if p.side in ("left","right"):
                return x+(1 if p.side=="right" else -1)*(w/2+ow/2+p.gap), y
            return x, y+(1 if p.side=="below" else -1)*(h/2+oh/2+p.gap)
        if p.zone == "auto":
            raise IntentError("geometry", "ambiguous_move_destination", oid)
        return zones[p.zone]
    native, actions, bindings = [], [], []
    node = lambda oid: "node_"+oid
    lab = lambda oid: "label_"+oid
    shape_square = [(-1,-1),(1,-1),(1,1),(-1,1)]
    shape_diamond = [(0,-1),(1,0),(0,1),(-1,0)]
    for o in objects.values():
        x,y = positions[o.id]
        w,h = dimensions[o.id]
        shape = "polygon" if o.shape == "diamond" else o.shape
        points, target = [], []
        if o.shape == "diamond":
            points = shape_diamond
        elif o.geometry:
            points, target = o.geometry.normalized(), o.geometry.normalized(True)
        label = entities[o.entity].label
        if shape in ("text", "math"):
            native.append(VisualObject(id=node(o.id), shape=shape, x=x, y=y, text=label, font_size=22,
                source_entity=stable_id("ent", source_id+":"+o.entity)))
        else:
            native.append(VisualObject(id=node(o.id), shape=shape, x=x, y=y, width=w, height=h,
                                       points=points, target_points=target, tone="accent", layer=3))
            if o.show_label:
                native.append(VisualObject(id=lab(o.id), shape="text", x=x, y=y+h/2+20, text=label,
                    font_size=22, layer=6, source_entity=stable_id("ent", source_id+":"+o.entity)))
        audit.append({"object":o.id, "position":[x,y], "size":[w,h], "group":o.group})
    expanded = []
    for a in intent.actions:
        if a.target in groups:
            if a.kind != "move" or not a.destination.zone or a.destination.zone == "auto":
                raise IntentError("unsupported", "group_move_needs_canvas_zone", a.target)
            members = groups[a.target].members
            cx = sum(positions[m][0] for m in members)/len(members)
            cy = sum(positions[m][1] for m in members)/len(members)
            tx,ty = zones[a.destination.zone]
            expanded.extend((a, m, (tx-cx,ty-cy)) for m in members)
        elif a.target in objects:
            expanded.append((a, a.target, None))
        else:
            raise IntentError("mechanical", "unknown_action_target", a.target)
    state_changes = set()
    for a, oid, group_delta in expanded:
        o = objects[oid]
        if a.kind in ("move","scale","transform"):
            key = (oid, a.kind)
            if key in state_changes:
                raise IntentError("unsupported", "repeated_state_change", oid)
            state_changes.add(key)
        delta = (0,0)
        if a.kind == "move":
            if group_delta is not None:
                delta = group_delta
            else:
                x,y = destination(a.destination, o.id)
                delta = (x-positions[o.id][0], y-positions[o.id][1])
            if math.hypot(*delta) < 1:
                raise IntentError("educational_incomplete", "zero_displacement", o.id)
        if a.kind == "scale" and abs(a.scale-1) < .01:
            raise IntentError("educational_incomplete", "zero_scale_change", o.id)
        if a.kind == "transform":
            idx = next(i for i,n in enumerate(native) if n.id == node(o.id))
            if o.shape in ("rectangle", "diamond") and a.target_shape:
                if o.shape == a.target_shape:
                    raise IntentError("educational_incomplete", "unchanged_shape", o.id)
                old = native[idx]
                native[idx] = VisualObject(**{**old.model_dump(), "shape":"polygon",
                    "points":shape_square if o.shape=="rectangle" else shape_diamond,
                    "target_points":shape_square if a.target_shape=="rectangle" else shape_diamond})
            elif not (o.shape in ("polygon","path") and o.geometry and o.geometry.target_vertices
                      and a.target_shape is None):
                raise IntentError("unsupported", "unsupported_transform", o.id)
            elif o.geometry.vertices == o.geometry.target_vertices:
                raise IntentError("educational_incomplete", "unchanged_shape", o.id)
        kw = dict(kind=a.kind, start=a.start, end=a.end, delta=delta, amount=a.scale or 1)
        actions.append(VisualAction(target=node(o.id), **kw))
        if o.show_label and o.shape not in ("text","math") and a.kind in ("move","scale","create","fade"):
            actions.append(VisualAction(target=lab(o.id), **kw))
        audit.append({"action":oid, "kind":a.kind, "delta":list(delta)})
    for c in intent.connections:
        r = relations.get(c.relation)
        if not r or c.source not in objects or c.target not in objects or c.source == c.target:
            raise IntentError("mechanical", "invalid_connection", c.id)
        if (objects[c.source].entity, objects[c.target].entity) != (r.source, r.target):
            raise IntentError("semantic_contradiction", "connection_entity_mismatch", c.id)
        for oid in (c.source, c.target):
            o = objects[oid]
            if o.shape not in ("circle","rectangle","diamond","polygon") or any(
                    a.target == oid and a.kind == "reveal" for a in intent.actions):
                raise IntentError("unsupported", "connection_needs_closed_outline", oid)
        wid = "wire_"+c.id
        native.append(VisualObject(id=wid, shape="path", x=480, y=230, width=2, height=2,
                                   points=[(-1,0),(1,0)], tone="muted", layer=1))
        bindings.append(ConnectionBinding(track_id="uv."+wid, source_id="uv."+node(c.source),
                                          target_id="uv."+node(c.target), directed=c.directed))
    positions_in_script = [intent.narration.casefold().find(c.phrase.casefold()) for c in intent.cues]
    if (any(p < 0 for p in positions_in_script) or
            any(intent.narration.casefold().count(c.phrase.casefold()) != 1 for c in intent.cues) or
            any(a >= b for a,b in zip(positions_in_script,positions_in_script[1:])) or
            any(a.at >= b.at for a,b in zip(intent.cues,intent.cues[1:]))):
        raise IntentError("evidence_unresolved", "narration_cue_missing_or_ambiguous")
    try:
        spec = UniversalScene(objects=native, actions=actions, camera=[CameraPose(at=0,x=480,y=240)])
        board = compile_visual(spec, intent.narration, ["con_intent"],
                               ["obj_"+o.id for o in intent.objectives], "uv.intent")
        board = board.model_copy(update={"connections":bindings,
            "anchors":[Anchor(at=c.at, phrase=c.phrase) for c in intent.cues],
            "universal_evidence":UniversalEvidence(source_text=source,
                relations=[(stable_id("rel", source_id+":"+r.id), passages[p].start, passages[p].end)
                           for r in intent.relationships for p in r.passages][:8],
                unrepresented=[(0,len(source))], unrepresented_count=1,
                object_ids=[o.id for o in native], planner="local_or_authorized_model")})
        from .cinematic import Storyboard
        board = Storyboard.model_validate(board.model_dump())
        _check_geometry(board)
    except IntentError:
        raise
    except ValueError as exc:
        raise IntentError("geometry", "visual_contract_rejected") from exc
    return board, spec, audit


def _check_geometry(board):
    """Check sampled motion and text bounds; no clipping or coordinate repair."""
    from ..engines.cinematic_state import evaluate
    from ..engines.motion import font_config
    font = ImageFont.truetype(font_config()[0], 22)
    for frame in range(1, 65):
        try:
            items = evaluate(board, frame, 66, [(0,0)])
        except ValueError as exc:
            raise IntentError("geometry", "invalid_connection_geometry") from exc
        boxes = []
        for item in items:
            if item["opacity"] < .7 or item["id"].startswith("uv.wire_"):
                continue
            x,y = item["x"],item["y"]
            if item["shape"] == "text":
                width = font.getlength(item["text"])*item["font_size"]/22
                height = 28*item["font_size"]/22
                box = (x-width/2,y-height/2,x+width/2,y+height/2)
            elif item["shape"] == "circle":
                r = item["radius"]
                box = (x-r,y-r,x+r,y+r)
            else:
                pts = item["points"]
                if not pts:
                    continue
                box = (min(p[0] for p in pts),min(p[1] for p in pts),
                       max(p[0] for p in pts),max(p[1] for p in pts))
            if box[0]<12 or box[1]<8 or box[2]>948 or box[3]>460:
                raise IntentError("geometry", "object_outside_safe_area", item["id"])
            for old_id, old in boxes:
                iw, ih = min(box[2],old[2])-max(box[0],old[0]), min(box[3],old[3])-max(box[1],old[1])
                if iw > 2 and ih > 2:
                    raise IntentError("geometry", "objects_overlap", old_id+":"+item["id"])
            boxes.append((item["id"],box))
        for binding in board.connections:
            wire = next((o for o in items if o["id"] == binding.track_id and o["opacity"] >= .7), None)
            if not wire:
                continue
            for oid, box in boxes:
                if oid in (binding.source_id, binding.target_id):
                    continue
                if any(_segment_hits(a, b, box) for a,b in zip(wire["points"], wire["points"][1:])):
                    raise IntentError("geometry", "connection_crosses_object", binding.track_id+":"+oid)


def _segment_hits(a, b, box):
    """Liang-Barsky intersection against a small padded visual bounding box."""
    left,top,right,bottom = box
    left,top,right,bottom = left-2,top-2,right+2,bottom+2
    dx,dy = b[0]-a[0], b[1]-a[1]
    lo,hi = 0.,1.
    for p,q in ((-dx,a[0]-left),(dx,right-a[0]),(-dy,a[1]-top),(dy,bottom-a[1])):
        if abs(p) < 1e-9:
            if q < 0:
                return False
        elif p < 0:
            lo = max(lo, q/p)
        else:
            hi = min(hi, q/p)
        if lo > hi:
            return False
    return True


def intent_catalog():
    return {
        "version":"1.0.0", "scope":"conceptual_illustration only; no simulation or executable code",
        "shapes":["circle","rectangle","diamond","polygon","path","text","math"],
        "actions":["create","move","scale","transform","highlight","reveal","fade"],
        "placement":"Use zones or relative placement; explicit canvas coordinates require a declared space.",
        "paths":"Declare normalized_box (-1..1) or unit_box (0..1); morph vertices must correspond.",
        "connections":"Straight lines follow closed outlines during movement and supported morphs.",
        "groups":"Flat groups support movement to a named zone; repeated state changes are unsupported.",
        "grounding":"Reference supplied passage IDs and exact terms. Display aliases require external review.",
        "relationships":"Only explicit affirmative source grammar or independent trusted review establishes source entailment.",
        "limits":{"entities":12,"objects":16,"actions":24,"source_scene_chars":1200},
    }
