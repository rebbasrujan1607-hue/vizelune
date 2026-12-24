import pytest

from backend.app.engines.cinematic_state import frame_at_animation_alpha, storyboard_events
from backend.app.intelligence.cinematic import storyboard
from backend.app.intelligence.director import MotionPlan
from backend.app.intelligence.gate_lesson import expected_rows


def test_manim_clock_matches_vector_at_every_gate_event():
    board = storyboard(MotionPlan(kind="gate_circuit", title="XOR gate", gate="xor",
                                  rows=expected_rows("xor")))
    events = storyboard_events(board, 90, [])
    assert (45, 2) in events
    assert [frame_at_animation_alpha(i / 90, 90) for i in range(90)] == list(range(90))
    for frame, _ in events:
        assert frame_at_animation_alpha(frame / 90, 90) == frame
    assert frame_at_animation_alpha(1, 90) == 89


@pytest.mark.parametrize("alpha,frames", [(float("nan"), 90), (0, 0)])
def test_invalid_frame_clock(alpha, frames):
    with pytest.raises(ValueError):
        frame_at_animation_alpha(alpha, frames)
