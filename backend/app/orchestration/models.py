"""Bounded execution models, separate from the public interchange contracts."""
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, model_validator

from ..contracts.common import Model, SceneId
from ..contracts.engines import EngineRequest
from ..contracts.strategies import CapabilityId, Method
from ..decision.models import ReviewedAlternative

State = Literal["pending", "ready", "running", "succeeded", "failed", "blocked", "skipped", "cancelled"]
Failure = Literal["unsupported", "missing_dependency", "invalid_input", "missing_asset", "unsafe", "timeout",
                  "resource", "transient", "engine", "invalid_response", "validation", "render", "cancelled"]


class Limits(Model):
    concurrency: int = Field(default=2, ge=1, le=4)
    max_tasks: int = Field(default=100, ge=1, le=200)
    run_seconds: int = Field(default=600, ge=1, le=3600)
    disk_bytes: int = Field(default=1_000_000_000, ge=1, le=10_000_000_000)
    file_bytes: int = Field(default=150_000_000, ge=1024, le=500_000_000)
    result_bytes: int = Field(default=8_000_000, ge=1024, le=20_000_000)
    attempts: int = Field(default=2, ge=1, le=3)
    backoff_seconds: float = Field(default=0.1, ge=0, le=2)


class Dependency(Model):
    task_id: str
    kind: Literal["order", "data"] = "data"


class Invocation(Model):
    request: EngineRequest
    arguments: dict[str, Any] = Field(default_factory=dict)
    dependencies: list[Dependency] = Field(default_factory=list)
    required: bool = True
    standby: bool = False


class Task(Invocation):
    task_id: str
    scene_id: SceneId | None = None
    unresolved: list[str] = Field(default_factory=list)
    timeout_seconds: float = Field(gt=0, le=600)
    max_attempts: int = Field(ge=1, le=3)
    resource: str
    validation: list[str] = Field(default_factory=list)
    resolution: dict[str, Any] = Field(default_factory=dict)


class Recovery(Model):
    original: str
    replacement: str
    operation: str
    method: Method
    preserves_objective: bool
    rationale: str


class ExecutionPlan(Model):
    run_id: UUID
    job_id: UUID
    plan_id: str
    snapshot_id: str
    policy_version: str
    tasks: list[Task]
    recoveries: list[Recovery] = Field(default_factory=list)
    reviewed_alternatives: list[ReviewedAlternative] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    limits: Limits = Field(default_factory=Limits)


class Attempt(Model):
    number: int
    started_at: str
    completed_at: str
    elapsed_us: int
    failure: Failure | None = None
    retry_scheduled: bool = False
    peak_rss_bytes: int | None = None
    engine_us: int | None = None
    queue_us: int = 0
    validation: list[str] = Field(default_factory=list)


class TaskRecord(Model):
    task_id: str
    engine_id: str | None = None
    capability: str | None = None
    scene_id: SceneId | None = None
    required: bool = True
    resource: str | None = None
    timeout_seconds: float | None = None
    resolution: dict[str, Any] = Field(default_factory=dict)
    state: State = "pending"
    transitions: list[tuple[State, str]] = Field(default_factory=list)
    attempts: list[Attempt] = Field(default_factory=list)
    asset_ids: list[str] = Field(default_factory=list)
    failure: Failure | None = None
    reason: str | None = None
    recovered_by: str | None = None


class RunReport(Model):
    run_id: UUID
    job_id: UUID
    plan_id: str
    snapshot_id: str
    policy_version: str
    status: Literal["success", "partial", "failed", "cancelled", "unresolved"]
    tasks: dict[str, TaskRecord]
    assets: list[dict[str, Any]]
    dependencies: dict[str, list[Dependency]]
    recoveries: list[Recovery]
    elapsed_us: int
    peak_concurrency: int
    unresolved: list[str] = Field(default_factory=list)
    coverage_consequences: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def no_unfinished_success(self):
        if self.status == "success" and any(t.state not in ("succeeded", "skipped") for t in self.tasks.values()):
            raise ValueError("Successful run contains unfinished tasks")
        return self
