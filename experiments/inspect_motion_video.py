"""Sample decoded video at scene midpoints for human review (no network calls)."""
import argparse
import io
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    job = args.report.stem
    video = args.report.parent / "videos" / job / "video.mp4"
    args.output.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default()
    samples = []
    offset = 0.0
    for i, scene in enumerate(report["quality"]["audiovisual"]):
        duration = scene["frames"] / scene["fps"]
        at = offset + duration / 2
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(video),
                              "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                             check=True, capture_output=True, timeout=30).stdout
        with Image.open(io.BytesIO(raw)) as frame:
            frame.save(args.output / f"scene_{i+1:02d}.png")
            samples.append((at, frame.convert("RGB").resize((480, 270))))
        offset += duration
    sheet = Image.new("RGB", (960, ((len(samples)+1)//2)*300), "#10182b")
    draw = ImageDraw.Draw(sheet)
    for i, (at, frame) in enumerate(samples):
        x, y = (i % 2)*480, (i // 2)*300
        sheet.paste(frame, (x, y))
        draw.text((x+8, y+277), f"Scene {i+1}  /  {at:.2f}s", fill="white", font=font)
    sheet.save(args.output / "contact.png")
    print(f"Sampled {len(samples)} scenes from {video}")


if __name__ == "__main__":
    main()
