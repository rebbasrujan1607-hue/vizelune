"""Exercise normal HTTP submission in isolated local storage. No replay inputs.

Prepare an operator grant offline, then run the original with a securely loaded
credential and explicit live flag. The paraphrase runs locally without a grant.
"""
import argparse
import json
import os
import time
from pathlib import Path
from uuid import uuid4

from backend.app.ai.creative_authorization import CreativeGrant, source_digest
from backend.app.ai.service import prepare
from backend.app.core.config import Settings
from backend.app.intelligence.creative_service import INSTRUCTIONS, direction_request
from backend.app.intelligence.general_direction import DirectorBrief
from backend.app.intelligence.models import IntelligenceInput
from backend.app.main import create_app
from backend.app.orchestration.registry import registry
from experiments.luna_cinematic_lesson import source_job

ROOT = Path("storage/generalization_closure").resolve()
GRANT = ROOT / "creative-grant.json"
SOURCE_JOB = "83273bbb-9ec9-45d9-8b14-eaf4ec3de8b9"
PARAPHRASE = """# XOR Gate — Digital Electronics

## Concept
An XOR gate takes binary inputs A and B and produces output Y.

The output is high (1) when the inputs are different. The output is low (0) when the inputs are equal.

## Boolean Expression
Y = A XOR B = A'B + AB'

## Truth Table
| A | B | Y |
|---|---|---|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

## Working Explanation
When A = 0 and B = 0, the output is 0.

When A = 0 and B = 1, the output is 1.

When A = 1 and B = 0, the output is 1.

When A = 1 and B = 1, the output is 0.

## Example
An XOR gate can act as a two-input inequality detector: its output signals whether the bits differ.

## Learning Objectives
1. Define the XOR gate.
2. Explain its Boolean expression.
3. Explain every row of the truth table.
4. Demonstrate how input changes affect the output.
5. Explain one practical application."""


def prepare_grant(row):
    data = IntelligenceInput(job_id=uuid4(), explanation=row[0], instructions=row[1] or "", language="en-US")
    quote, _, _ = prepare(direction_request(data, registry()), output_type=DirectorBrief, instructions=INSTRUCTIONS)
    cap = 15_000_000
    if quote.model != "gpt-6-luna" or quote.reserved_nanos > cap:
        raise ValueError("Request exceeds the approved per request ceiling")
    grant = CreativeGrant(source_digest=source_digest(*row), request_digest=quote.request_digest,
                          approval_id="post_test1_closure_xor_v4", max_request_nanos=cap)
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(GRANT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(grant.model_dump_json())
    return {"model": quote.model, "maximum_reserved_usd": quote.reserved_nanos / 1e9,
            "per_request_cap_usd": cap / 1e9}


def submit(row, mode):
    from fastapi.testclient import TestClient
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    run = ROOT / (mode + "-" + str(uuid4()))
    run.mkdir(mode=0o700)
    if mode == "original":
        if not os.getenv("OPENAI_API_KEY") or os.getenv("VIZELUNE_ENABLE_LIVE_AI") != "1":
            raise ValueError("Secure live authorization is required")
        os.environ["VIZELUNE_CREATIVE_GRANT"] = str(GRANT)
        os.environ["VIZELUNE_AI_LEDGER_PATH"] = str(Path("storage/ai_budget.sqlite3").resolve())
    else:
        os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
        os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        os.environ.pop("OPENAI_API_KEY", None)
    settings = Settings(storage_dir=run, database_url=f"sqlite:///{run / 'jobs.sqlite3'}", generation_enabled=True)
    try:
        with TestClient(create_app(settings)) as client:
            response = client.post("/api/v1/jobs", files={"explanation": (None, row[0]), "instructions": (None, row[1])})
            response.raise_for_status()
            job = response.json()["job_id"]
            deadline = time.monotonic() + 900
            while time.monotonic() < deadline:
                result = client.get(f"/api/v1/jobs/{job}")
                result.raise_for_status()
                status = result.json()["status"]
                if status in ("completed", "failed", "cancelled"):
                    break
                time.sleep(2)
            else:
                raise TimeoutError("Local generation exceeded the review window")
            if status != "completed":
                return {"job": job, "status": status, "error": result.json().get("error_message"), "run": str(run)}
            video = client.get(f"/api/v1/jobs/{job}/video")
            video.raise_for_status()
            from sqlalchemy import text
            with create_app(settings).state.engine.connect() as db:
                report = json.loads(db.execute(text("SELECT report_json FROM generation_outputs WHERE job_id=:id"),
                                               {"id": job}).scalar_one())
            (run / "generation-report.json").write_text(json.dumps(report, indent=2))
            summary = {"job": job, "status": status, "run": str(run), "video": str(run / "videos" / job / "video.mp4"),
                       "scene_count": report["scene_count"], "motion_kinds": [x["motion_kind"] for x in report["quality"]["audiovisual"]],
                       "objective_metadata": len(report["quality"]["objective_metadata"]),
                       "creative_direction": report.get("creative_direction"), "seconds": report["elapsed_seconds"]}
            (run / "review-summary.json").write_text(json.dumps(summary, indent=2))
            return summary
    finally:
        os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
        os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        os.environ.pop("OPENAI_API_KEY", None)
        if mode == "original":
            GRANT.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    for flag in ("prepare", "original", "paraphrase", "local-original"):
        group.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()
    original = source_job(SOURCE_JOB)
    if args.prepare:
        result = prepare_grant(original)
    elif args.original:
        result = submit(original, "original")
    elif args.local_original:
        result = submit(original, "local-original")
    else:
        result = submit((PARAPHRASE, original[1]), "paraphrase")
    print(json.dumps(result))
    if result.get("status") not in (None, "completed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
