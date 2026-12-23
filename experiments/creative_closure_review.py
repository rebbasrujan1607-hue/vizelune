"""Decode scene midpoint frames and record media/report evidence without AI calls."""
import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw


def review(video, report_path):
    report = json.loads(report_path.read_text())
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video)
    ]))["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    a = next(s for s in streams if s["codec_type"] == "audio")
    av = report["quality"]["audiovisual"]
    offset, indices = 0, []
    for scene in av:
        indices.append(offset + round((scene["frames"]-1)*.55))
        offset += scene["frames"]
    select = "+".join(f"eq(n\\,{n})" for n in indices)
    width, height = 480, 270
    cols = min(3, len(indices))
    sheet = Image.new("RGB", (cols*width, ((len(indices)+cols-1)//cols)*(height+26)), "#101827")
    draw = ImageDraw.Draw(sheet)
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"select={select},scale={width}:{height}",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        for i, frame in enumerate(indices):
            raw = proc.stdout.read(width*height*3)
            if len(raw) != width*height*3:
                raise ValueError("A requested frame could not be decoded")
            x, y = (i % cols)*width, (i//cols)*(height+26)
            sheet.paste(Image.frombytes("RGB", (width, height), raw), (x, y))
            draw.text((x+8, y+height+5), f"Scene {i+1} | frame {frame}", fill="white")
        if proc.wait(timeout=60):
            raise ValueError("Frame decoding failed")
    sheet.save(video.with_name(video.stem + "-contact.png"))
    rows = [r for entries in report["quality"]["objectives"].values() for r in entries]
    return {"video": {k: v.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "duration")},
            "audio": {k: a.get(k) for k in ("codec_name", "duration", "sample_rate")},
            "scenes": len(av), "elapsed_seconds": report["elapsed_seconds"],
            "source_script_caption_rows": len(rows),
            "matched_rows": sum(all(r[k] for k in ("source_present", "render_manifest",
                            "narration_script", "caption_text")) for r in rows),
            "creative_guidance": report.get("creative_guidance"),
            "creative_direction": report.get("creative_direction"),
            "review_limit": "Midpoint samples and manifest matches do not establish semantic or subjective quality."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--name", action="append", required=True)
    args = parser.parse_args()
    results = {name: review(args.directory / f"{name}.mp4", args.directory / f"{name}-report.json")
               for name in args.name}
    (args.directory / "review.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({k: {x: v[x] for x in ("video", "scenes", "matched_rows", "source_script_caption_rows")}
                      for k, v in results.items()}, indent=2))


if __name__ == "__main__":
    main()
