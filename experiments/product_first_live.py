"""One operator-authorized NOR direction request; never retries.

Run only with explicit phase spending authorization. The fixed approval ID is
single use in the existing durable ledger, including on ambiguous failures.
"""
import argparse
import json
import logging
import os
import sqlite3
import subprocess
import tempfile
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
from experiments.product_first_benchmarks import SOURCES, submit

FIRST_APPROVAL = "product_first_nor_v1"
REPLACEMENT_APPROVAL = "product_first_nor_replacement_v1"
CAP = 20_000_000  # $0.02, in nanodollars


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--authorize-single-nor", action="store_true")
    group.add_argument("--authorize-replacement-nor", action="store_true")
    args = parser.parse_args()
    approval = REPLACEMENT_APPROVAL if args.authorize_replacement_nor else FIRST_APPROVAL
    from fastapi.testclient import TestClient
    for logger in ("openai", "httpx", "httpcore"):
        logging.getLogger(logger).setLevel(logging.WARNING)
    ledger = Path("storage/ai_budget.sqlite3").resolve()
    if not ledger.is_file() or ledger.is_symlink():
        raise SystemExit("Existing private budget ledger required.")
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        frozen = db.execute("SELECT frozen FROM controls WHERE id=1").fetchone()[0]
        rows = db.execute("SELECT approval_id,scope,status,CASE WHEN status='settled' THEN cost ELSE reserved END "
                          "FROM reservations WHERE status IN ('settled','reserved','uncertain')").fetchall()
        used = db.execute("SELECT 1 FROM reservations WHERE approval_id=?", (approval,)).fetchone()
        first = db.execute("SELECT status FROM reservations WHERE approval_id=?", (FIRST_APPROVAL,)).fetchone()
    phase = sum(r[3] for r in rows if r[0].startswith("product_first_"))
    global_used = sum(r[3] for r in rows if r[1] == "cinematic_upgrade")
    if (frozen or used or phase >= CAP or global_used >= 100_000_000
            or (args.authorize_replacement_nor and (not first or first[0] != "settled"))):
        raise SystemExit("Budget or single-use authorization unavailable.")
    source = SOURCES["nor-gate"]
    data = IntelligenceInput(job_id=uuid4(), explanation=source, language="en-US")
    quote, _, _ = prepare(direction_request(data, registry()), output_type=DirectorBrief, instructions=INSTRUCTIONS)
    if quote.model != "gpt-6-luna" or quote.reserved_nanos > min(CAP-phase, 100_000_000-global_used):
        raise SystemExit("Conservative reservation exceeds the authorized budget.")
    key = subprocess.run(["security", "find-generic-password", "-s", "vizelune-openai", "-w"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    if key.returncode or not key.stdout.strip():
        raise SystemExit("Keychain credential unavailable; no request sent.")
    root = Path("storage/product_first").resolve() / ("live-" + str(uuid4()))
    root.mkdir(parents=True, mode=0o700)
    result = {"model": quote.model, "maximum_reserved_usd": quote.reserved_nanos / 1e9}
    # Preserve the validated decision privately before local rendering. This
    # avoids another paid request if an unrelated renderer fails.
    from backend.app.intelligence import creative_service
    original_direction = creative_service.execute_direction

    async def capture_direction(*a, **kw):
        direction, usage = await original_direction(*a, **kw)
        fd = os.open(root / "validated-direction.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(direction.model_dump_json())
        return direction, usage

    creative_service.execute_direction = capture_direction
    try:
        with tempfile.TemporaryDirectory(prefix="vizelune-grant-") as temp:
            grant_path = Path(temp) / "grant.json"
            grant = CreativeGrant(source_digest=source_digest(source, ""), request_digest=quote.request_digest,
                                  approval_id=approval, max_request_nanos=quote.reserved_nanos)
            fd = os.open(grant_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(grant.model_dump_json())
            os.environ["OPENAI_API_KEY"] = key.stdout.decode().strip()
            del key
            os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "1"
            os.environ["VIZELUNE_CREATIVE_GRANT"] = str(grant_path)
            os.environ["VIZELUNE_AI_LEDGER_PATH"] = str(ledger)
            settings = Settings(storage_dir=root, database_url=f"sqlite:///{root / 'jobs.sqlite3'}", generation_enabled=True)
            with TestClient(create_app(settings)) as client:
                result.update(submit(client, root, "nor-gate-live", source))
    except Exception:
        result["error"] = "Local workflow failed; inspect sanitized ledger status. No retry performed."
    finally:
        creative_service.execute_direction = original_direction
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
        os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        os.environ.pop("VIZELUNE_AI_LEDGER_PATH", None)
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        row = db.execute("SELECT status,reserved,cost,input_tokens,cached_tokens,write_tokens,output_tokens,"
                         "reasoning_tokens,provider_status,provider_error_code FROM reservations WHERE approval_id=?",
                         (approval,)).fetchone()
    result["ledger"] = dict(zip(("status", "reserved_nanos", "cost_nanos", "input_tokens", "cached_tokens",
        "write_tokens", "output_tokens", "reasoning_tokens", "provider_status", "provider_error_code"), row)) if row else None
    (root / "live-summary.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({"directory": str(root), **result}), flush=True)


if __name__ == "__main__":
    main()
