import shutil
import wave

import pytest

from backend.app.engines.gate_animation import cue_frame, ease, render_frame, render_gate, schedule, teaching_note
from backend.app.engines.media import verify_video
from backend.app.engines.common import Context, ExperimentError
from backend.app.engines.teaching_visuals import validate_visual
from backend.app.intelligence.gate_lesson import GateLesson, expected_rows, spoken_rows


@pytest.mark.parametrize("gate", ["xor", "and", "or", "nand", "nor", "xnor", "not"])
def test_verified_rows_drive_narration_and_animation(gate):
    rows = expected_rows(gate)
    lesson = GateLesson(gate, {}, 0, 0, tuple(rows))
    script = spoken_rows(lesson)
    data = validate_visual({"mode": "cycle", "gate": gate, "rows": [list(r) for r in rows]})
    assert script.count("Y is") == len(rows)
    stages = schedule(data, 240, [{"start": 0, "text": script}])
    assert [r for _, r in stages] == list(range(len(rows)))
    first = render_frame(data, 0, 0, 1, "Read the signals.", "Read the signals.", 0, len(rows))
    last = render_frame(data, len(rows)-1, 0, 1, "Read the signals.", "Read the signals.", len(rows)-1, len(rows))
    assert first.size == (960, 540) and first.tobytes() != last.tobytes()


def test_transition_and_cue_anchors():
    data = validate_visual({"mode": "cycle", "gate": "xor",
                            "rows": [list(r) for r in expected_rows("xor")]})
    cues = [{"start": 0, "text": "When A is zero and B is zero,"},
            {"start": 50, "text": "Y is zero. When A is zero and B is one,"},
            {"start": 100, "text": "Y is one. When A is one and B is zero,"},
            {"start": 150, "text": "Y is one. When A is one and B is one, Y is zero."}]
    assert cue_frame(cues, "A is one and B is zero") == 100
    assert schedule(data, 200, cues) == [(0, 0), (50, 1), (100, 2), (150, 3)]
    assert ease(0) == 0 and ease(.5) == .5 and ease(1) == 1
    early = render_frame(data, 1, 0, .1, "", "", 1, 4)
    late = render_frame(data, 1, 0, .9, "", "", 1, 4)
    assert early.tobytes() != late.tobytes()


def test_sequence_and_comparison_preserve_requested_rows():
    rows = [list(r) for r in expected_rows("xor")]
    sequence = validate_visual({"mode": "sequence", "gate": "xor", "rows": rows, "order": [3, 1]})
    assert schedule(sequence, 100, []) == [(0, 3), (50, 1)]
    compare = validate_visual({"mode": "compare", "gate": "xor", "rows": rows})
    assert schedule(compare, 100, []) == [(0, 0), (50, 1)]


def test_gate_notes_do_not_show_timed_sentence_fragments():
    rows = [list(r) for r in expected_rows("xor")]
    layers = [{"text": "Y = A XOR B", "start": 0, "end": 10},
              {"text": "= A'B + AB'", "start": 10, "end": 20}]
    assert teaching_note({"mode": "cycle", "gate": "xor", "rows": rows}, 0, layers, 15) == "Y = A XOR B = A'B + AB'"
    compare = {"mode": "compare", "gate": "xor", "rows": rows}
    assert teaching_note(compare, 0, layers, 15) == "The bits match."
    assert teaching_note(compare, 1, layers, 15) == "The bits differ."


def test_gate_video_dimensions_are_checked_without_relaxing_other_renderers(monkeypatch, tmp_path):
    streams = [{"codec_type": "video", "width": 960, "height": 540,
                "r_frame_rate": "24/1", "duration": "1.0"}, {"codec_type": "audio"}]
    monkeypatch.setattr("backend.app.engines.media.probe", lambda path: {"streams": streams})
    monkeypatch.setattr("backend.app.engines.media.subprocess.run", lambda *a, **k: None)
    manifest = {"frames": 24, "fps": 24, "structured_visual": {"gate": "xor"}}
    assert verify_video(tmp_path / "video.mp4", manifest, True)["streams"] == streams
    with pytest.raises(ExperimentError):
        verify_video(tmp_path / "video.mp4", {"frames": 24, "fps": 24}, True)


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="Local media tools required")
def test_local_gate_animation_encodes_valid_media(tmp_path):
    audio = tmp_path / "audio.wav"
    with wave.open(str(audio), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(bytes(48000))
    data = validate_visual({"mode": "cycle", "gate": "xor", "rows": [list(r) for r in expected_rows("xor")]})
    manifest = {"structured_visual": data, "fps": 24, "frames": 24, "layers": [],
                "cues": [{"start": 0, "end": 24, "text": "Different inputs give one."}]}
    path = render_gate(Context(tmp_path, files={"audio": audio}), manifest, "audio", tmp_path / "gate.mp4")
    streams = verify_video(path, manifest, True)["streams"]
    assert any(s.get("width") == 960 and s.get("height") == 540 for s in streams)
    assert any(s["codec_type"] == "audio" for s in streams)
