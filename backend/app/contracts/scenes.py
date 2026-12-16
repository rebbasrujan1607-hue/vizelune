"""Universal scene requirements and dependency plans."""
from typing import Literal
from uuid import UUID

from pydantic import Field, StrictBool, model_validator

from .common import (
    AssetId, ConceptId, Contract, ContributionId, EngineId, Model, ObjectiveId,
    Offset, PlanId, SafeInt, SceneId, StrategyId, Text, identifier,
)
from .strategies import CapabilityId

OutputKind = Literal["specification", "asset", "report", "decision", "metadata"]
Category = Literal[
    "factual_accuracy", "mathematical_correctness", "programming_correctness",
    "simulation_correctness", "concept_coverage", "source_consistency",
    "narration_quality", "subtitle_consistency", "visual_quality",
    "timing_consistency", "composition_quality",
]


class Criterion(Model):
    category: Category
    criterion: Text


class VisualRequirement(Model):
    kind: Literal["diagram", "state_diagram", "graph", "chart", "animation", "source", "text", "other"]
    description: Text
    source_asset_ids: list[AssetId] = Field(default_factory=list)


class NarrationRequirement(Model):
    language: str = Field(min_length=1, max_length=35)
    content_requirements: list[Text] = Field(min_length=1)


class SubtitleRequirement(Model):
    language: str = Field(min_length=1, max_length=35)
    match_narration: StrictBool = True


class Contribution(Model):
    contribution_id: ContributionId
    engine_id: EngineId
    capability: CapabilityId
    input_refs: list[AssetId | ConceptId] = Field(default_factory=list)
    output_kind: OutputKind
    required: StrictBool = True
    dependency_ids: list[ContributionId] = Field(default_factory=list)


class SceneTiming(Model):
    policy: Literal["content_driven"] = "content_driven"
    planned_estimate_us: SafeInt | None = None
    minimum_us: SafeInt | None = None
    maximum_us: SafeInt | None = None
    measured_duration_us: SafeInt | None = None
    measurement_asset_id: AssetId | None = None

    @model_validator(mode="after")
    def bounds(self):
        if self.minimum_us is not None and self.maximum_us is not None and self.minimum_us > self.maximum_us:
            raise ValueError("minimum duration exceeds maximum")
        for value in (self.planned_estimate_us, self.measured_duration_us):
            if value is not None and ((self.minimum_us is not None and value < self.minimum_us)
                                      or (self.maximum_us is not None and value > self.maximum_us)):
                raise ValueError("duration outside bounds")
        if (self.measured_duration_us is None) != (self.measurement_asset_id is None):
            raise ValueError("measured duration and measurement asset must appear together")
        return self


class SceneSpec(Contract):
    scene_id: SceneId
    concept_ids: list[ConceptId] = Field(min_length=1)
    strategy_ids: list[StrategyId] = Field(min_length=1)
    objective_ids: list[ObjectiveId] = Field(min_length=1)
    purpose: Text
    content_requirements: list[Text] = Field(min_length=1)
    visual_requirements: list[VisualRequirement] = Field(default_factory=list)
    narration: NarrationRequirement | None = None
    subtitles: SubtitleRequirement | None = None
    contributions: list[Contribution] = Field(default_factory=list)
    source_asset_ids: list[AssetId] = Field(default_factory=list)
    dependency_ids: list[SceneId] = Field(default_factory=list)
    order: SafeInt | None = None
    timing: SceneTiming
    validation_requirements: list[Criterion] = Field(min_length=1)
    lifecycle: Literal["planned", "resolved"]


ReferenceKind = Literal["concept", "strategy", "scene", "asset", "source", "objective", "request", "issue", "timeline"]


class UnresolvedReference(Model):
    kind: ReferenceKind
    id: str
    reason: Text

    @model_validator(mode="after")
    def valid_id(self):
        from .common import KeyPattern
        prefixes = {"concept": "con_", "strategy": "str_", "scene": "scene_", "asset": "asset_",
                    "source": "src_", "objective": "obj_", "request": "req_", "issue": "issue_",
                    "timeline": "timeline_"}
        prefix = prefixes[self.kind]
        if not self.id.startswith(prefix) or not KeyPattern.fullmatch(self.id[len(prefix):]):
            raise ValueError("unresolved identifier does not match its kind")
        return self


class ScenePlan(Contract):
    plan_id: PlanId
    job_id: UUID
    lifecycle: Literal["draft", "resolved"]
    scenes: list[SceneSpec] = Field(min_length=1)
    unresolved_references: list[UnresolvedReference] = Field(default_factory=list)
    constraints: list[Text] = Field(default_factory=list)
