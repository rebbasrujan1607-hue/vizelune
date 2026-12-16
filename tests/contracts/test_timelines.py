from copy import deepcopy

import pytest
from pydantic import ValidationError

from backend.app.contracts.timelines import TimelineSpec, units_to_us, us_to_units


def test_exact_rational_conversion_and_rounding():
    assert units_to_us(30, 30000, 1001) == 1_001_000
    assert units_to_us(48_000, 48_000) == 1_000_000
    assert units_to_us(1, 30, rounding="floor") == 33_333
    assert units_to_us(1, 30, rounding="ceil") == 33_334
    assert us_to_units(500_000, 1, rounding="nearest") == 0
    assert us_to_units(1_500_000, 1, rounding="nearest") == 2
    assert us_to_units(500_000, 1, rounding="floor") == 0
    assert us_to_units(500_000, 1, rounding="ceil") == 1
    with pytest.raises(ValueError):
        units_to_us(1, 0)
    with pytest.raises(ValueError):
        us_to_units(-1, 30)


@pytest.mark.parametrize("problem", ["unknown_anchor", "cycle", "negative", "reverse", "bounds", "dependency", "track", "measured"])
def test_invalid_timeline_relationships(example_data, problem):
    timeline = deepcopy(example_data["timelines"][0])
    event = timeline["tracks"][0]["events"][0]
    if problem == "unknown_anchor":
        event["start"] = {"kind": "relative", "anchor_id": "anchor_missing", "offset_us": 0}
    elif problem == "cycle":
        timeline["anchors"][0]["position"] = {"kind": "relative", "anchor_id": timeline["anchors"][0]["anchor_id"], "offset_us": 0}
    elif problem == "negative":
        event["start"] = {"kind": "relative", "anchor_id": timeline["anchors"][0]["anchor_id"], "offset_us": -1}
    elif problem == "reverse":
        event["end"] = {"kind": "absolute", "time_us": 0}
    elif problem == "bounds":
        event["end"] = {"kind": "absolute", "time_us": 3_000_001}
    elif problem == "dependency":
        event["dependency_ids"] = [event["event_id"]]
    elif problem == "track":
        event["content"]["kind"] = "subtitle"
    else:
        timeline["state"] = "measured"
    with pytest.raises(ValidationError):
        TimelineSpec.model_validate(timeline)


def test_planned_anchor_can_be_unresolved_but_resolved_cannot(example_data):
    timeline = example_data["timelines"][0]
    timeline["anchors"][0]["position"] = None
    with pytest.raises(ValidationError):
        TimelineSpec.model_validate(timeline)
    timeline["state"] = "planned"
    assert TimelineSpec.model_validate(timeline).state == "planned"
    timeline["tracks"][0]["events"][0]["start"] = {"kind": "absolute", "time_us": 3_000_001}
    timeline["tracks"][0]["events"][0]["end"] = None
    with pytest.raises(ValidationError):
        TimelineSpec.model_validate(timeline)


def test_overlapping_tracks_are_valid(example_data):
    timeline = TimelineSpec.model_validate(example_data["timelines"][0])
    assert len(timeline.tracks) > 1
    assert timeline.tracks[0].events[0].start is not None
