"""Measure synthetic benchmark outputs and sample decoded teaching graphics.

This is a narrow color and geometry check, not a semantic or listening review.
"""
import argparse
import json
import math
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from uuid import uuid4

from PIL import Image

from backend.app.engines.cinematic_state import evaluate, storyboard_events
from backend.app.generation.pipeline import build
from backend.app.intelligence.cinematic import Storyboard
from backend.app.orchestration.registry import registry
from experiments.product_first_benchmarks import SOURCES


def teal(image, x, y):
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2):
            a, b = round(x)+dx, round(y)+dy
            if 0 <= a < image.width and 0 <= b < image.height:
                r, g, blue = image.getpixel((a, b))
                if g > 130 and g-r > 50 and blue-r > 30:
                    return True
    return False


def decoded_graphics(source, report, video):
    _, execution, _, _ = build(uuid4(), source, "", [], registry())
    boards = [Storyboard.model_validate(t.arguments["storyboard"]) if t.arguments.get("storyboard") else None
              for t in execution.tasks if t.request.capability == "render_manifest"]
    checks, offset = defaultdict(list), 0
    layouts = {c["scene_id"]: c for c in report["quality"]["domain_checks"] if c["check"] == "cinematic_layout"}
    for board, av in zip(boards, report["quality"]["audiovisual"], strict=True):
        frames = av["frames"]
        if board:
            events = storyboard_events(board, frames, [])
            anchors = layouts.get(av["scene_id"], {}).get("cue_anchors", [])
            for fraction in (.30, .50, .70, .85):
                frame = min(frames-1, round((frames-1)*fraction))
                for obj in evaluate(board, frame, frames, events, anchors):
                    if obj["opacity"] < .95:
                        continue
                    name = obj["id"]
                    if obj["shape"] == "circle" and name.startswith(("focus.", "sample.")):
                        x, y, radius = obj["x"], obj["y"], obj["radius"]
                        pts = [(x+radius*math.cos(a), y+radius*math.sin(a))
                               for a in (0, math.pi/2, math.pi, 3*math.pi/2)]
                    elif obj["shape"] == "path" and name in ("slope.steps", "domain.segment"):
                        pts = [((a[0]+b[0])/2, (a[1]+b[1])/2)
                               for a, b in zip(obj["points"], obj["points"][1:])]
                    else:
                        continue
                    if pts:
                        checks[offset+frame].append((name, pts))
        offset += frames
    if not checks:
        return {"frames": 0, "objects": 0, "failures": []}
    indices = sorted(checks)
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"select={select},scale=960:540",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    failures, count = [], 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        for index in indices:
            data = proc.stdout.read(960*540*3)
            if len(data) != 960*540*3:
                raise ValueError("Missing decoded frame")
            image = Image.frombytes("RGB", (960, 540), data)
            for name, pts in checks[index]:
                count += 1
                if not any(teal(image, x, y) for x, y in pts):
                    failures.append({"frame": index, "object": name})
        if proc.wait(timeout=30):
            raise ValueError("Decode failed")
    return {"frames": len(indices), "objects": count, "failures": failures}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    results = {}
    for name, source in SOURCES.items():
        video = args.directory / f"{name}.mp4"
        report = json.loads((args.directory / f"{name}-report.json").read_text())
        streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
            "-show_format", "-of", "json", str(video)]))["streams"]
        v = next(s for s in streams if s["codec_type"] == "video")
        a = next(s for s in streams if s["codec_type"] == "audio")
        rows = [r for entries in report["quality"]["objectives"].values() for r in entries]
        av = report["quality"]["audiovisual"]
        results[name] = {"video": {k: v.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "duration", "nb_frames")},
            "audio": {k: a.get(k) for k in ("codec_name", "duration", "sample_rate")},
            "scenes": report["scene_count"], "elapsed_seconds": report["elapsed_seconds"],
            "stage_seconds": report["stage_seconds"], "execution_metrics": report["execution_metrics"],
            "source_objectives": len(report["quality"]["objectives"]),
            "source_script_caption_rows": len(rows), "matched_rows": sum(all(r[k] for k in
                ("source_present", "render_manifest", "narration_script", "caption_text")) for r in rows),
            "visual_evidence": dict(Counter(r["visual_evidence"] for r in rows)),
            "domain_checks": dict(Counter(c["check"] for c in report["quality"]["domain_checks"])),
            "audio_peak_max": max((s["audio_metrics"].get("peak", 0) for s in av), default=0),
            "voice_worker_peak_rss_bytes": max((s["audio_metrics"].get("worker_peak_rss_bytes", 0) for s in av), default=0),
            "decoded_graphics": decoded_graphics(source, report, video) if name != "nor-gate" else None}
    (args.directory / "review.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
