"""Local cross domain rendering probes. No provider or credential access."""
import argparse
import asyncio
import json
from pathlib import Path
from uuid import uuid4

from backend.app.generation.runner import generate

CASES = {
    "and": "# AND gate\n\nThe AND gate is high only when both inputs are high.\n\nY = AB",
    "linear": "# Linear relationship\n\ny = 2x + 1",
    "stack": "\u0060\u0060\u0060python\nstack = []\nstack.append(3)\nstack.append(7)\nstack.pop()\n\u0060\u0060\u0060",
    "sequence": "First collect observations. Then compare the observations.",
}
ROOT = Path("storage/general_creative_review/regressions")


async def run():
    ROOT.mkdir(parents=True, exist_ok=True)
    results = {}
    async def progress(stage, percent):
        pass
    for name, source in CASES.items():
        job = str(uuid4())
        report = await generate(job, source, "", [], ROOT, asyncio.Event(), progress)
        results[name] = {"job": job, "video": str(ROOT / "videos" / job / "video.mp4"),
                         "seconds": report["elapsed_seconds"], "scenes": report["scene_count"],
                         "validation": report["validation"]}
    (ROOT / "results.json").write_text(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(asyncio.run(run()), indent=2))
