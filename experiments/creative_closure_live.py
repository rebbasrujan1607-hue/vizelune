"""One explicitly authorized indexed direction request, through the job API.

The existing Phase 7 adapter disables SDK retries. No credential is written to
disk or included in output. The unique approval is consumed even on failure.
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
from backend.app.intelligence.creative_service import INDEXED_INSTRUCTIONS, indexed_direction_request
from backend.app.intelligence.general_direction import IndexedDirectorBrief
from backend.app.intelligence.models import IntelligenceInput
from backend.app.main import create_app
from backend.app.orchestration.registry import registry
from experiments.product_first_benchmarks import SOURCES, submit

APPROVAL = "creative_closure_nor_indexed_v1"
PHASE_CAP = 20_000_000
GLOBAL_CAP = 100_000_000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorize-single-request", action="store_true", required=True)
    parser.parse_args()
    from fastapi.testclient import TestClient

    for logger in ("openai", "httpx", "httpcore"):
        logging.getLogger(logger).setLevel(logging.WARNING)
    ledger = Path("storage/ai_budget.sqlite3").resolve()
    if not ledger.is_file() or ledger.is_symlink():
        raise SystemExit("Existing private budget ledger required.")
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        frozen = db.execute("SELECT frozen FROM controls WHERE id=1").fetchone()[0]
        rows = db.execute("""SELECT approval_id,scope,CASE WHEN status='settled' THEN cost ELSE reserved END
            FROM reservations WHERE status IN ('settled','reserved','uncertain')""").fetchall()
        used = db.execute("SELECT 1 FROM reservations WHERE approval_id=?", (APPROVAL,)).fetchone()
    phase = sum(n for key, _, n in rows if key.startswith(("product_first_", "creative_closure_")))
    global_used = sum(n for _, scope, n in rows if scope == "cinematic_upgrade")
    source = SOURCES["nor-gate"]
    data = IntelligenceInput(job_id=uuid4(), explanation=source, language="en-US")
    quote, _, _ = prepare(indexed_direction_request(data, registry()), output_type=IndexedDirectorBrief,
                          instructions=INDEXED_INSTRUCTIONS)
    if (frozen or used or quote.model != "gpt-6-luna"
            or quote.reserved_nanos > min(PHASE_CAP-phase, GLOBAL_CAP-global_used)):
        raise SystemExit("Budget or single-use authorization unavailable; no request sent.")
    key = subprocess.run(["security", "find-generic-password", "-s", "vizelune-openai", "-w"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    if key.returncode or not key.stdout.strip():
        raise SystemExit("Keychain credential unavailable; no request sent.")
    root = Path("storage/creative_closure") / ("live-" + str(uuid4()))
    root.mkdir(parents=True, mode=0o700)
    result = {"model": quote.model, "maximum_reserved_nanos": quote.reserved_nanos}
    try:
        with tempfile.TemporaryDirectory(prefix="vizelune-grant-") as temp:
            grant_path = Path(temp) / "grant.json"
            grant = CreativeGrant(source_digest=source_digest(source, ""), request_digest=quote.request_digest,
                                  approval_id=APPROVAL, max_request_nanos=quote.reserved_nanos, variant="indexed")
            fd = os.open(grant_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(grant.model_dump_json())
            os.environ["OPENAI_API_KEY"] = key.stdout.decode().strip()
            del key
            os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "1"
            os.environ["VIZELUNE_CREATIVE_GRANT"] = str(grant_path)
            os.environ["VIZELUNE_AI_LEDGER_PATH"] = str(ledger)
            settings = Settings(storage_dir=root, database_url=f"sqlite:///{root / 'jobs.sqlite3'}",
                                generation_enabled=True)
            with TestClient(create_app(settings)) as client:
                result.update(submit(client, root, "nor-gate-live", source))
            if result.get("status") == "failed":
                with sqlite3.connect(root / "jobs.sqlite3") as db:
                    row = db.execute("SELECT report_json FROM generation_outputs WHERE job_id=?",
                                     (result["job_id"],)).fetchone()
                    if row and row[0]:
                        report = json.loads(row[0])
                        result["diagnostics"] = report.get("creative_rejection") or report.get("creative_guidance")
    except Exception:
        result["error"] = "Local workflow failed; no retry performed."
    finally:
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
        os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        os.environ.pop("VIZELUNE_AI_LEDGER_PATH", None)
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        row = db.execute("""SELECT status,reserved,cost,input_tokens,cached_tokens,write_tokens,
            output_tokens,reasoning_tokens,provider_status,provider_error_code
            FROM reservations WHERE approval_id=?""", (APPROVAL,)).fetchone()
    result["ledger"] = dict(zip(("status", "reserved_nanos", "cost_nanos", "input_tokens", "cached_tokens",
        "write_tokens", "output_tokens", "reasoning_tokens", "provider_status", "provider_error_code"), row)) if row else None
    (root / "live-summary.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({"directory": str(root.resolve()), **result}), flush=True)


if __name__ == "__main__":
    main()
