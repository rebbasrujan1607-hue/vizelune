"""Source bound creative direction and trusted, subject independent E12 compilation.

Geometry is declarative. Domain renderers take precedence for verified states.
"""
import json
import re
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model
from ..ai.errors import ReferenceError
from .cinematic import CameraPose, Storyboard, path, pose, txt
from .director import MotionPlan
from .learning_profile import Method
from .universal_planner import VisualChoice
from .visual_intelligence import VisualProposal
from .semantic_visual_intent import SemanticVisualIntent

Palette = Literal["primary", "accent", "muted"]
COLORS = {"primary": "#e6ecff", "accent": "#58e2c3", "muted": "#aabbd0"}


class VisualElement(Model):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,23}$")
    source: str
    quote: str = Field(min_length=1, max_length=42)
    x: float = Field(ge=100, le=860)
    y: float = Field(ge=65, le=385)
    start_x: float = Field(ge=100, le=860)
    start_y: float = Field(ge=65, le=385)
    enter: float = Field(ge=0, le=.65)
    settle: float = Field(ge=.08, le=.9)
    tone: Palette


class VisualLink(Model):
    source: str
    target: str
    reveal_start: float = Field(ge=0, le=.9)
    reveal_end: float = Field(ge=.08, le=1)


class DirectedScene(Model):
    sources: list[str] = Field(min_length=1, max_length=10)
    method: Method
    strategy: Literal["trace", "compare", "construct"]
    elements: list[VisualElement] = Field(max_length=8)
    links: list[VisualLink] = Field(max_length=8)
    focus: Literal["balanced", "focal", "spatial"]
    motion: Literal["steady", "progressive", "pulse"]
    transition: Literal["cut", "fade"]
    bridge: str = Field(max_length=80)
    rationale: str = Field(min_length=10, max_length=240)
    universal: VisualChoice | None = None
    visual_proposal: VisualProposal | None = None
    semantic_intent: SemanticVisualIntent | None = None

    @model_validator(mode="after")
    def geometry(self):
        if self.semantic_intent:
            if (self.universal or self.visual_proposal or self.method != "relationship"
                    or self.elements or self.links or len(self.sources) != 1 or self.bridge):
                raise ValueError("Semantic intent cannot override another adapter")
            return self
        if self.visual_proposal:
            if self.universal or self.method != "relationship" or self.elements or self.links:
                raise ValueError("Visual proposal cannot override another adapter")
            return self
        if self.universal:
            if self.method not in ("statement", "sequence", "comparison", "relationship") or self.elements or self.links:
                raise ValueError("Universal choices cannot override domain visuals")
            return self
        ids = {e.id for e in self.elements}
        if len(ids) != len(self.elements):
            raise ValueError("Duplicate visual identity")
        if any(e.enter >= e.settle or re.search(r"[\n\r`|<>]", e.quote) for e in self.elements):
            raise ValueError("Invalid visual timing or markup")
        for link in self.links:
            if (link.source not in ids or link.target not in ids or link.source == link.target
                    or link.reveal_start >= link.reveal_end):
                raise ValueError("Invalid visual link")
        if self.method in ("statement", "sequence", "comparison", "relationship") and not self.elements:
            raise ValueError("A visual composition requires source elements")
        if self.method in ("logic", "formula", "code", "graph") and (self.elements or self.links):
            raise ValueError("Domain visuals must use the verified local adapter")
        return self


class LessonDirection(Model):
    scenes: list[DirectedScene] = Field(min_length=1, max_length=16)

    def validate_references(self, request):
        catalog = json.loads(next(e.text for e in request.excerpts if e.source_id == "src_catalog"))
        self.validate_sources({item["id"]: item["text"] for item in catalog}, list(item["id"] for item in catalog))

    def validate_sources(self, texts, order):
        if [sid for scene in self.scenes for sid in scene.sources] != order:
            raise ValueError("Every source must occur once in source order")
        identities = {}
        for scene in self.scenes:
            if scene.semantic_intent:
                from .semantic_visual_intent import compile_intent
                sid = scene.sources[0]
                compile_intent(scene.semantic_intent, texts[sid], sid)
            if scene.visual_proposal:
                from .visual_intelligence import compile_proposal
                if len(scene.sources) != 1:
                    raise ValueError("Visual proposal requires one source block")
                source = texts[scene.sources[0]]
                compile_proposal(scene.visual_proposal, source, source, scene.sources, ["obj_check"])
            if scene.universal:
                from .semantic_world import extract_world
                if len(scene.sources) != 1:
                    raise ValueError("Universal scenes require one source block")
                scene.universal.check(extract_world(texts[scene.sources[0]]))
            for element in scene.elements:
                if (element.source not in scene.sources or not element.quote.strip()
                        or element.quote not in texts[element.source]):
                    raise ValueError("Visual text must be an exact source excerpt")
                identity = (element.source, element.quote)
                if element.id in identities and identities[element.id] != identity:
                    raise ValueError("Persistent identity changed its source")
                identities[element.id] = identity

    def validate_single_scenes(self, texts, order):
        self.validate_sources(texts, order)
        if any(len(s.sources) != 1 for s in self.scenes):
            raise ValueError("This adapter requires one source concept per scene")

    def resolve(self, ids):
        aliases = {f"s{i}": cid for i, cid in enumerate(ids)}
        data = self.model_dump()
        for scene in data["scenes"]:
            scene["sources"] = [aliases[s] for s in scene["sources"]]
            for element in scene["elements"]:
                element["source"] = aliases[element["source"]]
        return LessonDirection.model_validate(data)


class SceneDesign(Model):
    method: Method
    strategy: Literal["trace", "compare", "construct"]
    labels: list[str] = Field(max_length=4)
    focus: Literal["balanced", "focal", "spatial"]
    motion: Literal["steady", "progressive", "pulse"]
    transition: Literal["cut", "fade"]
    rationale: str = Field(min_length=10, max_length=240)


class SceneBrief(SceneDesign):
    """Small model-facing contract; geometry is compiled locally."""
    source: str


class DirectorBrief(Model):
    scenes: list[SceneBrief] = Field(min_length=1, max_length=16)

    def validate_references(self, request):
        items = json.loads(next(e.text for e in request.excerpts if e.source_id == "src_catalog"))
        if [s.source for s in self.scenes] != [i["id"] for i in items]:
            raise ReferenceError("source_order")
        for index, (scene, item) in enumerate(zip(self.scenes, items)):
            if scene.method not in item["available_methods"]:
                raise ReferenceError("unavailable_method", index)
            domain = scene.method in ("logic", "formula", "code", "graph")
            if domain and scene.labels or not domain and not scene.labels:
                raise ReferenceError("method_labels", index)
            if any(not label.strip() or len(label) > 42 or label not in item["text"]
                   or re.search(r"[\n\r`|<>]", label) for label in scene.labels):
                raise ReferenceError("label_not_source", index)
            if scene.method == "sequence":
                positions = [item["text"].find(label) for label in scene.labels]
                if any(a >= b for a, b in zip(positions, positions[1:])):
                    raise ReferenceError("label_order", index)

    def resolve(self, items):
        scenes = []
        for i, (brief, item) in enumerate(zip(self.scenes, items, strict=True)):
            count = len(brief.labels)
            elements = []
            for j, label in enumerate(brief.labels):
                horizontal = count == 2 and (brief.focus == "spatial" or brief.method == "comparison")
                x = (260 + j*440) if horizontal else 480
                y = 220 if horizontal or count == 1 else 225 + (j-(count-1)/2)*90
                enter = .02 + j*.12 if brief.motion == "progressive" else .02
                elements.append(VisualElement(id=f"s{i}e{j}", source=item["concept_id"], quote=label,
                    x=x, y=y, start_x=x, start_y=y+12, enter=enter, settle=enter+.16,
                    tone="accent" if j == 0 else "primary"))
            scenes.append(DirectedScene(sources=[item["concept_id"]], method=brief.method,
                strategy=brief.strategy, elements=elements, links=[], focus=brief.focus, motion=brief.motion,
                transition=brief.transition, bridge="", rationale=brief.rationale))
        return LessonDirection(scenes=scenes)


class IndexedScene(Model):
    method_index: int = Field(ge=0, le=3)
    label_indices: list[int] = Field(max_length=3)
    strategy: Literal["trace", "compare", "construct"]
    focus: Literal["balanced", "focal", "spatial"]
    motion: Literal["steady", "progressive", "pulse"]
    transition: Literal["cut", "fade"]
    rationale: str = Field(min_length=10, max_length=240)


class IndexedDirectorBrief(Model):
    """Select catalog entries rather than reproduce fragile verbatim strings."""
    scenes: list[IndexedScene] = Field(min_length=1, max_length=16)

    def validate_references(self, request):
        items = json.loads(next(e.text for e in request.excerpts if e.source_id == "src_catalog"))
        self.expand(items).validate_references(request)

    def expand(self, items):
        if len(self.scenes) != len(items):
            raise ReferenceError("scene_count")
        scenes = []
        for index, (scene, item) in enumerate(zip(self.scenes, items, strict=True)):
            if scene.method_index >= len(item["available_methods"]):
                raise ReferenceError("unavailable_method", index)
            labels = item["label_options"]
            if any(i < 0 or i >= len(labels) for i in scene.label_indices):
                raise ReferenceError("label_index", index)
            if len(set(scene.label_indices)) != len(scene.label_indices):
                raise ReferenceError("duplicate_label", index)
            fields = scene.model_dump(exclude={"method_index", "label_indices"})
            scenes.append(SceneBrief(source=item["id"], method=item["available_methods"][scene.method_index],
                                     labels=[labels[i] for i in scene.label_indices], **fields))
        return DirectorBrief(scenes=scenes)

    def resolve(self, items):
        return self.expand(items).resolve(items)


class GroupedSceneBrief(SceneDesign):
    sources: list[str] = Field(min_length=1, max_length=10)


class GroupedDirectorBrief(Model):
    """Optional direction with source ordered scene boundaries."""
    scenes: list[GroupedSceneBrief] = Field(min_length=1, max_length=16)

    def validate_references(self, request):
        items = json.loads(next(e.text for e in request.excerpts if e.source_id == "src_catalog"))
        if [s for scene in self.scenes for s in scene.sources] != [i["id"] for i in items]:
            raise ValueError("Source order differs")
        by_id = {i["id"]: i for i in items}
        for scene in self.scenes:
            members = [by_id[s] for s in scene.sources]
            if any(scene.method not in i["available_methods"] for i in members):
                raise ValueError("Method is unavailable")
            domain = scene.method in ("logic", "formula", "code", "graph")
            if domain and (len(members) != 1 or scene.labels) or not domain and not scene.labels:
                raise ValueError("Grouped visual method is invalid")
            if any(not label.strip() or len(label) > 42 or re.search(r"[\n\r`|<>]", label)
                   or not any(label in i["text"] for i in members) for label in scene.labels):
                raise ValueError("Labels must be exact source excerpts")

    def resolve(self, items):
        by_id = {i["id"]: i for i in items}
        scenes = []
        for index, brief in enumerate(self.scenes):
            members = [by_id[s] for s in brief.sources]
            elements = []
            for j, label in enumerate(brief.labels):
                owner = next(i["concept_id"] for i in members if label in i["text"])
                horizontal = len(brief.labels) == 2 and (brief.focus == "spatial" or brief.method == "comparison")
                x = 260 + j*440 if horizontal else 480
                y = 220 if horizontal or len(brief.labels) == 1 else 225 + (j-(len(brief.labels)-1)/2)*90
                enter = .02 + j*.12 if brief.motion == "progressive" else .02
                elements.append(VisualElement(id=f"s{index}e{j}", source=owner, quote=label,
                    x=x, y=y, start_x=x, start_y=y+12, enter=enter, settle=enter+.16,
                    tone="accent" if j == 0 else "primary"))
            scenes.append(DirectedScene(sources=[i["concept_id"] for i in members], method=brief.method,
                strategy=brief.strategy, elements=elements, links=[], focus=brief.focus, motion=brief.motion,
                transition=brief.transition, bridge="", rationale=brief.rationale))
        return LessonDirection(scenes=scenes)


def compile_direction_scene(scene, concept_ids, objective_ids, narration):
    """Translate validated text objects and links; never interpret generated code."""
    objects = []
    vertical_sequence = (scene.method == "sequence" and len(scene.elements) > 1
                         and all(abs(e.x-scene.elements[0].x) < 1 and e.x >= 250 for e in scene.elements))
    for e in scene.elements:
        poses = [pose(0, e.start_x, e.start_y, opacity=0),
                 pose(e.enter, e.start_x, e.start_y, opacity=0) if e.enter > 0 else None,
                 pose(e.settle, e.x, e.y), pose(1, e.x, e.y)]
        poses = [p for p in poses if p is not None]
        if scene.motion == "pulse":
            poses = [*poses[:-1], pose(.95, e.x, e.y, scale=1.02), poses[-1]]
        if scene.method in ("sequence", "comparison", "relationship"):
            marker = [p.model_copy(update={"x": p.x-200, "y": p.y}) if vertical_sequence
                      else p.model_copy(update={"y": p.y-48}) for p in poses]
            from .cinematic import track
            objects.append(track(f"mark.{e.id}", "circle", marker, radius=8,
                                 stroke=COLORS[e.tone], fill="#142e37", layer=3))
        # Break long excerpts into independent lines to keep type inside the frame.
        import textwrap
        lines = textwrap.wrap(e.quote, width=24, break_long_words=True, break_on_hyphens=False) or [e.quote]
        for i, line in enumerate(lines):
            offset = (i - (len(lines)-1)/2) * 27
            shifted = [p.model_copy(update={"y": p.y + offset}) for p in poses]
            objects.append(txt(f"v.{e.id}.{i}", line, shifted, font_size=22, stroke=COLORS[e.tone], layer=5))
    if vertical_sequence:
        for i, (a, b) in enumerate(zip(scene.elements, scene.elements[1:])):
            start = max(a.settle, b.settle)
            if start >= .9:
                continue
            objects.append(path(f"sequence.{i}", [(a.x-200, a.y+9), (b.x-200, b.y-9)],
                [pose(0,0,0,reveal=0), pose(start,0,0,reveal=0),
                 pose(min(.98,start+.08),0,0,reveal=1), pose(1,0,0,reveal=1)],
                stroke="#58e2c3", stroke_width=2, layer=1))
    elements = {e.id: e for e in scene.elements}
    for i, link in enumerate(scene.links):
        a, b = elements[link.source], elements[link.target]
        # Lines are drawn after placement, between anchor points; labels sit above them.
        if link.reveal_start < max(a.settle, b.settle):
            raise ValueError("Links must follow object placement")
        poses = [pose(0, 0, 0, reveal=0), pose(link.reveal_start, 0, 0, reveal=0),
                 pose(link.reveal_end, 0, 0, reveal=1), pose(1, 0, 0, reveal=1)]
        # Endpoints use the lower edge of the text, avoiding text over the connector.
        objects.append(path(f"link.{i}", [(a.x, a.y+38), (b.x, b.y+38)], poses,
                            stroke="#58e2c3", stroke_width=2, layer=1))
    if len(objects) > 100:
        raise ValueError("Too many visual objects")
    zoom = 1.02 if scene.focus == "focal" else 1
    return Storyboard(motion=MotionPlan(kind="concept", title="Concept relationships"),
        objective="Explain the source relationships", relationships=["Source linked visual excerpts"],
        strategy=scene.strategy, continuity="concept", narration=narration,
        concept_ids=concept_ids, objective_ids=objective_ids, transition=scene.transition,
        objects=objects, camera=[CameraPose(at=0,x=480,y=240),
            CameraPose(at=.5,x=480,y=240,zoom=zoom), CameraPose(at=1,x=480,y=240)])


def automatic_scene(cid, text, profile):
    """Select complete source phrases; narration retains the full source."""
    from .creative_service import label_options
    # Explicit co-varying quantities make a more useful comparison than
    # fragmenting the title and first sentence into unrelated labels.
    change = r"[A-Za-z][A-Za-z0-9_]*\s+(?:increases|decreases|rises|falls|grows|shrinks)"
    paired = re.search(rf"\b({change})\s+(?:as|when|while)\s+({change})\b", text, re.I)
    pieces = list(paired.groups()) if paired else label_options(re.sub(r"(?m)^\s*#{1,6}\s+[^\n]*\n?", "", text))[:3]
    if not pieces:
        return None
    if paired:
        method = "relationship"
    elif re.search(r"(?i)\b(whereas|versus|compared with|unlike)\b", text) and len(pieces) >= 2:
        method = "comparison"
    elif re.search(r"(?i)\b(because|therefore|causes|leads to|as a result)\b", text) and len(pieces) >= 2:
        method = "relationship"
    elif re.search(r"(?i)\b(first|next|then|finally|each step)\b", text) and len(pieces) >= 2:
        method = "sequence"
    else:
        method = "statement"
    count = len(pieces)
    elements = []
    for i, quote in enumerate(pieces):
        y = 225 + (i - (count-1)/2)*100
        elements.append(VisualElement(id=f"item{i}", source=cid, quote=quote, x=480, y=y,
            start_x=480, start_y=y+12, enter=.03+i*.14, settle=.18+i*.14,
            tone="accent" if i == 0 else "primary"))
    return DirectedScene(sources=[cid], method=method, strategy="compare" if method == "comparison" else "construct",
        elements=elements, links=[], focus="balanced", motion="progressive", transition="fade",
        bridge="", rationale="Reveal source excerpts in order while retaining the complete narration.")


def compose_teaching_scene(scene, concept_ids, objective_ids, narration):
    """Lay out source-bound teaching objects in reusable, method-specific compositions.

    Geometry is local and bounded; diagrams express only the selected relationship
    type. Specialized verified simulations continue to use their own adapters.
    """
    import textwrap
    from .cinematic import track

    elements = scene.elements
    if not elements or len(elements) > 4:
        raise ValueError("A teaching composition requires source elements")
    n = len(elements)
    if scene.method == "statement" and n > 1:
        positions = [(490, 225 + (i-(n-1)/2)*90) for i in range(n)]
    elif scene.method == "comparison" and n == 2:
        positions = [(255, 215), (705, 215)]
    elif scene.method == "relationship" and n == 2:
        positions = [(250, 215), (710, 215)]
    elif scene.method == "sequence" or n >= 3:
        positions = [(480 + (i-(n-1)/2)*(800/n), 205) for i in range(n)]
    elif n == 2:
        positions = [(255, 215), (705, 215)]
    else:
        positions = [(480, 215)]
    objects = []
    for i, (element, (x, y)) in enumerate(zip(elements, positions)):
        start = .025 + i*.10 if scene.motion != "steady" else .025
        end = start + .18
        keys = [pose(0, x, y+10, opacity=0), pose(start, x, y+10, opacity=0),
                pose(end, x, y), pose(1, x, y)]
        color = "#58e2c3" if i == 0 else "#e6ecff"
        width = 36 if n == 1 or scene.method == "statement" else 23 if n == 2 else 17 if n == 3 else 13
        lines = textwrap.wrap(element.quote, width=width, break_long_words=False, break_on_hyphens=False)
        size = 32 if n == 1 else 26 if scene.method == "statement" else 27 if n == 2 else 23 if n == 3 else 20
        for j, line in enumerate(lines):
            offset = (j-(len(lines)-1)/2)*size*1.18
            objects.append(txt(f"v.{element.id}.{j}", line,
                [p.model_copy(update={"y": p.y+offset}) for p in keys], font_size=size, stroke=color, layer=6))
        # A progressively drawn baseline and node establish visual grouping.
        if scene.method == "statement" and n > 1:
            objects.append(track(f"node.{i}", "circle",
                [p.model_copy(update={"x": 135}) for p in keys], radius=7, stroke="#58e2c3",
                fill="#58e2c3", layer=3))
            continue
        objects.append(track(f"node.{i}", "circle",
            [p.model_copy(update={"y": 330}) for p in keys], radius=7, stroke="#58e2c3",
            fill="#58e2c3", layer=3))
        objects.append(path(f"base.{i}", [(x-min(95, 350/n), 348), (x+min(95, 350/n), 348)],
            [pose(0, 0, 0, reveal=0), pose(start, 0, 0, reveal=0),
             pose(end, 0, 0, reveal=1), pose(1, 0, 0, reveal=1)],
            stroke="#647897", stroke_width=2, layer=1))
    if n > 1 and scene.method in ("sequence", "relationship"):
        for i, ((x1, _), (x2, _)) in enumerate(zip(positions, positions[1:])):
            start = .20+(i+1)*.10 if scene.motion != "steady" else .20
            objects.append(path(f"flow.{i}", [(x1+10, 330), (x2-10, 330)],
                [pose(0, 0, 0, reveal=0), pose(start, 0, 0, reveal=0),
                 pose(start+.16, 0, 0, reveal=1), pose(1, 0, 0, reveal=1)],
                stroke="#58e2c3", stroke_width=3, layer=2))
            # A single moving point emphasizes the connection without changing
            # the underlying source labels or asserting a direction of causality.
            objects.append(track(f"flowpoint.{i}", "circle",
                [pose(0, x1+10, 330, opacity=0), pose(start, x1+10, 330, opacity=0),
                 pose(start+.03, x1+10, 330), pose(start+.16, x2-10, 330, opacity=0),
                 pose(1, x2-10, 330, opacity=0)], radius=5, fill="#58e2c3", stroke="#58e2c3", layer=4))
    return Storyboard(motion=MotionPlan(kind="concept", title="Source teaching composition"),
        objective="Explain the source relationships", relationships=["Source linked visual excerpts"],
        strategy=scene.strategy, continuity="concept", narration=narration, concept_ids=concept_ids,
        objective_ids=objective_ids, transition=scene.transition, objects=objects,
        camera=[CameraPose(at=0,x=480,y=240), CameraPose(at=1,x=480,y=240)])


def guide_authored_scene(board, directions):
    """Apply source matched direction to an existing specialized scene.

    Keep its verified geometry, logical bindings and narration. Timing changes
    are monotone and shared across objects so their relationships stay intact.
    """
    from collections import Counter
    import math

    if not directions:
        return board

    def vote(field):
        counts = Counter(getattr(d, field) for d in directions)
        return max((getattr(d, field) for d in directions), key=lambda value: counts[value])

    focus, motion, strategy = vote("focus"), vote("motion"), vote("strategy")
    amount = {"steady": 0, "progressive": .018, "pulse": -.018}[motion]

    def time(t):
        return t if t in (0, 1) else t + amount * math.sin(math.pi*t)

    objects = []
    for obj in board.objects:
        poses = [p.model_copy(update={"at": time(p.at)}) for p in obj.poses]
        # Emphasize existing signals or construction paths without changing values.
        width = obj.stroke_width
        if obj.shape == "path" and not obj.closed:
            if strategy == "trace" and obj.signal:
                width = min(16, width * 1.04)
            elif strategy == "construct" and obj.id.startswith("wire."):
                width = min(16, width * 1.03)
        objects.append(obj.model_copy(update={"poses": poses, "stroke_width": width}))
    extra_zoom = {"balanced": 0, "spatial": .003, "focal": .006}[focus]
    camera = [p.model_copy(update={"at": time(p.at), "zoom": min(1.35, p.zoom + extra_zoom)})
              for p in board.camera]
    anchors = [a.model_copy(update={"at": time(a.at)}) for a in board.anchors]
    return Storyboard.model_validate({**board.model_dump(), "objects": objects, "camera": camera,
                                      "anchors": anchors, "strategy": strategy,
                                      "transition": vote("transition")})
