"""Bounded DAG execution. Data dependencies require validated, published outputs."""
import asyncio
import time

from .dependencies import ordered, resolve
from .executor import execute
from .failures import can_retry, classify
from .models import Attempt, RunReport, TaskRecord
from .resources import Resources
from .tracking import now, transition, write_report

TERMINAL = {"succeeded", "failed", "blocked", "skipped", "cancelled"}


async def run(plan, snapshot, assets, cancel=None, executor=execute, on_progress=None):
    if snapshot.reference or plan.snapshot_id != snapshot.snapshot_id:
        raise ValueError("Execution requires the matching live snapshot")
    if len(plan.tasks) > plan.limits.max_tasks:
        raise ValueError("Task count exceeds limit")
    order = ordered(plan.tasks)
    tasks = {t.task_id: t for t in plan.tasks}
    records = {key: TaskRecord(task_id=key, engine_id=tasks[key].request.engine_id,
        capability=tasks[key].request.capability, scene_id=tasks[key].scene_id,
        required=tasks[key].required, resource=tasks[key].resource,
        timeout_seconds=tasks[key].timeout_seconds, resolution=tasks[key].resolution) for key in order}
    results = {}
    resources = Resources(plan.limits.concurrency)
    start = time.monotonic()
    running = {}
    recovery = {r.original: r for r in plan.recoveries}
    standby = {t.task_id for t in plan.tasks if t.standby}
    if len(recovery) != len(plan.recoveries) or any(r.replacement not in standby for r in recovery.values()):
        raise ValueError("Invalid recovery graph")

    async def perform(key):
        task, record = tasks[key], records[key]
        transition(record, "running")
        for n in range(1, task.max_attempts + 1):
            timestamp, tick = now(), time.monotonic_ns()
            failure, evidence, rss, engine_us, queue_us = None, [], None, None, 0
            try:
                args = resolve(task.arguments, results)
                async with resources.reserve(task.resource):
                    queue_us = (time.monotonic_ns() - tick) // 1000
                    timestamp, tick = now(), time.monotonic_ns()
                    result = await executor(task, args, assets, n, snapshot, plan.limits)
                evidence, rss = result.get("validation", []), result.get("peak_rss")
                engine_us = result.get("engine_us")
            except asyncio.CancelledError:
                record.attempts.append(Attempt(number=n, started_at=timestamp, completed_at=now(),
                    elapsed_us=(time.monotonic_ns()-tick)//1000, failure="cancelled"))
                transition(record, "cancelled", "Execution cancelled")
                raise
            except Exception as exc:
                failure = classify(exc)
            record.attempts.append(Attempt(number=n, started_at=timestamp, completed_at=now(),
                elapsed_us=(time.monotonic_ns()-tick)//1000, failure=failure,
                validation=evidence, peak_rss_bytes=rss, engine_us=engine_us, queue_us=queue_us))
            if failure is None:
                results[key] = result
                record.asset_ids = assets.task_outputs.get(key, [])
                transition(record, "succeeded")
                return
            if can_retry(failure, n, task, plan.limits, snapshot.entries[task.request.capability]):
                record.attempts[-1].retry_scheduled = True
                try:
                    await asyncio.sleep(min(plan.limits.backoff_seconds * (2 ** (n-1)), 2))
                except asyncio.CancelledError:
                    transition(record, "cancelled", "Retry cancelled")
                    raise
                continue
            record.failure = failure
            transition(record, "failed", failure)
            return

    def usable(dep):
        record = records[dep.task_id]
        if record.state == "succeeded":
            return True
        if record.recovered_by and dep.kind == "order":
            return records[record.recovered_by].state == "succeeded"
        return False

    cancelled = False
    try:
        while True:
            if (cancel and cancel.is_set()) or time.monotonic()-start >= plan.limits.run_seconds:
                cancelled = True
                break
            for key in order:
                task, record = tasks[key], records[key]
                if record.state != "pending" or key in running or task.standby:
                    continue
                if task.unresolved:
                    transition(record, "blocked", "Operational input is unresolved")
                    continue
                deps = task.dependencies
                if any(records[d.task_id].state not in TERMINAL for d in deps):
                    continue
                if any(records[d.task_id].recovered_by and
                       records[records[d.task_id].recovered_by].state not in TERMINAL for d in deps):
                    continue
                if any(not usable(d) and (d.kind == "data" or tasks[d.task_id].required) for d in deps):
                    transition(record, "blocked", "Required dependency did not produce valid output")
                    continue
                if len(running) >= plan.limits.concurrency:
                    break
                transition(record, "ready")
                running[key] = asyncio.create_task(perform(key))
            if not running:
                if any(r.state == "pending" and k not in standby for k, r in records.items()):
                    continue
                break
            done, _ = await asyncio.wait(running.values(), timeout=0.1, return_when=asyncio.FIRST_COMPLETED)
            for key in sorted(k for k, v in running.items() if v in done):
                future = running.pop(key)
                await future
                if on_progress:
                    await on_progress(sum(r.state in TERMINAL for r in records.values()), len(records))
                if (records[key].state == "failed" and key in recovery
                        and records[key].failure in {"engine", "render", "timeout", "transient",
                                                     "missing_dependency", "unsupported", "validation"}):
                    replacement = recovery[key].replacement
                    if records[replacement].state == "pending":
                        transition(records[replacement], "ready")
                        records[key].recovered_by = replacement
                        standby.remove(replacement)
                        running[replacement] = asyncio.create_task(perform(replacement))
    except asyncio.CancelledError:
        cancelled = True
    finally:
        if running:
            for future in running.values():
                future.cancel()
            await asyncio.gather(*running.values(), return_exceptions=True)
        for key, record in records.items():
            if record.state == "pending":
                transition(record, "cancelled" if cancelled else "skipped",
                           "Run cancelled or timed out" if cancelled else "Unused recovery task")
            elif record.state == "ready":
                transition(record, "cancelled", "Run cancelled")
    states = [r.state for r in records.values()]
    if cancelled:
        status = "cancelled"
    elif plan.unresolved:
        status = "partial" if "succeeded" in states else "unresolved"
    elif all(s in {"succeeded", "skipped"} for s in states):
        status = "success"
    elif "succeeded" in states:
        status = "partial"
    else:
        status = "failed"
    consequences = [f"{key}: reviewed alternative {r.recovered_by} "
                    f"{records[r.recovered_by].state}; original output unavailable"
                    for key, r in records.items() if r.recovered_by]
    report = RunReport(run_id=plan.run_id, job_id=plan.job_id, plan_id=plan.plan_id,
        snapshot_id=snapshot.snapshot_id, policy_version=plan.policy_version, status=status, tasks=records,
        assets=list(assets.records.values()), dependencies={k: t.dependencies for k, t in tasks.items()},
        recoveries=[r.model_copy(update={"rationale": "Reviewed Phase 5 alternative"}) for r in plan.recoveries],
        elapsed_us=int((time.monotonic()-start)*1_000_000),
        peak_concurrency=resources.peak, unresolved=plan.unresolved, coverage_consequences=consequences)
    write_report(assets.root, report)
    return report, results
