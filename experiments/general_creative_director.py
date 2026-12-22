"""One explicitly authorized Luna direction; offline inspection and rendering are separate."""
import argparse
import asyncio
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService, prepare
from backend.app.generation.pipeline import build
from backend.app.generation.runner import generate
from backend.app.intelligence.general_direction import DirectorBrief, LessonDirection
from backend.app.intelligence.models import IntelligenceInput
from backend.app.orchestration.registry import registry
from backend.app.intelligence.creative_service import (
    INSTRUCTIONS, REVIEW_INSTRUCTIONS, CreativeReview, direction_catalog, direction_request,
    execute_direction, execute_review, review_request,
)
from experiments.luna_cinematic_lesson import source_job

ROOT = Path("storage/general_creative_review")
LEDGER = Path("storage/ai_budget.sqlite3")
APPROVAL = "general_creative_xor_v2"
CAP = 15_000_000  # $0.015 maximum reservation for this single attempt
REVIEW_APPROVAL = "general_creative_review_v1"
REVIEW_CAP = 4_000_000


def input_for(row):
    return IntelligenceInput(job_id=uuid4(), explanation=row[0], instructions=row[1] or "", language="en-US")


def catalog(row):
    return direction_catalog(input_for(row), registry())


def request_for(row):
    return direction_request(input_for(row), registry())


def ledger_summary(approval=APPROVAL):
    with sqlite3.connect(LEDGER.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("SELECT scope,status,COUNT(*),SUM(CASE WHEN status='settled' THEN cost ELSE reserved END) "
                          "FROM reservations WHERE status IN ('settled','reserved','uncertain') GROUP BY scope,status").fetchall()
        frozen = db.execute("SELECT frozen FROM controls WHERE id=1").fetchone()[0]
        used = db.execute("SELECT 1 FROM reservations WHERE approval_id=?", (approval,)).fetchone() is not None
    return {"rows": rows, "frozen": frozen, "approval_used": used}


async def live(row):
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("Credential unavailable")
    state = ledger_summary()
    spent = sum(r[3] for r in state["rows"] if r[0] == "cinematic_upgrade")
    if state["frozen"] or state["approval_used"] or spent + CAP > 100_000_000:
        raise ValueError("Budget or single use authorization unavailable")
    req = request_for(row)
    quote, _, _ = prepare(req, output_type=DirectorBrief, instructions=INSTRUCTIONS)
    if quote.model != "gpt-6-luna" or quote.reserved_nanos > CAP:
        raise ValueError("Request exceeds approved reservation")
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=APPROVAL,
                             request_digest=quote.request_digest, max_request_nanos=CAP)
    direction, result = await execute_direction(input_for(row), registry(),
        SemanticService(Ledger(LEDGER), OpenAIProvider(), live_enabled=True), auth, grouped=False)
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = {"model": result.model, "reservation_id": result.reservation_id,
            "cost_nanos": result.estimated_cost_nanos, "source": row, "direction": direction.model_dump()}
    fd = os.open(ROOT / "direction.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
    # Validate adapter compatibility before any rendering. No further provider calls.
    build(uuid4(), *row, [], registry(), general_direction=direction)
    return {"state": "validated", "model": result.model, "cost_nanos": result.estimated_cost_nanos}


async def render(row, authored_job=None, reviewed_narration=False):
    data = json.loads((ROOT / "direction.json").read_text())
    if list(row) != data["source"] or data["model"] != "gpt-6-luna":
        raise ValueError("Saved direction does not match source")
    with sqlite3.connect(LEDGER.resolve().as_uri() + "?mode=ro", uri=True) as db:
        record = db.execute("SELECT cost,input_tokens,output_tokens,reasoning_tokens FROM reservations "
                            "WHERE id=? AND approval_id=? AND status='settled' AND model='gpt-6-luna'",
                            (data["reservation_id"], APPROVAL)).fetchone()
    if not record:
        raise ValueError("No settled direction")
    direction = LessonDirection.model_validate(data["direction"])
    legacy = None
    if authored_job:
        from experiments.creative_luna_director import load
        original, saved, _ = load(authored_job)
        if list(original) != list(row):
            raise ValueError("Authored direction does not match source")
        legacy = saved.direction
    if reviewed_narration:
        if not legacy:
            raise ValueError("Reviewed narration requires the authored scene adapter")
        review = json.loads((ROOT / "semantic-review.json").read_text())
        with sqlite3.connect(LEDGER.resolve().as_uri() + "?mode=ro", uri=True) as db:
            settled = db.execute("SELECT 1 FROM reservations WHERE id=? AND approval_id=? AND status='settled'",
                                 (review["reservation_id"], REVIEW_APPROVAL)).fetchone()
        if not settled:
            raise ValueError("No settled review")
        from backend.app.intelligence.creative_service import revise_authored_narration
        # Manually reviewed corrections to this particular saved lesson, not a
        # rule used for other subjects or future requests.
        legacy = revise_authored_narration(legacy, [
            ("Y stays one.", "Y is one."),
            ("the output stays at one.", "the output is one."),
        ])
    async def progress(stage, percent):
        pass
    job = str(uuid4())
    report = await generate(job, *row, [], ROOT, asyncio.Event(), progress,
                            creative_direction=legacy, general_direction=direction)
    report["direction_mode"] = "authored_domain_adapter" if legacy else "general_compiler"
    report["reviewed_narration"] = reviewed_narration
    report["direction_reservation_id"] = data["reservation_id"]
    (ROOT / (job + ".json")).write_text(json.dumps(report, indent=2, default=str))
    return {"video": str((ROOT / "videos" / job / "video.mp4").resolve()),
            "elapsed_seconds": report["elapsed_seconds"], "scenes": report["scene_count"], "usage": record}


async def review_live(row, source_id):
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("Credential unavailable")
    from experiments.creative_luna_director import load
    original, legacy, _ = load(source_id)
    saved = json.loads((ROOT / "direction.json").read_text())
    if list(original) != list(row) or saved["source"] != list(row):
        raise ValueError("Source mismatch")
    direction = LessonDirection.model_validate(saved["direction"])
    plan, execution, _, _ = build(uuid4(), *row, [], registry(),
                                  creative_direction=legacy.direction, general_direction=direction)
    scenes = {t.scene_id: t.request.payload.content for t in execution.tasks
              if t.request.capability == "narration_specification"}
    by_source = {c: scenes[s.scene_id] for s in plan.decision.bundle.scene_plan.scenes for c in s.concept_ids}
    scripts = [by_source[i["concept_id"]] for i in catalog(row)]
    req = review_request(input_for(row), registry(), scripts)
    quote, _, _ = prepare(req, output_type=CreativeReview, instructions=REVIEW_INSTRUCTIONS)
    state = ledger_summary(REVIEW_APPROVAL)
    spent = sum(r[3] for r in state["rows"] if r[0] == "cinematic_upgrade")
    if (state["frozen"] or state["approval_used"] or spent + REVIEW_CAP > 100_000_000
            or quote.model != "gpt-6-luna" or quote.reserved_nanos > REVIEW_CAP):
        raise ValueError("Review budget unavailable")
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=REVIEW_APPROVAL,
                             request_digest=quote.request_digest, max_request_nanos=REVIEW_CAP)
    result = await execute_review(req, SemanticService(Ledger(LEDGER), OpenAIProvider(), live_enabled=True), auth)
    fd = os.open(ROOT / "semantic-review.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        json.dump({"reservation_id": result.reservation_id, "cost_nanos": result.estimated_cost_nanos,
                   "review": result.output.model_dump()}, out, indent=2)
    return {"model": result.model, "cost_nanos": result.estimated_cost_nanos,
            "findings": len(result.output.findings), "verification": "unverified"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-job", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    for flag in ("inspect", "live", "render", "review-live"):
        group.add_argument("--" + flag, action="store_true")
    parser.add_argument("--preserve-authored", action="store_true",
                        help="Replay a matching saved specialized direction with general guidance")
    parser.add_argument("--reviewed-narration", action="store_true",
                        help="Apply the locally reviewed corrections from the saved text review")
    args = parser.parse_args()
    row = source_job(args.source_job)
    try:
        if args.inspect:
            req = request_for(row)
            quote, _, _ = prepare(req, output_type=DirectorBrief, instructions=INSTRUCTIONS)
            result = {"scenes": len(catalog(row)), "reserved_nanos": quote.reserved_nanos,
                      "ledger": ledger_summary()}
        elif args.live:
            result = asyncio.run(live(row))
        elif args.review_live:
            result = asyncio.run(review_live(row, args.source_job))
        else:
            result = asyncio.run(render(row, args.source_job if args.preserve_authored else None,
                                        args.reviewed_narration))
        print(json.dumps(result))
    except Exception as exc:
        # Do not print provider text, source content, or credentials.
        print(json.dumps({"state": "failed", "category": getattr(exc, "code", type(exc).__name__)}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
