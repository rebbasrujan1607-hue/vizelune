"""Summarize generated synthetic lesson media without publishing media files."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from .v5_train import sha


def summarize(directory):
    report = json.loads((directory / "report.json").read_text())
    result = {}
    for id_, entry in report.items():
        if "sha256" not in entry:
            result[id_] = {"unresolved": entry["unresolved"]}
            continue
        path = directory / (id_ + ".mp4")
        if sha(path) != entry["sha256"]:
            raise ValueError("Video checksum mismatch")
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                               check=True, capture_output=True, text=True, timeout=30)
        media = json.loads(probe.stdout)
        volume = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
                                check=True, capture_output=True, text=True, timeout=60).stderr
        levels = {key: float(value) for key, value in re.findall(
            r"(mean_volume|max_volume):\s*(-?[\d.]+) dB", volume)}
        result[id_] = {"path": str(path), "sha256": entry["sha256"], "seconds": entry["seconds"],
            "validation": entry["validation"], "audio_levels_db": levels,
            "streams": [{k: s.get(k) for k in ("codec_type", "codec_name", "width", "height", "r_frame_rate",
                                               "sample_rate", "duration")} for s in media["streams"]]}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--tuned", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    with a.report.open("x") as f:
        json.dump({"base": summarize(a.base), "tuned": summarize(a.tuned)}, f, indent=2)
        f.write("\n")
