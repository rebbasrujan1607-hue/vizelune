"""Shared types for the Phase 3 interchange contracts."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

Version = Literal["1.0.0"]
Text = Annotated[str, StringConstraints(min_length=1, max_length=100_000, strip_whitespace=False)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=256)]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
Namespace = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9]*(?:\.[a-z][a-z0-9]*)+$", max_length=100)]
SafeInt = Annotated[int, Field(strict=True, ge=0, le=9_007_199_254_740_991)]
Offset = Annotated[int, Field(strict=True, ge=-9_007_199_254_740_991, le=9_007_199_254_740_991)]
Scalar = (Annotated[str, Field(max_length=1024)] | StrictBool |
          Annotated[int, Field(strict=True, ge=-9_007_199_254_740_991, le=9_007_199_254_740_991)] |
          Annotated[float, Field(strict=True, allow_inf_nan=False)] | None)
MetadataValue = Scalar | Annotated[list[Scalar], Field(max_length=32)]
EngineId = Literal[
    "E01", "E02", "E03", "E04", "E05", "E06", "E07", "E08",
    "E09", "E10", "E11", "E12", "E13", "E14", "E15", "E16",
    "E17", "E18", "E19", "E20", "E21", "E22", "E23", "E24",
]

def identifier(prefix: str):
    return Annotated[str, StringConstraints(pattern=rf"^{prefix}_[a-z0-9][a-z0-9_]{{0,63}}$", max_length=80)]

ConceptId = identifier("con")
ObjectiveId = identifier("obj")
StrategyId = identifier("str")
StepId = identifier("step")
SceneId = identifier("scene")
PlanId = identifier("plan")
SourceId = identifier("src")
AssetId = identifier("asset")
RequestId = identifier("req")
TraceId = identifier("trace")
ContributionId = identifier("contrib")
TimelineId = identifier("timeline")
TrackId = identifier("track")
EventId = identifier("event")
AnchorId = identifier("anchor")
ValidationId = identifier("val")
IssueId = identifier("issue")
CorrectionId = identifier("corr")


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_default=True)


class Extension(Model):
    schema_version: Version
    values: Annotated[dict[Key, MetadataValue], Field(max_length=32)]


class Contract(Model):
    contract_version: Version
    extensions: Annotated[dict[Namespace, Extension], Field(max_length=16)] = Field(default_factory=dict)


class TextRange(Model):
    kind: Literal["text_range"]
    start: SafeInt
    end: SafeInt

    @model_validator(mode="after")
    def ordered(self):
        if self.end <= self.start:
            raise ValueError("text range must be nonempty")
        return self


class Page(Model):
    kind: Literal["page"]
    number: Annotated[int, Field(strict=True, ge=1)]


class Slide(Model):
    kind: Literal["slide"]
    number: Annotated[int, Field(strict=True, ge=1)]


class Lines(Model):
    kind: Literal["lines"]
    start: Annotated[int, Field(strict=True, ge=1)]
    end: Annotated[int, Field(strict=True, ge=1)]

    @model_validator(mode="after")
    def ordered(self):
        if self.end < self.start:
            raise ValueError("line range must be ordered")
        return self


class ImageLocation(Model):
    kind: Literal["image"]
    asset_id: AssetId


Locator = Annotated[TextRange | Page | Slide | Lines | ImageLocation, Field(discriminator="kind")]


class SourceReference(Model):
    source_id: SourceId
    locator: Locator | None = None


class Source(Model):
    source_id: SourceId
    kind: Literal["primary", "document", "image", "code", "enrichment", "instructions"]
    label: Name
    job_id: UUID
    asset_id: AssetId | None = None
    attachment_id: UUID | None = None


class Provenance(Model):
    origin: Literal["user_provided", "derived", "external", "generated", "synthetic"]
    verification: Literal["unverified", "verified"] = "unverified"
    sources: list[SourceReference] = Field(default_factory=list)
    derived_from: list[AssetId | ConceptId] = Field(default_factory=list)
    evidence: list[SourceReference] = Field(default_factory=list)

    @model_validator(mode="after")
    def evidence_required(self):
        if self.verification == "verified" and not self.evidence:
            raise ValueError("verified provenance requires evidence")
        if self.origin == "user_provided" and not self.sources:
            raise ValueError("user-provided provenance requires a source")
        if self.origin == "derived" and not self.derived_from:
            raise ValueError("derived provenance requires references")
        return self


TargetKind = Literal["concept", "strategy", "scene", "asset", "timeline", "engine_output", "issue"]
TARGET_PREFIX = {
    "concept": "con_", "strategy": "str_", "scene": "scene_", "asset": "asset_",
    "timeline": "timeline_", "engine_output": "req_", "issue": "issue_",
}


class TargetRef(Model):
    kind: TargetKind
    id: str

    @model_validator(mode="after")
    def matching_prefix(self):
        prefix = TARGET_PREFIX[self.kind]
        if not self.id.startswith(prefix) or len(self.id) > 80 or not KeyPattern.fullmatch(self.id[len(prefix):]):
            raise ValueError("target identifier does not match its kind")
        return self


import re

KeyPattern = re.compile(r"[a-z0-9][a-z0-9_]{0,63}")


class Coverage(Model):
    required: StrictBool
    minimum_objectives: SafeInt = 0


class Objective(Model):
    objective_id: ObjectiveId
    description: Text
    target_concept_ids: list[ConceptId] = Field(default_factory=list)
