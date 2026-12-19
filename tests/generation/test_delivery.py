import asyncio
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from backend.app.engines.media import probe
from backend.app.generation.delivery import deliver
from backend.app.orchestration.assets import digest


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="Local media tools required")
def test_delivery_normalizes_different_scene_time_bases(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    assets, results = [], {}
    for i, (fps, rate, scale) in enumerate([(24, 24000, 24000), (30, 48000, 15360)]):
        path = run / f"scene{i}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=blue:s=640x360:r={fps}:d=0.5",
            "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate={rate}:duration=0.5",
            "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2", "-video_track_timescale", str(scale),
            "-c:a", "aac", "-shortest", str(path)], check=True)
        aid = f"asset_{i}"
        assets.append({"asset_id": aid, "storage_path": path.name, "kind": "generated", "sha256": digest(path)})
        results[str(i)] = {"assets": [{"asset_id": aid}]}
    media = asyncio.run(deliver("test", tmp_path, run, SimpleNamespace(assets=assets), results, ["0", "1"], asyncio.Event()))
    assert abs(media["duration_seconds"] - 1.0) < 0.15
    streams = probe(tmp_path / "videos/test/video.mp4")["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    assert video["r_frame_rate"] == "24/1"
    assert abs(float(video["duration"]) - 1.0) < 0.15
