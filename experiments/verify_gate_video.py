"""Check decoded output colors against scheduled Boolean states at scene midpoints.

This checks selected visual markers, not every pixel, speech or educational quality.
"""
import argparse
import io
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageColor, ImageStat

from backend.app.intelligence.gate_lesson import expected_rows


def nearest_high(image, x, y):
    x, y = round(x*2), round(y*2)
    rgb = ImageStat.Stat(image.crop((x-2, y-2, x+3, y+3))).mean
    high, low = ImageColor.getrgb("#21483f"), ImageColor.getrgb("#19263e")
    distance = lambda color: sum((a-b)**2 for a, b in zip(rgb, color))
    return int(distance(high) < distance(low))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("report", type=Path)
    p.add_argument("--gate", choices=("and", "or", "nand", "nor", "xor", "xnor", "not"), required=True)
    args = p.parse_args()
    data = json.loads(args.report.read_text())
    video = args.report.parent / "videos" / args.report.stem / "video.mp4"
    rows = expected_rows(args.gate)
    offset, checks, failures = 0.0, 0, []
    for scene in data["quality"]["audiovisual"]:
        kind, events = scene.get("motion_kind"), scene.get("motion_events", [])
        for i, event in enumerate(events):
            if kind not in ("gate_intro", "gate_circuit", "gate_table", "gate_step", "gate_compare"):
                continue
            end = events[i+1]["frame"] if i+1 < len(events) else scene["frames"]
            if end <= event["frame"]:
                failures.append("Nonpositive event interval")
                continue
            at = offset + (event["frame"]+end)/2/scene["fps"]
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(video),
                                  "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                                 capture_output=True, check=True, timeout=30).stdout
            with Image.open(io.BytesIO(raw)) as frame:
                image = frame.convert("RGB")
            state = event["state_index"]
            if kind == "gate_circuit" and args.gate in ("xor", "xnor"):
                x, y = 844, 265
            elif kind == "gate_table":
                x, y = 4+790*.66, 68+265*.66
            elif kind == "gate_step":
                x, y = 790*.72, 66+265*.72
            elif kind == "gate_compare":
                x, y = 805, 230
            else:
                x, y = 790, 265
            actual = nearest_high(image, x, y)
            checks += 1
            if actual != rows[state][-1]:
                failures.append(f"{kind} at {at:.2f}s: output {actual}, expected {rows[state][-1]}")
            if kind == "gate_table":
                for j in range(len(rows)):
                    highlighted = nearest_high(image, 644, 158+j*63+25)
                    checks += 1
                    if highlighted != int(j == state):
                        failures.append(f"Table row {j} at {at:.2f}s: highlight mismatch")
        offset += scene["frames"]/scene["fps"]
    print(json.dumps({"video": str(video), "checks": checks, "failures": failures}, indent=2))
    if failures or not checks:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
