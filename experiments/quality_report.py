"""Inspect local demo outputs without invoking any generation or external service."""
import argparse
import io
import json
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from backend.app.engines.media import probe


def inspect_video(path):
    info = probe(path)
    streams = {s["codec_type"]: s for s in info["streams"] if s["codec_type"] in {"video", "audio"}}
    video, audio = streams["video"], streams["audio"]
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af",
        "silencedetect=noise=-45dB:d=0.3,volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=90, check=True)
    def volume(name):
        match = re.search(name + r":\s*(-?[\d.]+) dB", result.stderr)
        return float(match.group(1)) if match else None
    return {"video_seconds": float(video["duration"]), "audio_seconds": float(audio["duration"]),
        "end_drift_seconds": round(float(audio["duration"]) - float(video["duration"]), 6),
        "width": video["width"], "height": video["height"], "fps": video["r_frame_rate"],
        "video_codec": video["codec_name"], "audio_codec": audio["codec_name"],
        "mean_volume_db": volume("mean_volume"), "max_volume_db": volume("max_volume"),
        "silence_intervals": [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", result.stderr)]}


def sample(path, seconds):
    data = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(path), "-frames:v", "1",
        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=30, check=True).stdout
    with Image.open(io.BytesIO(data)) as image:
        return image.convert("RGB")


def words(text):
    return set(re.findall(r"[\w]+", text.casefold()))


def ocr(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    result = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11"], input=buffer.getvalue(),
                            capture_output=True, timeout=30, check=True)
    return words(result.stdout.decode("utf-8", errors="replace"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--ocr", action="store_true", help="Sample generated frames with local Tesseract")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.ocr and not shutil.which("tesseract"):
        parser.error("Local Tesseract is required for --ocr")
    cases = json.loads((root / "results.json").read_text())
    db = sqlite3.connect((root / "jobs.sqlite3").as_uri() + "?mode=ro", uri=True)
    rows, frames = {}, []
    try:
        for name, item in cases.items():
            if item["status"] != "completed":
                rows[name] = {"status": item["status"], "error": item.get("error")}
                continue
            path = (root / "videos" / item["job_id"] / "video.mp4").resolve()
            if not path.is_relative_to(root / "videos"):
                raise ValueError("Unsafe video path")
            report = json.loads(db.execute("select report_json from generation_outputs where job_id=?",
                                           (item["job_id"],)).fetchone()[0])
            explanation = db.execute("select explanation from generation_jobs where id=?", (item["job_id"],)).fetchone()[0]
            media = inspect_video(path)
            rows[name] = {"status": item["status"], "job_id": item["job_id"], "elapsed_seconds": item["elapsed_seconds"],
                "media": media, "stage_seconds": report.get("stage_seconds"),
                "task_metrics": report.get("task_metrics"), "subtitle_timing": report.get("subtitle_timing"),
                "objective_count": len(report.get("objectives", [])), "quality": report.get("quality"),
                "worker_metrics": report.get("execution_metrics")}
            frames.append((name, [sample(path, media["video_seconds"] * f).resize((480, 270)) for f in (.2, .5, .8)]))
            if args.ocr:
                sampled, offset = {}, 0.0
                for scene in (report.get("quality") or {}).get("audiovisual", []):
                    duration = scene["frames"] / scene["fps"]
                    found = set()
                    for fraction in (.15, .5, .85):
                        frame = sample(path, min(media["video_seconds"] - .05, offset + duration*fraction))
                        # Exclude the caption band so OCR evidence concerns the visual panel.
                        found.update(ocr(frame.crop((0, 0, frame.width, min(290, frame.height)))))
                    sampled[scene["scene_id"]] = found
                    offset += duration
                evidence = {}
                for oid, passages in ((report.get("quality") or {}).get("objectives") or {}).items():
                    evidence[oid] = []
                    for passage in passages:
                        ref = passage["source"]
                        loc = ref.get("locator") or {}
                        if ref["source_id"] != "src_primary" or loc.get("kind") != "text_range":
                            continue
                        expected = words(explanation[loc["start"]:loc["end"]])
                        found = sampled.get(passage["scene_id"], set())
                        evidence[oid].append({"scene_id": passage["scene_id"], "source_words": len(expected),
                            "sampled_word_matches": len(expected & found),
                            "sampled_word_recall": round(len(expected & found) / max(1, len(expected)), 3)})
                rows[name]["sampled_ocr"] = evidence
    finally:
        db.close()
    (root / "quality_metrics.json").write_text(json.dumps(rows, indent=2))
    if frames:
        sheet = Image.new("RGB", (1440, len(frames) * 298), "#eee9fa")
        draw = ImageDraw.Draw(sheet)
        for i, (name, samples) in enumerate(frames):
            draw.text((8, i*298+4), name, fill="#282039")
            for j, frame in enumerate(samples):
                sheet.paste(frame, (j*480, i*298+24))
        sheet.save(root / "quality_samples.png")
    print(f"Inspected {len(rows)} cases; reports written under {root}")


if __name__ == "__main__":
    main()
