"""Timing data and exact unit conversions; no media synchronization engine."""
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .common import (
    AnchorId, AssetId, Contract, EventId, Model, Offset, PlanId, SafeInt, SceneId, TimelineId,
    TrackId, Text,
)


class AbsoluteTime(Model):
    kind: Literal["absolute"]
    time_us: SafeInt


class RelativeTime(Model):
    kind: Literal["relative"]
    anchor_id: AnchorId
    offset_us: Offset


TimeRef = Annotated[AbsoluteTime | RelativeTime, Field(discriminator="kind")]
TrackKind = Literal["visual", "narration", "subtitle", "animation", "simulation", "code_highlight", "on_screen_text"]


class EventContent(Model):
    kind: TrackKind
    description: Text
    text: Text | None = None


class TimelineEvent(Model):
    event_id: EventId
    scene_id: SceneId
    content: EventContent
    asset_id: AssetId | None = None
    start: TimeRef | None = None
    end: TimeRef | None = None
    dependency_ids: list[EventId] = Field(default_factory=list)


class Track(Model):
    track_id: TrackId
    kind: TrackKind
    events: list[TimelineEvent] = Field(default_factory=list)

    @model_validator(mode="after")
    def matching_events(self):
        if any(event.content.kind != self.kind for event in self.events):
            raise ValueError("event content must match track kind")
        return self


class Anchor(Model):
    anchor_id: AnchorId
    position: TimeRef | None = None


class SceneBound(Model):
    scene_id: SceneId
    start_us: SafeInt
    end_us: SafeInt

    @model_validator(mode="after")
    def ordered(self):
        if self.end_us <= self.start_us:
            raise ValueError("scene bounds must be nonempty")
        return self


class Transition(Model):
    from_scene_id: SceneId
    to_scene_id: SceneId
    kind: Literal["cut", "fade", "other"]
    duration_us: SafeInt | None = None


class TimelineSpec(Contract):
    timeline_id: TimelineId
    scene_plan_id: PlanId
    state: Literal["planned", "resolved", "measured"]
    tracks: list[Track] = Field(default_factory=list)
    anchors: list[Anchor] = Field(default_factory=list)
    transitions: list[Transition] = Field(default_factory=list)
    scene_bounds: list[SceneBound] = Field(default_factory=list)
    measurement_asset_ids: list[AssetId] = Field(default_factory=list)

    @model_validator(mode="after")
    def timing_consistency(self):
        def unique(items, field):
            result = {}
            for item in items:
                key = getattr(item, field)
                if key in result:
                    raise ValueError(f"duplicate {field}: {key}")
                result[key] = item
            return result

        unique(self.tracks, "track_id")
        anchors = unique(self.anchors, "anchor_id")
        events = unique([e for track in self.tracks for e in track.events], "event_id")
        bounds = unique(self.scene_bounds, "scene_id")

        def resolve(ref, visiting=frozenset()):
            if ref is None:
                if self.state != "planned":
                    raise ValueError("resolved timelines require all event positions")
                return None
            if ref.kind == "absolute":
                return ref.time_us
            if ref.anchor_id not in anchors:
                raise ValueError("unknown timing anchor")
            if ref.anchor_id in visiting:
                raise ValueError("timing anchor cycle")
            value = resolve(anchors[ref.anchor_id].position, visiting | {ref.anchor_id})
            if value is None:
                return None
            value += ref.offset_us
            if not 0 <= value <= 9_007_199_254_740_991:
                raise ValueError("resolved position outside safe integer range")
            return value

        for anchor in self.anchors:
            resolve(anchor.position, frozenset({anchor.anchor_id}))
        positions = {}
        for event in events.values():
            start, end = resolve(event.start), resolve(event.end)
            if start is not None and end is not None and end <= start:
                raise ValueError("event must have positive duration")
            bound = bounds.get(event.scene_id)
            if bound and any(position is not None and not bound.start_us <= position <= bound.end_us
                             for position in (start, end)):
                raise ValueError("event exceeds scene bounds")
            positions[event.event_id] = (start, end)

        visiting, visited = set(), set()

        def visit(key):
            if key in visiting:
                raise ValueError("event dependency cycle")
            if key in visited:
                return
            visiting.add(key)
            for dep in events[key].dependency_ids:
                if dep not in events:
                    raise ValueError("unknown event dependency")
                visit(dep)
                end, start = positions[dep][1], positions[key][0]
                if end is not None and start is not None and start < end:
                    raise ValueError("event starts before its dependency ends")
            visiting.remove(key)
            visited.add(key)

        for key in events:
            visit(key)
        if self.state == "measured" and not self.measurement_asset_ids:
            raise ValueError("measured timeline requires measurement assets")
        if self.state != "measured" and self.measurement_asset_ids:
            raise ValueError("measurement assets belong to measured timelines")
        return self


def _round_fraction(value: Fraction, rounding: Literal["floor", "ceil", "nearest"]) -> int:
    if rounding == "floor":
        return value.numerator // value.denominator
    if rounding == "ceil":
        return -(-value.numerator // value.denominator)
    if rounding == "nearest":
        return round(value)
    raise ValueError("unknown rounding mode")


def units_to_us(count: int, rate_numerator: int, rate_denominator: int = 1,
                rounding: Literal["floor", "ceil", "nearest"] = "nearest") -> int:
    """Convert frame/sample positions at a rational rate; nearest ties to even."""
    if count < 0 or rate_numerator <= 0 or rate_denominator <= 0:
        raise ValueError("count must be nonnegative and rate positive")
    return _round_fraction(Fraction(count * 1_000_000 * rate_denominator, rate_numerator), rounding)


def us_to_units(time_us: int, rate_numerator: int, rate_denominator: int = 1,
                rounding: Literal["floor", "ceil", "nearest"] = "nearest") -> int:
    """Convert nonnegative time to frames/samples; nearest uses ties to even."""
    if time_us < 0 or rate_numerator <= 0 or rate_denominator <= 0:
        raise ValueError("time must be nonnegative and rate positive")
    value = Fraction(time_us * rate_numerator, 1_000_000 * rate_denominator)
    return _round_fraction(value, rounding)
