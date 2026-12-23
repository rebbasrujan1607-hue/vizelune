"""Bounded local teaching demonstrations. Original synthetic sources, no model calls."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
from uuid import uuid4

ROOT = Path("storage/veim/recovery_lessons")
LESSONS = {
    "nor": """# NOR gate

A NOR gate outputs one only when both inputs are zero. It first combines the inputs with OR, then inverts that result with NOT.

Y = A NOR B

| A | B | Y |
| --- | --- | --- |
| 0 | 0 | 1 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 0 |

## Input Changes

Start with both inputs at zero. The OR result is zero, so NOT turns it into one. When A = 0 and B = 0, the output is 1. When A = 0 and B = 1, the output is 0. When A = 1 and B = 0, the output is 0. When A = 1 and B = 1, the output is 0.

## Application

For example, two active-high alarm lines can feed a NOR gate. When A = 0 and B = 0, the output is 1. This is the clear signal. When A = 1 and B = 0, the output is 0. The first alarm is active, so the clear signal turns off.""",
    "negative_slope": """# Negative slope

A negative slope means that y decreases as x increases. The vertical intercept is the value of y when x is zero.

y = -2x + 3

For example, at x zero the line passes through y three. At x one, y is one. At x two, y is minus one. Each unit to the right lowers y by two.

The slope controls the change, while the intercept sets the starting height. The line crosses the horizontal axis at x one point five, because three minus twice one point five is zero.

For instance, a tank starting with three liters and losing two liters per minute follows this relationship until it is empty. The model stops at one point five minutes; negative water volume would not be physical.""",
}


async def run(root, names):
    from backend.app.generation.runner import generate

    if os.getenv("VIZELUNE_ENABLE_LIVE_AI", "0") != "0":
        raise RuntimeError("Live inference must be disabled")
    root.mkdir(parents=True, exist_ok=False)
    results = {}
    for name in names:
        source = LESSONS[name]
        job = str(uuid4())
        async def progress(stage, percent):
            pass
        report = await generate(job, source, "", [], root, asyncio.Event(), progress,
                                recovery_direction=True)
        video = root / "videos" / job / "video.mp4"
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)]))
        results[name] = {"job": job, "video": str(video), "source": source,
                         "plan": report, "probe": probe}
        (root / "results.json").write_text(json.dumps(results, indent=2))
        print(name, video, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true", required=True)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--lesson", choices=tuple(LESSONS), action="append")
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT.parent.resolve()):
        parser.error("Keep experiment artifacts in ignored local storage")
    asyncio.run(run(args.output, args.lesson or list(LESSONS)))
