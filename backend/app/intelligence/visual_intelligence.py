"""Compile bounded model proposals into the existing visual language.

The model supplies data, never code or SVG. Exact source labels and link
evidence are required. Geometry is conceptual; it is not a simulation.
"""
import math
import re
from typing import Literal

from pydantic import Field

from ..contracts.common import Model
from .cinematic import CameraPose, UniversalEvidence
from .semantic_world import stable_id
from .universal_visual import UniversalScene, VisualAction, VisualObject, compile_visual


class ProposedObject(Model):
    shape: Literal["circle", "rectangle", "diamond", "polygon", "path", "arrow", "text", "math"]
    label: str = Field(default="", max_length=40)
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    w: float = Field(ge=5, le=35)
    h: float = Field(ge=5, le=35)
    points: list[list[float]] = Field(default_factory=list, max_length=8)
    target_points: list[list[float]] = Field(default_factory=list, max_length=8)


class ProposedLink(Model):
    a: int = Field(ge=0, le=7)
    b: int = Field(ge=0, le=7)
    directed: bool = False
    evidence: str = Field(min_length=1, max_length=160)


class ProposedAction(Model):
    target: int = Field(ge=0, le=7)
    kind: Literal["create", "move", "scale", "rotate", "transform", "highlight", "fade", "reveal"]
    start: float = Field(ge=0, lt=1)
    end: float = Field(gt=0, le=1)
    dx: float = Field(default=0, ge=-30, le=30)
    dy: float = Field(default=0, ge=-30, le=30)
    amount: float = Field(default=1, ge=.5, le=2)
    degrees: float = Field(default=0, ge=-90, le=90)
    target_shape: Literal["rectangle", "diamond"] | None = None


class VisualProposal(Model):
    mode: Literal["visual", "text", "unresolved"]
    required: bool
    reason: Literal["demonstration", "text_sufficient", "missing_evidence", "unsupported"]
    objects: list[ProposedObject] = Field(default_factory=list, max_length=8)
    links: list[ProposedLink] = Field(default_factory=list, max_length=6)
    actions: list[ProposedAction] = Field(default_factory=list, max_length=12)
    anchors: list[str] = Field(default_factory=list, max_length=4)


class GenerativeDirectorBrief(Model):
    scenes: list[VisualProposal] = Field(min_length=1, max_length=8)

    @classmethod
    def provider_schema(cls):
        """Make optional defaults explicit for strict structured output."""
        def strict(node):
            if isinstance(node, list):
                return [strict(v) for v in node]
            if not isinstance(node, dict):
                return node
            result = {k: strict(v) for k, v in node.items() if k not in ("default", "title")}
            if result.get("type") == "object" and "properties" in result:
                result["required"] = list(result["properties"])
                result["additionalProperties"] = False
            return result
        return strict(cls.model_json_schema())

    def validate_references(self, request):
        import json
        items = json.loads(next(e.text for e in request.excerpts if e.source_id == "src_catalog"))
        self.check(items)

    def check(self, items):
        if len(items) != len(self.scenes):
            raise ValueError("Visual scene count differs")
        for proposal, item in zip(self.scenes, items, strict=True):
            if item["available_methods"][0] in ("logic", "formula", "code", "graph"):
                if proposal.mode != "text" or proposal.required:
                    raise ValueError("Verified adapter must retain authority")
            compile_proposal(proposal, item["text"], item["text"], [item["concept_id"]], item["objective_ids"])

    def resolve(self, items):
        from .general_direction import DirectedScene, LessonDirection
        self.check(items)
        scenes = []
        for p, item in zip(self.scenes, items, strict=True):
            method = item["available_methods"][0]
            if method in ("logic", "formula", "code", "graph"):
                scenes.append(DirectedScene(sources=[item["concept_id"]], method=method,
                    strategy="construct", elements=[], links=[], focus="balanced", motion="steady",
                    transition="cut", bridge="", rationale="Use the verified local adapter."))
            else:
                scenes.append(DirectedScene(sources=[item["concept_id"]], method="relationship",
                    strategy="construct", elements=[], links=[], focus="spatial", motion="progressive",
                    transition="fade", bridge="", rationale="Compile the source grounded visual proposal.",
                    visual_proposal=p))
        return LessonDirection(scenes=scenes)


def rejection_reason(exc):
    """Map trusted compiler errors to diagnostics without exposing source or model text."""
    reasons = {
        "Object label is not in the source": "source_label",
        "Link lacks source evidence": "link_evidence",
        "Invalid link reference": "link_reference",
        "Link objects overlap": "link_geometry",
        "Changing linked nodes would detach their connections": "moving_link",
        "Narration anchor is not in the script": "narration_anchor",
        "Universal visual preview failed layout validation": "preview_layout",
        "Visual proposal needs a demonstration reason": "proposal_reason",
    }
    return reasons.get(exc.args[0] if exc.args and isinstance(exc.args[0], str) else "", "schema_or_geometry")


def compile_proposal(proposal, source, narration, concept_ids, objective_ids):
    p = VisualProposal.model_validate(proposal)
    def canonical(value):
        if not value:
            return value
        match = re.search(re.escape(value), source, re.IGNORECASE)
        if not match:
            raise ValueError("Object label is not in the source")
        return match.group()
    p = p.model_copy(update={
        "objects": [o.model_copy(update={"label": canonical(o.label)}) for o in p.objects],
        "links": [l.model_copy(update={"evidence": canonical(l.evidence)}) for l in p.links],
    })
    if p.mode != "visual":
        if (p.objects or p.links or p.actions or p.anchors or (p.mode == "text" and p.required)
                or p.mode == "text" and p.reason != "text_sufficient"):
            raise ValueError("Invalid nonvisual proposal")
        return None
    if p.reason != "demonstration":
        raise ValueError("Visual proposal needs a demonstration reason")
    if not 1 <= len(p.objects) <= 8:
        raise ValueError("Visual objects are required")
    if not any(o.label for o in p.objects) or not any(
            o.shape in ("circle", "rectangle", "diamond", "polygon", "path", "arrow") for o in p.objects):
        raise ValueError("Required visual needs source-linked graphics")
    if p.required and len({o.label for o in p.objects if o.label}) < 2 and not any(
            a.kind in ("move", "transform", "rotate", "scale", "reveal") for a in p.actions):
        raise ValueError("Required visual needs a relationship or transformation")
    objects, actions, centers, spans = [], [], [], []
    diamond = [(0,-1),(1,0),(0,1),(-1,0)]
    square = [(-1,-1),(1,-1),(1,1),(-1,1)]
    objects.append(VisualObject(id="scope", shape="text", x=480, y=24,
        text="Conceptual view · source claims", font_size=16, tone="muted", layer=7))
    for i, o in enumerate(p.objects):
        if o.label and (o.label not in source or not o.label.strip()):
            raise ValueError("Object label is not in the source")
        if o.shape in ("text", "math") and not o.label:
            raise ValueError("Text needs a source label")
        x, y = 100+760*o.x/100, 70+320*o.y/100
        w, h = 8+4*o.w, 8+3*o.h
        shape = "polygon" if o.shape == "diamond" else o.shape
        vector = shape in ("polygon", "path", "arrow")
        if (o.points or o.target_points) and not vector:
            raise ValueError("Only vector objects accept points")
        if vector and o.shape != "diamond" and len(o.points) < 2:
            raise ValueError("Vector objects require points")
        if shape == "circle":
            w = h = min(w, h)
        centers.append((x, y, w, h))
        if shape not in ("text", "math"):
            kw = ({"points": diamond} if o.shape == "diamond" else
                  {"points": o.points, "target_points": o.target_points} if vector else {})
            objects.append(VisualObject(id=f"node_{i}", shape=shape, x=x, y=y, width=w, height=h,
                tone="accent", layer=2, **kw))
        if o.label:
            ly = y if shape in ("text", "math") else y+h/2+20
            if ly > 450:
                raise ValueError("Object label exceeds safe area")
            objects.append(VisualObject(id=f"label_{i}", shape="math" if o.shape == "math" else "text", x=x, y=ly, text=o.label,
                font_size=20, tone="primary", layer=6, source_entity=stable_id("ent", o.label.casefold())))
        elif shape in ("text", "math"):
            raise ValueError("Missing label")
    for i, link in enumerate(p.links):
        if link.a == link.b or max(link.a, link.b) >= len(p.objects):
            raise ValueError("Invalid link reference")
        if link.evidence not in source or any(not p.objects[n].label or
            p.objects[n].label not in link.evidence for n in (link.a, link.b)):
            raise ValueError("Link lacks source evidence")
        ax, ay, aw, ah = centers[link.a]
        bx, by, bw, bh = centers[link.b]
        dist = math.hypot(bx-ax, by-ay)
        if dist < max(aw, ah, bw, bh)/2+20:
            raise ValueError("Link objects overlap")
        ux, uy = (bx-ax)/dist, (by-ay)/dist
        ra, rb = min(aw,ah)/2+4, min(bw,bh)/2+4
        x1,y1,x2,y2 = ax+ux*ra, ay+uy*ra, bx-ux*rb, by-uy*rb
        x,y,w,h = (x1+x2)/2,(y1+y2)/2,max(2,abs(x2-x1)),max(2,abs(y2-y1))
        normalized = lambda v: max(-1., min(1., v))
        objects.append(VisualObject(id=f"edge_{i}", shape="arrow" if link.directed else "path",
            x=x, y=y, width=w, height=h, points=[(normalized((x1-x)*2/w),normalized((y1-y)*2/h)),
                                              (normalized((x2-x)*2/w),normalized((y2-y)*2/h))],
            tone="muted", layer=1))
        actions.append(VisualAction(target=f"edge_{i}", kind="connect", start=.18, end=.45))
        at = source.index(link.evidence)
        spans.append((stable_id("rel", f"link:{at}:{i}"), at, at+len(link.evidence)))
    for a in p.actions:
        if a.target >= len(p.objects):
            raise ValueError("Invalid action reference")
        o = p.objects[a.target]
        if a.kind in ("move", "scale", "rotate", "transform") and any(a.target in (link.a, link.b) for link in p.links):
            raise ValueError("Changing linked nodes would detach their connections")
        if a.kind == "rotate" and o.shape in ("text", "math", "circle"):
            raise ValueError("Rotation is unsupported for this object")
        target = f"node_{a.target}" if o.shape not in ("text", "math") else f"label_{a.target}"
        if a.kind == "transform":
            if o.shape == "polygon" and o.target_points:
                pass  # The trusted visual validator checks matching normalized vertices.
            elif o.shape not in ("rectangle", "diamond") or not a.target_shape:
                raise ValueError("Transform needs a supported shape")
            else:
                idx = next(j for j,v in enumerate(objects) if v.id == target)
                old = objects[idx]
                points = square if o.shape == "rectangle" else diamond
                objects[idx] = old.model_copy(update={"shape":"polygon", "points":points,
                    "target_points": square if a.target_shape == "rectangle" else diamond})
        if a.kind == "reveal" and o.shape not in ("rectangle", "diamond"):
            raise ValueError("Reveal needs a vector shape")
        actions.append(VisualAction(target=target, kind=a.kind, start=a.start, end=a.end,
            delta=(a.dx*7.6,a.dy*3.2), amount=a.amount, degrees=a.degrees))
        # Labels follow movement and size changes with the same timing.
        if o.label and o.shape not in ("text", "math") and a.kind in ("move", "scale", "fade", "create"):
            actions.append(VisualAction(target=f"label_{a.target}", kind=a.kind, start=a.start, end=a.end,
                delta=(a.dx*7.6,a.dy*3.2), amount=a.amount, degrees=a.degrees))
    spec = UniversalScene(objects=objects, actions=actions, anchors=p.anchors,
        camera=[CameraPose(at=0,x=480,y=240), CameraPose(at=1,x=480,y=240)])
    board = compile_visual(spec, narration, concept_ids, objective_ids, "uv.model")
    # Source-linked geometry is not proof that any entire objective was taught.
    # Retain the whole source as unverified rather than implying full coverage.
    evidence = UniversalEvidence(source_text=source, relations=spans[:8], unrepresented=[(0, len(source))],
        unrepresented_count=1, object_ids=[o.id for o in objects], planner="local_or_authorized_model")
    return board.model_copy(update={"universal_evidence": evidence}), spec
