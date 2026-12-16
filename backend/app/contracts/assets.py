"""Safe references and provenance for media and structured artifacts."""
from typing import Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator
from typing import Annotated

from .common import AssetId, Contract, EngineId, Model, Provenance, RequestId, SafeInt, SceneId, SourceId

AssetCategory = Literal[
    "image", "diagram", "graph", "chart", "animation", "narration_audio", "subtitles",
    "code_display", "mathematical_visualization", "simulation_output", "structured_trace", "video_segment",
    "mind_map", "on_screen_text",
]
Evaluation = Literal["not_evaluated", "passed", "failed", "inconclusive", "not_applicable"]
MediaType = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9.+-]*/[a-z0-9][a-z0-9.+-]*$", max_length=120)]


class StorageReference(Model):
    scheme: Literal["local_asset"] = "local_asset"
    key: AssetId


class Dimensions(Model):
    width: Annotated[int, Field(strict=True, gt=0, le=9_007_199_254_740_991)]
    height: Annotated[int, Field(strict=True, gt=0, le=9_007_199_254_740_991)]


class MeasuredDuration(Model):
    duration_us: SafeInt
    evidence_asset_id: AssetId


class AssetSpec(Contract):
    asset_id: AssetId
    job_id: UUID
    scene_id: SceneId | None = None
    category: AssetCategory
    provenance: Provenance
    producing_engine_id: EngineId | None = None
    producing_request_id: RequestId | None = None
    source_id: SourceId | None = None
    media_format: Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_+-]{0,31}$")]
    content_type: MediaType
    storage_reference: StorageReference | None = None
    size_bytes: SafeInt | None = None
    dimensions: Dimensions | None = None
    duration: MeasuredDuration | None = None
    start_us: SafeInt | None = None
    validation_status: Evaluation = "not_evaluated"
    dependency_asset_ids: list[AssetId] = Field(default_factory=list)

    @model_validator(mode="after")
    def producer(self):
        if self.provenance.origin == "generated" and (not self.producing_engine_id or not self.producing_request_id):
            raise ValueError("generated assets require an engine and request")
        if self.provenance.origin == "user_provided" and (self.producing_engine_id or self.producing_request_id):
            raise ValueError("user assets cannot claim an engine producer")
        if self.provenance.origin == "user_provided" and (
            not self.source_id or self.source_id not in {s.source_id for s in self.provenance.sources}
        ):
            raise ValueError("user assets must identify their provenance source")
        if self.storage_reference and self.storage_reference.key != self.asset_id:
            raise ValueError("storage key must identify this asset")
        if self.asset_id in self.dependency_asset_ids:
            raise ValueError("asset cannot depend on itself")
        return self
