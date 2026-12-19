"""Local raster/encode comparison; does not change the application output size."""
import argparse
import json
import resource
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw

from backend.app.engines.media import probe
from backend.app.engines.text_render import font


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Local narrated sample MP4 for audio and duration")
    parser.add_argument("--output", type=Path, default=Path("storage/phase10_resolution"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    duration = float(probe(args.source)["format"]["duration"])
    if not 1 <= duration <= 30:
        parser.error("Use a sample between 1 and 30 seconds")
    rows = []
    for scale in (1, 2):
        folder = args.output / str(640*scale)
        folder.mkdir(exist_ok=True)
        start = time.monotonic()
        entries = []
        for i in range(4):
            image = Image.new("RGB", (640*scale, 360*scale), "#faf8ff")
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, 0, 640*scale, 7*scale), fill="#7956c8")
            lines = ["Evaporation and condensation", "Molecules leave a liquid surface.",
                     "Cooling vapor can form droplets.", f"Scene view {i+1}"]
            for j, line in enumerate(lines):
                draw.text((320*scale, (50+j*48)*scale), line, font=font((20 if j == 0 else 18)*scale),
                          anchor="mm", fill="#282039")
            draw.rectangle((12*scale, 292*scale, 628*scale, 354*scale), fill="#eee7ff")
            draw.text((320*scale, 323*scale), lines[min(i+1, 3)], font=font(16*scale), anchor="mm", fill="#282039")
            name = f"frame{i}.png"
            image.save(folder / name)
            entries.extend([f"file '{name}'", f"duration {duration/4:.6f}"])
        entries.append("file 'frame3.png'")
        (folder / "frames.txt").write_text("\n".join(entries) + "\n")
        raster_s = time.monotonic() - start
        start = time.monotonic()
        output = folder / "video.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", "frames.txt",
            "-i", str(args.source.resolve()), "-map", "0:v:0", "-map", "1:a:0", "-vf", "fps=24",
            "-t", str(duration), "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "24000", str(output.resolve())],
            cwd=folder, timeout=180, check=True)
        rows.append({"width": 640*scale, "height": 360*scale, "raster_seconds": round(raster_s, 3),
                     "encode_seconds": round(time.monotonic()-start, 3), "bytes": output.stat().st_size,
                     "duration": probe(output)["format"]["duration"]})
    (args.output / "results.json").write_text(json.dumps(rows, indent=2))
    print(json.dumps(rows))


if __name__ == "__main__":
    main()
