"""Ordinary, synthetic source submissions for the product-first evaluation.

Run with .venv312/bin/python -m experiments.product_first_benchmarks. No paid
requests are made by this script; live operator grants are handled separately.
"""
import argparse
import json
import shutil
import time
from pathlib import Path
from uuid import uuid4

from backend.app.core.config import Settings
from backend.app.main import create_app

SOURCES = {
    "nor-gate": """# NOR Gate

A NOR gate outputs 1 only when both inputs are 0. If either input is 1, the output is 0.

## Internal circuit

Y = A NOR B

## Truth table

| A | B | Y |
|---|---|---|
| 0 | 0 | 1 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 0 |

## Application

A represents the first alarm; B represents the second alarm; Y represents the clear signal.

When A = 0 and B = 0, the output is 1.
When A = 0 and B = 1, the output is 0.

Both alarms are quiet only when the clear signal is 1. Either active alarm keeps the clear signal at 0.""",
    "negative-slope": """# Negative linear slope

A negative slope means that y decreases as x increases. The straight line has the same rate of change throughout.

## Equation

y = -2x + 3

The intercept is 3, so the line crosses the vertical axis at (0, 3). At x = 1 the value is 1, and at x = 2 it is -1.

The slope is change in y divided by change in x. For this line, moving one unit right changes y by minus two units.

## Application

The line can model water remaining as a tank drains. The physical model starts at x = 0 and stops at zero when the tank is empty; negative water is not meaningful.""",
    "linear-search": """# Linear search

Linear search checks items in order until it finds the target. It does not require a sorted list.

## Worked examples

For items = [14, 6, 23, 9] and target = 23, start at the first item. Return the index of the first match.

For target = 11, no item matches. After checking every item, report that the target was not found.

## Code idea

The loop compares each item with the target. If they match, return the index; otherwise continue to the next item.

## Complexity

In the worst case linear search makes n comparisons for n items, so its time complexity is O(n).""",
}

TRANSFER = """# NAND Gate

A NAND gate outputs 0 only when both inputs are 1. Otherwise its output is 1.

## Internal circuit

Y = A NAND B

## Truth table

| A | B | Y |
|---|---|---|
| 0 | 0 | 1 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

## Application

When A = 1 and B = 1, the output is 0.
When A = 0 and B = 1, the output is 1."""

PARAPHRASE = """# Sequential search

Sequential search looks through a list from left to right, stopping at the first matching item.

For items = [8, 31, 4, 17] and target = 4, return the matching index.

For target = 12, the scan reaches the end without a match.

The loop checks each item against the target and continues after a mismatch.

The worst case requires n comparisons, giving time complexity O(n)."""


def submit(client, root, name, source):
    start = time.monotonic()
    response = client.post("/api/v1/jobs", files={"explanation": (None, source)})
    response.raise_for_status()
    job = response.json()["job_id"]
    deadline = time.monotonic() + 1200
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/jobs/{job}")
        response.raise_for_status()
        status = response.json()
        if status["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(1)
    else:
        raise TimeoutError("Job exceeded benchmark window")
    result = {"job_id": job, "status": status["status"], "wall_seconds": time.monotonic()-start}
    if status["status"] != "completed":
        result["error"] = status.get("error_message")
        return result
    video = client.get(f"/api/v1/jobs/{job}/video")
    video.raise_for_status()
    dest = root / f"{name}.mp4"
    dest.write_bytes(video.content)
    from sqlalchemy import text
    with client.app.state.engine.connect() as db:
        report = json.loads(db.execute(text("SELECT report_json FROM generation_outputs WHERE job_id=:id"),
                                       {"id": job}).scalar_one())
    (root / f"{name}-report.json").write_text(json.dumps(report, indent=2))
    result.update(video=str(dest), scenes=report["scene_count"], elapsed=report["elapsed_seconds"],
                  motions=[s["motion_kind"] for s in report["quality"]["audiovisual"]],
                  creative=report.get("creative_direction"))
    return result


def main():
    from fastapi.testclient import TestClient
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=[*SOURCES, "nand-transfer", "search-transfer"], action="append")
    args = parser.parse_args()
    root = Path("storage/product_first") / str(uuid4())
    root.mkdir(parents=True, mode=0o700)
    settings = Settings(storage_dir=root, database_url=f"sqlite:///{root / 'jobs.sqlite3'}", generation_enabled=True)
    sources = {**SOURCES, "nand-transfer": TRANSFER, "search-transfer": PARAPHRASE}
    results = {}
    with TestClient(create_app(settings)) as client:
        for name in args.case or SOURCES:
            results[name] = submit(client, root, name, sources[name])
            print(name, results[name]["status"], flush=True)
    (root / "summary.json").write_text(json.dumps(results, indent=2))
    print(root.resolve())


if __name__ == "__main__":
    main()
