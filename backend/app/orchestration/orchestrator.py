"""Developer entry point; deliberately separate from the public job API."""
from .assets import Assets
from .compiler import validate_recoveries
from .models import ExecutionPlan
from .registry import verify_snapshot
from .scheduler import run


async def execute_plan(plan, snapshot, storage, sources=None, cancel=None, on_progress=None):
    plan = ExecutionPlan.model_validate(plan.model_dump())
    verify_snapshot(snapshot)
    if snapshot.reference or plan.snapshot_id != snapshot.snapshot_id:
        raise ValueError("A current runtime snapshot is required")
    validate_recoveries(plan.tasks, plan.recoveries, plan.reviewed_alternatives)
    for task in plan.tasks:
        entry = snapshot.entries.get(task.request.capability)
        if (not entry or task.task_id != task.request.request_id or task.request.job_id != plan.job_id
                or task.resource != entry.resource or task.timeout_seconds > entry.timeout_seconds
                or task.max_attempts > min(entry.max_attempts, task.request.constraints.max_attempts, plan.limits.attempts)
                or (task.request.constraints.timeout_us is not None
                    and task.timeout_seconds * 1_000_000 > task.request.constraints.timeout_us)):
            raise ValueError("Task does not match registry policy")
    assets = Assets(storage, plan.run_id, plan.job_id, plan.limits)
    assets.task_outputs = {}
    for key, path in (sources or {}).items():
        assets.register_source(key, path)
    return await run(plan, snapshot, assets, cancel, on_progress=on_progress)
