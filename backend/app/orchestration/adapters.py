"""Explicit adapters for Phase 4 functions. Arguments never select code or executables."""
from typing import Any, Literal

from pydantic import Field

from ..contracts.common import Model
from ..contracts.concepts import ConceptSpec
from ..contracts.timelines import TimelineSpec
from ..engines import inputs, media, quality, technical, visual
from ..intelligence.director import MotionPlan
from ..intelligence.cinematic import Storyboard
from .registry import MODEL


class Empty(Model):
    pass


class Extract(Model):
    ocr_scans: bool = False


class Knowledge(Model):
    concepts: list[ConceptSpec] = Field(max_length=200)
    blocks: list[dict] = Field(max_length=1000)
    query: str = Field(default="", max_length=1000)


class Logic(Model):
    gate: Literal["and", "or", "nand", "nor", "xor", "xnor", "not"] = "xor"
    bits: int = Field(default=3, ge=1, le=8, strict=True)
    ticks: int = Field(default=8, ge=1, le=256, strict=True)
    ripple: bool = False


class Math(Model):
    tree: list
    operation: Literal["simplify", "differentiate", "integrate", "solve", "evaluate", "sample"]
    value: int | list | None = None


class Diagram(Model):
    nodes: dict[str, str] = Field(min_length=1, max_length=100)
    edges: list[tuple[str, str, str]] = Field(max_length=200)


class Graph(Model):
    points: list[tuple[float, float]] = Field(min_length=2, max_length=1000)
    x_label: str
    y_label: str


class ImageInput(Model):
    source_id: str
    size: tuple[int, int] | None = None
    crop: tuple[int, int, int, int] | None = None
    format: Literal["png", "jpeg", "webp"] = "png"


class Screen(Model):
    heading: str
    text: str
    code: str = ""
    language: str = "text"
    lines: list[int] = Field(default_factory=list)
    math: str = ""
    table: list[list[str | int | float]] = Field(default_factory=list)


class Layer(Model):
    kind: Literal["box", "text", "signal", "graph", "code", "formula"]
    x: float = Field(ge=0, le=640)
    y: float = Field(ge=0, le=360)
    start_us: int = Field(ge=0)
    end_us: int = Field(gt=0)
    text: str | None = Field(default=None, max_length=60)
    toX: float | None = Field(default=None, ge=0, le=640)
    toY: float | None = Field(default=None, ge=0, le=360)
    highlight: bool | None = None
    fade: bool | None = None
    points: list[tuple[float, float]] | None = None
    toPoints: list[tuple[float, float]] | None = None


class Cue(Model):
    start_us: int = Field(ge=0)
    end_us: int = Field(gt=0)
    text: str = Field(max_length=100)


class Animation(Model):
    layers: list[Layer] = Field(min_length=1, max_length=100)
    duration_us: int = Field(gt=0, le=30_000_000)
    fps: int = Field(default=24, ge=12, le=30)
    motion_plan: MotionPlan | None = None
    storyboard: Storyboard | None = None


class Subtitles(Model):
    duration_us: int = Field(gt=0)
    max_chars: int = Field(default=68, ge=12, le=80)
    token_timing: list[dict] | None = Field(default=None, max_length=2000)


class Sync(Model):
    timeline: TimelineSpec
    audio_key: str | None = None
    cues: list[Cue] = Field(default_factory=list, max_length=100)
    fps: int = Field(default=24, ge=12, le=30)
    marker: tuple[str, int, int, int] | None = None


class Composition(Animation):
    timeline: TimelineSpec
    cues: list[Cue] = Field(default_factory=list, max_length=100)
    audio_key: str | None = None
    diagram_key: str | None = None
    diagram_data: dict | None = None
    renderer: Literal["remotion", "ffmpeg"] = "remotion"
    image_key: str | None = None
    structured_visual: dict | None = None


class Checks(Model):
    checks: list[tuple[str, Any, Any]] = Field(min_length=1, max_length=100)
    category: str


ARGUMENTS = {
    "source_inventory": Extract, "knowledge_index": Knowledge, "code_analysis": Empty, "code_trace": Empty,
    "simulation_specification": Logic, "math_calculation": Math, "animation_specification": Animation,
    "mind_map_specification": Diagram, "diagram_specification": Diagram, "graph_specification": Graph,
    "source_asset_specification": ImageInput, "screen_content": Screen, "narration_specification": Empty,
    "subtitle_specification": Subtitles, "composition_specification": Composition,
    "timeline_specification": Sync, "validation_report": Checks, "render_manifest": Composition,
}


def invoke(request, context, arguments):
    cap = request.capability
    args = ARGUMENTS[cap].model_validate(arguments)
    kw = args.model_dump(exclude_none=True)
    if cap == "source_inventory":
        return inputs.multimodal(request, context, **kw)
    if cap == "knowledge_index":
        return inputs.knowledge(request, context, args.concepts, args.blocks, args.query)
    if cap == "code_analysis":
        return technical.code_analysis(request, context)
    if cap == "code_trace":
        return technical.code_trace(request, context)
    if cap == "simulation_specification":
        return technical.simulation(request, context, **kw)
    if cap == "math_calculation":
        return technical.mathematics(request, context, args.tree, args.operation, args.value)
    if cap == "animation_specification":
        return media.animation(request, context, [x.model_dump(exclude_none=True) for x in args.layers],
                               args.duration_us, args.fps, args.motion_plan, args.storyboard)
    if cap in ("mind_map_specification", "diagram_specification"):
        fn = visual.mind_map if cap == "mind_map_specification" else visual.diagram
        return fn(request, context, args.nodes, args.edges)
    if cap == "graph_specification":
        return visual.graph(request, context, **kw)
    if cap == "source_asset_specification":
        return inputs.source_asset(request, context, **kw)
    if cap == "screen_content":
        return visual.screen(request, context, **kw)
    if cap == "narration_specification":
        return media.voiceover(request, context, MODEL)
    if cap == "subtitle_specification":
        return media.subtitles(request, context, **kw)
    if cap == "validation_report":
        return quality.validate(request, context, args.checks, args.category)
    if cap == "timeline_specification":
        return media.synchronization(request, context, args.timeline, args.audio_key,
                                     [x.model_dump() for x in args.cues], args.fps, args.marker)
    if cap in ("composition_specification", "render_manifest"):
        fn = media.composition if cap == "composition_specification" else media.render
        options = {"renderer": args.renderer, "image_key": args.image_key,
                   "diagram_data": args.diagram_data, "structured_visual": args.structured_visual,
                   "motion_plan": args.motion_plan, "storyboard": args.storyboard} if cap == "render_manifest" else {}
        return fn(request, context, args.timeline, [x.model_dump(exclude_none=True) for x in args.layers],
                  [x.model_dump() for x in args.cues], args.duration_us, audio_key=args.audio_key,
                  fps=args.fps, diagram_key=args.diagram_key, **options)
    raise ValueError("Unregistered adapter")
