import io
import xml.etree.ElementTree as ET

import pytest
from PIL import Image
from pydantic import ValidationError

from backend.app.engines.motion import caption_lines, event_schedule, frame_svg, gate_frames, gate_state, raster
from backend.app.engines.common import ExperimentError
from backend.app.intelligence.director import MotionPlan, direct_scene, directed_narration, stack_trace
from backend.app.intelligence.gate_lesson import expected_rows


@pytest.mark.parametrize("gate", ["and", "or", "nand", "nor", "xor", "xnor", "not"])
def test_gate_states_are_atomic_and_match_the_verified_table(gate):
    plan = direct_scene("Y = A", {"mode": "cycle", "gate": gate})
    assert [gate_state(plan, i)[-1] for i in range(len(plan.rows))] == [r[-1] for r in expected_rows(gate)]
    events = event_schedule(plan, 120, [])
    assert len(events) == len(plan.rows)
    for start, row in events:
        svg = frame_svg(plan, start, 120, [], events)
        assert ET.fromstring(svg).attrib["width"] == "1920"
        assert gate_state(plan, row)[-1] == plan.rows[row][-1]


def test_gate_director_selects_distinct_teaching_layouts():
    spec = {"mode": "cycle", "gate": "xor"}
    assert direct_scene("XOR Gate — Digital Electronics", {"mode": "row", "gate": "xor", "row": 1}).kind == "gate_intro"
    assert direct_scene("Y = A XOR B = A'B + AB'", spec).kind == "gate_circuit"
    assert direct_scene("Truth table", spec).kind == "gate_table"
    assert direct_scene("Compare bits", {"mode": "compare", "gate": "xor"}).kind == "gate_compare"
    assert direct_scene("When A = 0", {"mode": "row", "gate": "xor", "row": 0}).kind == "gate_step"
    with pytest.raises(ValidationError):
        MotionPlan(kind="gate_circuit", title="Wrong", gate="xor", rows=[[0, 0, 1]])


def test_linear_and_stack_are_source_checked_and_never_execute_code():
    linear = direct_scene("y = 2x + 1")
    assert (linear.slope, linear.intercept) == (2, 1)
    assert "slope 2" in directed_narration(linear, "y = 2x + 1")
    assert direct_scene("y = 2x + 1\nAn unrelated claim.") is None
    assert direct_scene("y = 1.234x + 1") is None
    svg = frame_svg(linear, 45, 90, [])
    assert "x = 1.02" in svg and "y = 3.04" in svg
    stack = stack_trace("stack = []\nstack.append(2)\nstack.append(5)\nstack.pop()")
    assert stack.stacks == [[2], [2, 5], [2]]
    assert "Pop the top value" in directed_narration(stack, "")
    assert event_schedule(stack, 120, [])[0] == (0, -1)
    assert stack_trace("stack = []\n__import__('os').system('no')") is None
    with pytest.raises(ValidationError):
        MotionPlan.model_validate({**stack.model_dump(), "stacks": [[3], [2, 5], [2]]})
    with pytest.raises(ValidationError):
        MotionPlan.model_validate({**stack.model_dump(), "code_lines": ["stack = []", "stack.append(9)",
                                                                    "stack.append(5)", "stack.pop()"]})


def test_vector_raster_is_native_and_text_is_escaped():
    plan = MotionPlan(kind="linear", title="<x & y>", slope=2, intercept=1)
    svg = frame_svg(plan, 0, 30, [{"start": 0, "end": 30, "text": "A < B & C"}])
    ET.fromstring(svg)
    assert "&lt;x &amp; y&gt;" in svg
    with Image.open(io.BytesIO(raster(svg))) as image:
        assert image.size == (1920, 1080)


def test_cached_gate_frames_change_state_and_caption_at_event_boundaries():
    plan = direct_scene("Truth table", {"mode": "cycle", "gate": "xor"})
    events = event_schedule(plan, 8, [])
    frames = list(gate_frames(plan, 8, [{"start": 0, "end": 4, "text": "Equal bits"}], events))
    assert len(frames) == 8 and all(f.size == (1920, 1080) for f in frames)
    assert frames[0].getpixel((100, 100)) == frames[1].getpixel((100, 100))
    # The highlighted table row changes with the same event as the gate output.
    assert frames[0].getpixel((1300, 340)) != frames[2].getpixel((1300, 340))


def test_rule_highlight_follows_spoken_condition():
    plan = direct_scene("The inputs are equal or different.", {"mode": "cycle", "gate": "xor"})
    cues = [{"start": 0, "end": 30, "text": "Matching bits give zero."},
            {"start": 30, "end": 60, "text": "Different bits give one."}]
    events = event_schedule(plan, 60, cues)
    assert events == [(0, 0), (30, 1)]


def test_caption_width_is_measured_and_overflow_is_rejected():
    assert len(caption_lines("A readable caption.")) == 1
    with pytest.raises(ExperimentError):
        caption_lines("W" * 200)
