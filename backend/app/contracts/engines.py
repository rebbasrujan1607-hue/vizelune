"""Typed envelopes for future engine communication; no dispatch or execution."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StrictBool, model_validator

from .common import (
    AssetId, ConceptId, Contract, EngineId, IssueId, Key, Model, RequestId,
    SafeInt, SceneId, SourceId, TargetRef, Text, TimelineId, TraceId, ValidationId,
)
from .concepts import CodeContent, DataTable, MathContent
from .scenes import Criterion, OutputKind
from .strategies import CapabilityId


class ReferencePayload(Model):
    kind: Literal["references"]
    references: list[TargetRef] = Field(default_factory=list)
    source_ids: list[SourceId] = Field(default_factory=list)
    requirements: list[Text] = Field(default_factory=list)


class MathPayload(Model):
    kind: Literal["mathematics"]
    expressions: list[MathContent] = Field(min_length=1)
    requested_operations: list[Text] = Field(min_length=1)


class CodePayload(Model):
    kind: Literal["code"]
    code: CodeContent
    inputs: list[DataTable] = Field(default_factory=list)
    requested_observations: list[Text] = Field(default_factory=list)


class StateTransition(Model):
    from_state: Key
    to_state: Key
    condition: Text


class SimulationPayload(Model):
    kind: Literal["simulation"]
    states: list[Key] = Field(min_length=1)
    transitions: list[StateTransition] = Field(default_factory=list)
    signals: list[Key] = Field(default_factory=list)

    @model_validator(mode="after")
    def state_references(self):
        if len(set(self.states)) != len(self.states) or len(set(self.signals)) != len(self.signals):
            raise ValueError("duplicate simulation state or signal")
        if any(t.from_state not in self.states or t.to_state not in self.states for t in self.transitions):
            raise ValueError("transition refers to an unknown state")
        return self


class VisualPayload(Model):
    kind: Literal["visual"]
    representation: Literal["diagram", "graph", "chart", "animation", "mind_map", "screen_content"]
    description: Text
    data: list[DataTable] = Field(default_factory=list)


class NarrationPayload(Model):
    kind: Literal["narration"]
    language: str = Field(min_length=1, max_length=35)
    content: Text


class SubtitlePayload(Model):
    kind: Literal["subtitles"]
    language: str = Field(min_length=1, max_length=35)
    text: Text
    narration_asset_id: AssetId | None = None


class TimelinePayload(Model):
    kind: Literal["timeline"]
    timeline_id: TimelineId


class ValidationPayload(Model):
    kind: Literal["validation"]
    target: TargetRef
    criteria: list[Criterion] = Field(min_length=1)


class CorrectionPayload(Model):
    kind: Literal["correction"]
    issue_ids: list[IssueId] = Field(min_length=1)
    requested_change: Text


Payload = Annotated[
    ReferencePayload | MathPayload | CodePayload | SimulationPayload | VisualPayload |
    NarrationPayload | SubtitlePayload | TimelinePayload | ValidationPayload | CorrectionPayload,
    Field(discriminator="kind"),
]
PayloadKind = Literal["references", "mathematics", "code", "simulation", "visual", "narration",
                      "subtitles", "timeline", "validation", "correction"]

# Contract compatibility only. This is not a tool registry or routing policy.
# Engine names and responsibilities remain in docs/ARCHITECTURE.md.
BINDINGS: dict[CapabilityId, tuple[EngineId, PayloadKind, OutputKind]] = {
    "hybrid_input": ("E01", "references", "specification"),
    "source_inventory": ("E02", "references", "specification"),
    "knowledge_index": ("E03", "references", "specification"),
    "concept_specification": ("E04", "references", "specification"),
    "knowledge_reasoning": ("E04", "references", "decision"),
    "enrichment_plan": ("E05", "references", "decision"),
    "scene_planning": ("E06", "references", "specification"),
    "orchestration_plan": ("E07", "references", "decision"),
    "code_analysis": ("E08", "code", "specification"),
    "code_trace": ("E09", "code", "asset"),
    "simulation_specification": ("E10", "simulation", "specification"),
    "math_calculation": ("E11", "mathematics", "report"),
    "animation_specification": ("E12", "visual", "asset"),
    "mind_map_specification": ("E13", "visual", "asset"),
    "diagram_specification": ("E14", "visual", "asset"),
    "graph_specification": ("E14", "visual", "asset"),
    "source_asset_specification": ("E15", "references", "specification"),
    "screen_content": ("E16", "visual", "asset"),
    "narration_specification": ("E17", "narration", "asset"),
    "subtitle_specification": ("E18", "subtitles", "asset"),
    "composition_specification": ("E19", "timeline", "specification"),
    "timeline_specification": ("E20", "timeline", "specification"),
    "validation_report": ("E21", "validation", "report"),
    "correction_specification": ("E22", "correction", "report"),
    "render_manifest": ("E23", "timeline", "metadata"),
    "delivery_metadata": ("E24", "references", "metadata"),
}

# Asset categories permitted by asset-producing capabilities.
ASSET_CATEGORIES = {
    "code_trace": {"structured_trace"},
    "animation_specification": {"animation"},
    "mind_map_specification": {"mind_map", "diagram"},
    "diagram_specification": {"diagram"},
    "graph_specification": {"graph", "chart", "mathematical_visualization"},
    "screen_content": {"on_screen_text", "code_display"},
    "narration_specification": {"narration_audio"},
    "subtitle_specification": {"subtitles"},
}


class ExecutionConstraints(Model):
    max_attempts: Annotated[int, Field(strict=True, ge=1, le=100)] = 1
    timeout_us: SafeInt | None = None
    resource_notes: list[Text] = Field(default_factory=list)


class EngineRequest(Contract):
    request_id: RequestId
    job_id: UUID
    engine_id: EngineId
    capability: CapabilityId
    scene_ids: list[SceneId] = Field(default_factory=list)
    concept_ids: list[ConceptId] = Field(default_factory=list)
    payload: Payload
    input_asset_ids: list[AssetId] = Field(default_factory=list)
    constraints: ExecutionConstraints
    output_kind: OutputKind
    dependency_request_ids: list[RequestId] = Field(default_factory=list)
    trace_id: TraceId

    @model_validator(mode="after")
    def compatible(self):
        engine, payload, output = BINDINGS[self.capability]
        if (self.engine_id, self.payload.kind, self.output_kind) != (engine, payload, output):
            raise ValueError("engine, payload or output does not match capability")
        if self.request_id in self.dependency_request_ids:
            raise ValueError("request cannot depend on itself")
        expected_visual = {
            "animation_specification": "animation", "mind_map_specification": "mind_map",
            "diagram_specification": "diagram", "graph_specification": "graph", "screen_content": "screen_content",
        }.get(self.capability)
        if expected_visual and self.payload.kind == "visual" and self.payload.representation != expected_visual:
            raise ValueError("visual representation does not match capability")
        return self


class AssetOutput(Model):
    kind: Literal["asset"]
    asset_ids: list[AssetId] = Field(min_length=1)


class SpecificationOutput(Model):
    kind: Literal["specification"]
    targets: list[TargetRef] = Field(min_length=1)


class ReportOutput(Model):
    kind: Literal["report"]
    validation_ids: list[ValidationId] = Field(default_factory=list)
    issue_ids: list[IssueId] = Field(default_factory=list)
    summary: Text


class DecisionOutput(Model):
    kind: Literal["decision"]
    rationale: Text
    targets: list[TargetRef] = Field(default_factory=list)


class MetadataOutput(Model):
    kind: Literal["metadata"]
    label: Text
    asset_ids: list[AssetId] = Field(default_factory=list)


Output = Annotated[AssetOutput | SpecificationOutput | ReportOutput | DecisionOutput | MetadataOutput,
                   Field(discriminator="kind")]
FailureState = Literal["invalid_request", "unsupported_capability", "missing_dependency",
                       "execution_failed", "validation_failed"]
ExecutionState = Literal["pending", "running", "succeeded", "invalid_request", "unsupported_capability",
                         "missing_dependency", "execution_failed", "validation_failed"]


class EngineError(Model):
    category: FailureState
    code: Key
    message: Text
    retryable: StrictBool
    affected: list[TargetRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def retry_policy(self):
        if self.category in ("invalid_request", "unsupported_capability") and self.retryable:
            raise ValueError("invalid or unsupported requests cannot be retried unchanged")
        return self


class ExecutionMetadata(Model):
    synthetic: StrictBool = False
    attempt: Annotated[int, Field(strict=True, ge=1, le=100)] = 1
    elapsed_us: SafeInt | None = None


class EngineResponse(Contract):
    request_id: RequestId
    engine_id: EngineId
    status: ExecutionState
    output: Output | None = None
    asset_ids: list[AssetId] = Field(default_factory=list)
    warnings: list[Text] = Field(default_factory=list)
    validation_evidence: list[ValidationId] = Field(default_factory=list)
    execution_metadata: ExecutionMetadata = Field(default_factory=ExecutionMetadata)
    error: EngineError | None = None

    @model_validator(mode="after")
    def state_invariants(self):
        if self.status == "succeeded":
            if self.output is None or self.error is not None:
                raise ValueError("success requires output and no error")
            if self.output.kind == "asset" and set(self.output.asset_ids) != set(self.asset_ids):
                raise ValueError("asset output and response assets differ")
        elif self.status in ("pending", "running"):
            if self.output is not None or self.error is not None or self.asset_ids:
                raise ValueError("unfinished response cannot contain output, assets or error")
        elif self.output is not None or self.asset_ids or self.error is None or self.error.category != self.status:
            raise ValueError("failure requires matching error and no successful output")
        return self


class EngineCapability(Contract):
    engine_id: EngineId
    capability: CapabilityId
    description: Text
    accepted_input_types: list[PayloadKind] = Field(min_length=1)
    produced_output_types: list[OutputKind] = Field(min_length=1)
    supported_versions: list[Literal["1.0.0"]] = Field(min_length=1)
    prerequisites: list[Text] = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)
    resource_requirements: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def compatible(self):
        engine, payload, output = BINDINGS[self.capability]
        if self.engine_id != engine or self.accepted_input_types != [payload] or self.produced_output_types != [output]:
            raise ValueError("capability description conflicts with its typed contract")
        return self
