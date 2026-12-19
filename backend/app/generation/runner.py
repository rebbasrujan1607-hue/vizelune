import asyncio
import shutil
import time
from pathlib import Path
from uuid import UUID

from ..orchestration.orchestrator import execute_plan
from ..orchestration.registry import registry
from .delivery import deliver
from .intake import select_support
from .pipeline import GenerationError, build, plan_summary


async def generate(job_id, explanation, instructions, supporting, storage, cancel, progress):
    start = time.monotonic()
    snapshot = registry()
    from uuid import UUID
    await progress("intake", 2)
    supporting, intake_notes, images = await select_support(UUID(job_id), explanation, supporting, storage, snapshot, cancel)
    await progress("planning", 5)
    plan, execution, renders, validations = await asyncio.to_thread(
        build, UUID(job_id), explanation, instructions, supporting, snapshot, images)
    if cancel.is_set():
        raise asyncio.CancelledError()
    await progress("executing", 15)
    base = Path(storage).resolve() / "generation_runs" / job_id
    run_root = base / str(execution.run_id)
    try:
        async def task_progress(done, total):
            await progress("executing", 15 + round(65 * done / max(1, total)))
        used = {sid for t in execution.tasks if t.request.capability == "source_asset_specification"
                for sid in t.request.payload.source_ids}
        report, results = await execute_plan(execution, snapshot, base, sources={i["id"]: i["path"] for i in images if i["id"] in used},
                                             cancel=cancel, on_progress=task_progress)
        if cancel.is_set():
            raise asyncio.CancelledError()
        if report.status != "success" or any(k not in results for k in renders + validations):
            failed = sorted({r.capability for r in report.tasks.values() if r.state in ("failed", "blocked", "cancelled")})
            raise GenerationError("Local engine tasks did not complete: " + ", ".join(failed or ["unknown"]),
                                  report=plan_summary(plan))
        await progress("assembling", 85)
        media = await deliver(job_id, storage, run_root, report, results, renders, cancel)
        coverage = [{"objective_id": r.objective_id, "state": r.state, "scene_ids": r.scene_ids}
                    for r in plan.decision.coverage]
        summary = plan_summary(plan)
        for scene, validation in zip(summary["scenes"], validations):
            scene["validation"] = results[validation]["data"]["report"]["state"]
            scene["source_assets"] = [sid for t in execution.tasks if t.scene_id == scene["id"]
                and t.request.capability == "source_asset_specification" for sid in t.request.payload.source_ids]
        return {**summary, "media": media, "coverage": coverage, "scene_count": len(renders),
                "validation": "passed_structural", "subtitle_timing": "estimated",
                "elapsed_seconds": round(time.monotonic() - start, 3),
                "execution_metrics": {"tasks": len(report.tasks), "peak_concurrency": report.peak_concurrency,
                    "elapsed_us": report.elapsed_us, "peak_worker_rss_bytes": max(
                        (a.peak_rss_bytes or 0 for t in report.tasks.values() for a in t.attempts), default=0)},
                "limitations": plan.limitations, "supporting_sources": len(supporting), "intake_notes": intake_notes}
    finally:
        if run_root.exists():
            shutil.rmtree(run_root)
        try:
            base.rmdir()
        except OSError:
            pass
