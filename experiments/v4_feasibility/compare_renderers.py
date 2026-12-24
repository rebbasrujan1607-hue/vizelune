"""Compare existing trusted scenes; never accepts source code or model instructions."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def contact_sheet(root, results, env):
    """Compare midpoint frames from the same trusted scenes, not quality scores."""
    sheet = Image.new("RGB", (960, 3 * 300), "#101827")
    draw = ImageDraw.Draw(sheet)
    for row, case in enumerate(("circuit", "linear", "stack")):
        for col, backend in enumerate(("vector", "manim")):
            if not any(r["case"] == case and r["backend"] == backend and
                       r["status"] == "rendered" for r in results):
                continue
            frame = root / f"{case}_{backend}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.5",
                "-i", str(root / f"{case}_{backend}.mp4"), "-frames:v", "1", "-vf", "scale=480:270",
                str(frame)], env=env, check=True, timeout=30)
            with Image.open(frame) as img:
                sheet.paste(img, (col*480, row*300+30))
            draw.text((col*480+12, row*300+6), f"{case} / {backend}", fill="white")
    sheet.save(root / "contact.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manim-python", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("storage/v4_feasibility/renderers"))
    args = parser.parse_args()
    if not args.manim_python.is_absolute() or not args.manim_python.is_file():
        parser.error("an existing absolute Manim interpreter is required")
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Avoid forwarding credentials, provider configuration or user environment secrets.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "SYSTEMROOT") if k in os.environ}
    env.update(VIZELUNE_MANIM_PYTHON=str(args.manim_python), VIZELUNE_ENABLE_LIVE_AI="0",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    results = []
    for case in ("circuit", "linear", "stack"):
        for backend in ("vector", "manim"):
            run = subprocess.run([sys.executable, "-m", "experiments.cinematic_probe", "--case", case,
                "--backend", backend, "--output", str(root)], env=env, capture_output=True,
                text=True, timeout=520)
            if run.returncode:
                results.append({"case": case, "backend": backend, "status": "failed",
                                "exit_code": run.returncode})
                continue
            item = json.loads(run.stdout)
            item["video"] = Path(item["video"]).name
            results.append({"case": case, "backend": backend, "status": "rendered", **item})
    (root / "comparison.json").write_text(json.dumps(results, indent=2) + "\n")
    contact_sheet(root, results, env)
    print(json.dumps([{k:r.get(k) for k in ("case", "backend", "status", "seconds",
                                           "self_peak_rss_raw", "child_peak_rss_raw")} for r in results]))
    if any(r["status"] != "rendered" for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
