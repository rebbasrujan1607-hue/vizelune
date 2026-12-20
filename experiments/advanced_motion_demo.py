"""Offline motion benchmark. Generated media and source reports stay in ignored storage."""
import argparse
import asyncio
import json
import resource
import sqlite3
import time
import wave
from pathlib import Path
from uuid import uuid4

from backend.app.engines.common import Context
from backend.app.engines.motion import FPS, frame_svg, raster, render_motion
from backend.app.generation.runner import generate
from backend.app.intelligence.director import direct_scene

AND = """# AND Gate

An AND gate is a two-input logic gate.

## Boolean Expression
Y = AB

## Truth Table
| A | B | Y |
|---|---|---|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

## Working Explanation
When A = 0 and B = 0, the output is 0.
When A = 0 and B = 1, the output is 0.
When A = 1 and B = 0, the output is 0.
When A = 1 and B = 1, the output is 1.

## Example
An enable signal is high when both conditions hold.

## Learning Objectives
1. Define the AND gate.
2. Explain its Boolean expression.
3. Explain every row of the truth table.
4. Demonstrate how input changes affect the output.
5. Explain one practical application."""


async def lesson(root, text, instructions):
    job = str(uuid4())
    async def progress(stage, percent):
        pass
    result = await generate(job, text, instructions, [], root, asyncio.Event(), progress)
    (root / (job + ".json")).write_text(json.dumps(result, indent=2, default=str))
    return {"video": str((root / "videos" / job / "video.mp4").resolve()),
            "media": result["media"], "stage_seconds": result["stage_seconds"],
            "execution_metrics": result["execution_metrics"],
            "objectives": len(result["quality"]["objective_metadata"]),
            "domain_checks": result["quality"]["domain_checks"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=("xor", "and", "linear", "stack"), required=True)
    parser.add_argument("--source-job", help="Read the original explanation and instructions from the local database")
    parser.add_argument("--database", type=Path, default=Path("storage/vizelune.sqlite3"))
    parser.add_argument("--output", type=Path, default=Path("storage/advanced_motion_review"))
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    if args.case == "xor":
        if not args.source_job:
            parser.error("--source-job is required for the original XOR lesson")
        with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
            row = db.execute("select explanation,instructions from generation_jobs where id=?",
                             (args.source_job,)).fetchone()
        if not row:
            parser.error("Source job not found")
        result = asyncio.run(lesson(root, *row))
    elif args.case == "and":
        result = asyncio.run(lesson(root, AND, None))
    else:
        source = ("y = 2x + 1" if args.case == "linear" else
                  "stack = []\nstack.append(2)\nstack.append(5)\nstack.pop()")
        plan = direct_scene(source, code=args.case == "stack")
        audio = root / (args.case + ".wav")
        with wave.open(str(audio), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(24000)
            out.writeframes(bytes(24000 * 2 * 3))
        ctx = Context(root, files={"audio": audio})
        video = root / (args.case + ".mp4")
        manifest = {"fps": FPS, "frames": FPS*3, "cues": []}
        render_motion(ctx, plan, manifest, "audio", video)
        for n in (0, 45, 89):
            (root / f"{args.case}_{n}.png").write_bytes(raster(frame_svg(plan, n, FPS*3, [])))
        result = {"video": str(video), "plan": plan.model_dump(), "audio": "synthetic silence"}
    result["wall_seconds"] = round(time.monotonic()-start, 3)
    result["self_max_rss_raw"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["children_max_rss_raw"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
