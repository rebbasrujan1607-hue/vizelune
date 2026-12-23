"""Universal Visual Scene Language 1.0.0.

The language is data only. Coordinates are on the existing 960×540 canvas;
groups use local coordinates and actions compile to trusted E12 object tracks.
No SVG markup, file paths, scripts or executable expressions are accepted.
"""
import math
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model
from .cinematic import CameraPose, Storyboard, interpolate, pose, track
from .director import MotionPlan

VisualId = str
Shape = Literal["group", "point", "circle", "rectangle", "polygon", "path", "arrow", "text", "math"]
Tone = Literal["primary", "accent", "muted", "warm"]
PALETTE = {"primary": "#c7bbff", "accent": "#58e2c3", "muted": "#aabbd0", "warm": "#ffbd82"}
ActionKind = Literal["create", "remove", "move", "rotate", "scale", "transform", "fade",
                     "highlight", "connect", "disconnect", "duplicate", "rearrange",
                     "fill", "drain", "color", "state", "reveal"]


class VisualObject(Model):
    id: VisualId = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    shape: Shape
    parent: VisualId | None = None
    copy_of: VisualId | None = None
    x: float = Field(ge=-960, le=960)
    y: float = Field(ge=-540, le=540)
    width: float = Field(default=40, ge=2, le=900)
    height: float = Field(default=40, ge=2, le=420)
    points: list[tuple[float, float]] = Field(default_factory=list, max_length=80)
    target_points: list[tuple[float, float]] = Field(default_factory=list, max_length=80)
    text: str = Field(default="", max_length=80)
    font_size: float = Field(default=24, ge=14, le=64)
    tone: Tone = "primary"
    alternate_tone: Tone = "accent"
    filled: bool = False
    layer: int = Field(default=3, ge=0, le=8)
    source_entity: str | None = Field(default=None, pattern=r"^ent_[a-f0-9]{16}$")

    @model_validator(mode="after")
    def geometry(self):
        if any(not math.isfinite(n) or abs(n) > 1 for p in [*self.points, *self.target_points] for n in p):
            raise ValueError("Path coordinates must be normalized")
        if self.shape in ("path", "polygon", "arrow") and len(self.points) < 2:
            raise ValueError("A vector path needs points")
        if self.target_points and len(self.target_points) != len(self.points):
            raise ValueError("Morph paths require corresponding vertices")
        if self.shape in ("text", "math") and not self.text.strip():
            raise ValueError("Text requires a label")
        if self.shape not in ("text", "math") and self.text:
            raise ValueError("Only text objects accept labels")
        if self.shape in ("circle", "point") and self.width != self.height:
            raise ValueError("Circle dimensions must match")
        if self.shape in ("circle", "point") and self.width > 240:
            raise ValueError("Circle exceeds the renderer radius limit")
        return self


class VisualAction(Model):
    target: VisualId
    kind: ActionKind
    start: float = Field(ge=0, lt=1)
    end: float = Field(gt=0, le=1)
    delta: tuple[float, float] = (0, 0)
    amount: float = Field(default=1, ge=.05, le=4)
    degrees: float = Field(default=0, ge=-180, le=180)
    state: bool = True

    @model_validator(mode="after")
    def bounds(self):
        if self.end <= self.start or any(not math.isfinite(n) or abs(n) > 960 for n in self.delta):
            raise ValueError("Invalid action interval or displacement")
        return self


class UniversalScene(Model):
    version: Literal["1.0.0"] = "1.0.0"
    objects: list[VisualObject] = Field(min_length=1, max_length=60)
    actions: list[VisualAction] = Field(default_factory=list, max_length=80)
    camera: list[CameraPose] = Field(min_length=1, max_length=8)
    anchors: list[str] = Field(default_factory=list, max_length=8)
    transition: Literal["cut", "fade"] = "fade"

    @model_validator(mode="after")
    def references(self):
        by_id = {o.id: o for o in self.objects}
        if len(by_id) != len(self.objects):
            raise ValueError("Duplicate visual identity")
        for obj in self.objects:
            seen, parent = {obj.id}, obj.parent
            while parent:
                if parent in seen or parent not in by_id or by_id[parent].shape != "group" or len(seen) > 4:
                    raise ValueError("Invalid or cyclic visual group")
                seen.add(parent)
                parent = by_id[parent].parent
            if obj.copy_of and (obj.copy_of not in by_id or obj.copy_of == obj.id or
                                by_id[obj.copy_of].shape == "group" or by_id[obj.copy_of].copy_of):
                raise ValueError("Invalid duplicate reference")
        intervals = {}
        for action in sorted(self.actions, key=lambda a: a.start):
            if action.target not in by_id:
                raise ValueError("Unknown action target")
            if action.start < intervals.get(action.target, 0):
                raise ValueError("Overlapping actions on one object")
            intervals[action.target] = action.end
            obj = by_id[action.target]
            if action.kind == "transform" and not obj.target_points:
                raise ValueError("Transform requires a target path")
            if action.kind in ("fill", "drain") and obj.shape not in ("rectangle", "polygon"):
                raise ValueError("Fill and drain require a closed polygon")
            if action.kind in ("connect", "disconnect", "reveal") and obj.shape not in ("path", "arrow", "polygon", "rectangle"):
                raise ValueError("Reveal requires a vector path")
            if action.kind == "duplicate" and not obj.copy_of:
                raise ValueError("Duplicate needs a source object")
            if obj.copy_of and by_id[obj.copy_of].shape != obj.shape:
                raise ValueError("Duplicate shape differs from its source")
        if any(a.at >= b.at for a, b in zip(self.camera, self.camera[1:])):
            raise ValueError("Camera keyframes must be ordered")
        return self


def geometry(obj):
    """Return a trusted normalized path and closure flag."""
    if obj.shape == "rectangle":
        return [(-1,-1),(1,-1),(1,1),(-1,1)], True
    if obj.shape in ("polygon", "path", "arrow"):
        pts = obj.points
        if obj.shape == "arrow":
            a, b = pts[-2:]
            angle = math.atan2((b[1]-a[1])*obj.height, (b[0]-a[0])*obj.width)
            def head(t):
                return (b[0]-28*math.cos(t)/obj.width, b[1]-28*math.sin(t)/obj.height)
            pts = [*pts, head(angle-.5), b, head(angle+.5)]
        return pts, obj.shape == "polygon"
    return [], False


def compile_visual(spec, narration, concept_ids, objective_ids, continuity):
    """Flatten groups and compile bounded actions to existing cinematic tracks."""
    spec = UniversalScene.model_validate(spec)
    if any(a.casefold() not in narration.casefold() for a in spec.anchors):
        raise ValueError("Narration anchor is not in the script")
    by_id = {o.id:o for o in spec.objects}
    actions = {o.id: sorted((a for a in spec.actions if a.target == o.id), key=lambda a:a.start)
               for o in spec.objects}

    def state(obj, at):
        s = dict(x=obj.x, y=obj.y, scale=1., rotation=0., opacity=1., reveal=1.,
                 morph=0., stretch_x=1., stretch_y=1., tint=0.)
        aa = actions[obj.id]
        if aa:
            first = aa[0].kind
            if first in ("create", "duplicate", "fade"):
                s["opacity"] = 0 if first != "fade" or aa[0].state else 1
            if first in ("connect", "reveal"):
                s["reveal"] = 0
            if first == "fill":
                s["stretch_y"] = .05
                s["y"] += obj.height*.95/2
        for a in aa:
            if at < a.start:
                break
            t = min(1., (at-a.start)/(a.end-a.start))
            t = t*t*t*(t*(t*6-15)+10)
            if a.kind in ("create", "duplicate", "fade", "remove"):
                end = 0 if a.kind == "remove" or a.kind == "fade" and not a.state else 1
                s["opacity"] += (end-s["opacity"])*t
            elif a.kind in ("move", "rearrange"):
                s["x"] += a.delta[0]*t
                s["y"] += a.delta[1]*t
            elif a.kind == "rotate":
                s["rotation"] += a.degrees*t
            elif a.kind == "scale":
                s["scale"] *= 1+(a.amount-1)*t
            elif a.kind == "highlight":
                s["scale"] *= 1+.08*math.sin(math.pi*t)
            elif a.kind == "transform":
                s["morph"] = t
            elif a.kind in ("connect", "reveal", "disconnect"):
                s["reveal"] += ((0 if a.kind == "disconnect" else 1)-s["reveal"])*t
            elif a.kind in ("fill", "drain"):
                target = 1 if a.kind == "fill" else .05
                new = s["stretch_y"]+(target-s["stretch_y"])*t
                s["y"] += obj.height*(s["stretch_y"]-new)/2
                s["stretch_y"] = new
            elif a.kind in ("color", "state"):
                s["tint"] += ((1 if a.state else 0)-s["tint"])*t
        return s

    def world_state(obj, at):
        s = state(obj, at)
        parent = obj.parent
        while parent:
            p = state(by_id[parent], at)
            r = math.radians(p["rotation"])
            x, y = s["x"]*p["scale"], s["y"]*p["scale"]
            s["x"], s["y"] = p["x"]+x*math.cos(r)-y*math.sin(r), p["y"]+x*math.sin(r)+y*math.cos(r)
            s["scale"] *= p["scale"]
            s["rotation"] += p["rotation"]
            s["opacity"] *= p["opacity"]
            parent = by_id[parent].parent
        return s

    tracks = []
    for obj in spec.objects:
        if obj.shape == "group":
            continue
        if obj.copy_of:
            original = by_id[obj.copy_of]
            obj = obj.model_copy(update={k:getattr(original, k) for k in
                ("width", "height", "points", "target_points", "text", "font_size", "tone", "filled")})
        chain, cur = [], obj
        while cur:
            chain.extend(actions[cur.id])
            cur = by_id.get(cur.parent)
        times = {0., 1., *(a.start for a in chain), *(a.end for a in chain)}
        times.update((a.start+a.end)/2 for a in chain if a.kind in ("highlight", "rotate"))
        if len(times) > 16:
            raise ValueError("Visual animation exceeds the keyframe budget")
        poses = [pose(t, **world_state(obj, t)) for t in sorted(times)]
        shape = "text" if obj.shape in ("text", "math") else "circle" if obj.shape in ("circle", "point") else "path"
        kw = dict(stroke=PALETTE[obj.tone], alternate_stroke=PALETTE[obj.alternate_tone], layer=obj.layer)
        if shape == "text":
            kw.update(text=obj.text, font_size=obj.font_size)
        elif shape == "circle":
            kw.update(radius=obj.width/2, fill=PALETTE[obj.tone] if obj.filled or obj.shape == "point" else None,
                      alternate_fill=PALETTE[obj.alternate_tone])
        else:
            pts, closed = geometry(obj)
            scale = lambda points: [(x*obj.width/2, y*obj.height/2) for x,y in points]
            kw.update(points=scale(pts), closed=closed, fill=PALETTE[obj.tone] if obj.filled else None,
                      alternate_fill=PALETTE[obj.alternate_tone])
            if obj.target_points:
                if obj.shape == "arrow":
                    raise ValueError("Arrow morph is unsupported")
                kw["target"] = scale(obj.target_points)
        ident = (f"v.{obj.source_entity}.{obj.id.rsplit('_', 1)[-1]}"
                 if obj.source_entity and shape == "text" else "uv." + obj.id)
        tracks.append(track(ident, shape, poses, **kw))
    if not tracks or len(tracks) > 100:
        raise ValueError("Invalid compiled object count")
    from .cinematic import Anchor
    anchors = [Anchor(at=(i+1)/(len(spec.anchors)+1), phrase=p) for i,p in enumerate(spec.anchors)]
    return Storyboard(motion=MotionPlan(kind="concept", title="Universal visual composition"),
        objective="Explain source relationships using visual objects",
        relationships=["Source asserted relationships; conceptual illustration only"], strategy="construct",
        continuity=continuity, narration=narration, concept_ids=concept_ids, objective_ids=objective_ids,
        transition=spec.transition, objects=tracks, camera=spec.camera, anchors=anchors)
