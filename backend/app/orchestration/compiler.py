"""Compile Phase 5 scene contributions and explicitly authored operational inputs."""
from ..contracts.engines import BINDINGS, EngineRequest
from ..contracts.consistency import validate_bundle
from .adapters import ARGUMENTS
from .dependencies import ordered
from .models import Dependency, ExecutionPlan, Limits, Task
from ..decision.policy import load_policy


def compile_plan(decision, snapshot, invocations, run_id, limits=None, extras=(), recoveries=()):
    from .registry import validate_snapshot
    validate_snapshot(snapshot)
    limits = limits or Limits()
    if not decision.structurally_valid or not decision.bundle or not decision.bundle.scene_plan:
        raise ValueError("A structurally valid draft scene plan is required")
    bundle = decision.bundle
    if validate_bundle(bundle):
        raise ValueError("Invalid contract bundle")
    if decision.capability_snapshot_id and decision.capability_snapshot_id != snapshot.snapshot_id:
        raise ValueError("Decision and execution snapshots differ")
    tasks, missing, scene_caps = [], [
        "Decision requirement unresolved: " + (u.concept_id or "plan") + "/" + u.assistance
        for u in decision.unresolved
    ], {}
    scenes = bundle.scene_plan.scenes
    for scene in scenes:
        for contribution in scene.contributions:
            key = (scene.scene_id, contribution.capability)
            invocation = invocations.get(key)
            if invocation is None:
                if contribution.required:
                    missing.append("Missing operational input: " + scene.scene_id + "/" + contribution.capability)
                continue
            scene_caps[key] = invocation.request.request_id
    for scene in scenes:
        for contribution in scene.contributions:
            key = (scene.scene_id, contribution.capability)
            if key not in scene_caps:
                continue
            inv = invocations[key]
            if inv.request.capability != contribution.capability:
                raise ValueError("Invocation capability mismatch")
            if not set(inv.request.concept_ids) <= set(scene.concept_ids):
                raise ValueError("Invocation concepts do not belong to the scene")
            deps = list(inv.dependencies)
            unresolved_deps = []
            by_id = {c.contribution_id: c for c in scene.contributions}
            for dep in contribution.dependency_ids:
                prior = by_id[dep]
                prior_id = scene_caps.get((scene.scene_id, prior.capability))
                if prior_id:
                    deps.append(Dependency(task_id=prior_id, kind="order"))
                elif prior.required:
                    unresolved_deps.append("Missing prerequisite contribution: " + prior.capability)
            for prior_scene in scene.dependency_ids:
                for c in next(s for s in scenes if s.scene_id == prior_scene).contributions:
                    prior_id = scene_caps.get((prior_scene, c.capability))
                    if prior_id:
                        deps.append(Dependency(task_id=prior_id, kind="order"))
                    elif c.required:
                        unresolved_deps.append("Missing prerequisite scene contribution: " + c.capability)
            task = _task(inv, scene.scene_id, contribution.required, deps, bundle.job_id, snapshot, limits)
            task.unresolved.extend(unresolved_deps)
            tasks.append(task)
    for inv in extras:
        if len(inv.request.scene_ids) != 1 or inv.request.scene_ids[0] not in {s.scene_id for s in scenes}:
            raise ValueError("Extra task must identify an existing scene")
        scene = next(s for s in scenes if s.scene_id == inv.request.scene_ids[0])
        if not set(inv.request.concept_ids) <= set(scene.concept_ids):
            raise ValueError("Extra task concepts do not belong to the scene")
        tasks.append(_task(inv, inv.request.scene_ids[0], inv.required, inv.dependencies, bundle.job_id, snapshot, limits))
    if len(tasks) > limits.max_tasks:
        raise ValueError("Task count exceeds limit")
    for task in tasks:
        if task.required and not task.standby:
            missing.extend(task.task_id + ": " + item for item in task.unresolved)
    ordered(tasks)
    validate_recoveries(tasks, recoveries, decision.recovery_options)
    return ExecutionPlan(run_id=run_id, job_id=bundle.job_id, plan_id=bundle.scene_plan.plan_id,
                         snapshot_id=snapshot.snapshot_id, policy_version=decision.policy_version,
                         tasks=tasks, recoveries=list(recoveries), reviewed_alternatives=decision.recovery_options,
                         limits=limits, unresolved=missing)


def validate_recoveries(tasks, recoveries, reviewed_alternatives):
    by_id = {t.task_id: t for t in tasks}
    policy = load_policy()
    used = set()
    for recovery in recoveries:
        a, b = by_id.get(recovery.original), by_id.get(recovery.replacement)
        if (not a or not b or a.standby or not b.standby or b.dependencies or a.scene_id != b.scene_id
                or recovery.original in used or recovery.replacement in used or not recovery.preserves_objective
                or recovery.method not in policy.fallbacks.get(recovery.operation, [])
                or policy.operations[recovery.operation].capability != a.request.capability
                or b.request.capability not in {policy.operations[o].capability
                                               for o in policy.methods[recovery.method].operations}
                or not any(o.concept_id in a.request.concept_ids and o.operation == recovery.operation
                           and o.method == recovery.method and o.preserves_objective and o.rationale == recovery.rationale
                           for o in reviewed_alternatives)):
            raise ValueError("Recovery lacks a matching reviewed decision")
        used.update((a.task_id, b.task_id))
    if any(t.standby and t.task_id not in used for t in tasks):
        raise ValueError("Unassigned standby task")


def _task(inv, scene_id, required, deps, job, snapshot, limits):
    from .dependencies import references
    from .resolution import resolve_capability
    req = EngineRequest.model_validate(inv.request.model_dump())
    cap = req.capability
    if req.job_id != job or (req.scene_ids and req.scene_ids != [scene_id]) or cap not in snapshot.entries:
        raise ValueError("Invalid invocation ownership or capability")
    if cap not in ARGUMENTS:
        raise ValueError("No registered adapter")
    entry = snapshot.entries[cap]
    unique = {}
    for dep in deps:
        if dep.task_id not in unique or dep.kind == "data":
            unique[dep.task_id] = dep
    deps = [unique[k] for k in sorted(unique)]
    req = req.model_copy(update={"scene_ids": [scene_id], "dependency_request_ids": [d.task_id for d in deps]})
    req = EngineRequest.model_validate(req.model_dump())
    model = ARGUMENTS[cap]
    fields = model.model_fields
    unresolved = ["Missing argument: " + name for name, field in fields.items()
                  if field.is_required() and name not in inv.arguments]
    resolution = resolve_capability(req, snapshot)
    if not resolution["selected"]:
        unresolved.append(resolution["rationale"])
    if set(inv.arguments) - set(fields):
        unresolved.append("Unknown operational arguments")
    timeout = min(entry.timeout_seconds, limits.run_seconds)
    if req.constraints.timeout_us is not None:
        if req.constraints.timeout_us == 0:
            unresolved.append("Execution timeout must be positive")
        else:
            timeout = min(timeout, req.constraints.timeout_us / 1_000_000)
    if not list(references(inv.arguments)) and not unresolved:
        try:
            model.model_validate(inv.arguments)
        except ValueError:
            unresolved.append("Invalid operational arguments")
    return Task(task_id=req.request_id, request=req, arguments=inv.arguments, dependencies=deps, required=required,
                scene_id=scene_id, timeout_seconds=timeout,
                max_attempts=min(entry.max_attempts, limits.attempts, req.constraints.max_attempts), resource=entry.resource,
                validation=entry.validation, standby=inv.standby, unresolved=unresolved, resolution=resolution)
