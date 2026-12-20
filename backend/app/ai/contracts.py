from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..contracts.common import ConceptId, Model, ObjectiveId, SourceId
from .pricing import ModelId, MAX_OUTPUT_TOKENS

TaskKind = Literal["concept_extraction", "knowledge_synthesis", "scene_strategy",
                   "code_explanation", "mind_map_structure", "narration_script",
                   "quality_review", "correction_proposal"]
Scope = Literal["live_test", "application", "cinematic_upgrade"]

ENGINE_FOR_TASK = {
    "concept_extraction": "E04", "knowledge_synthesis": "E05", "scene_strategy": "E06",
    "code_explanation": "E08", "mind_map_structure": "E13", "narration_script": "E17",
    "quality_review": "E21", "correction_proposal": "E22",
}


class Excerpt(Model):
    source_id: SourceId
    objective_ids: list[ObjectiveId] = Field(max_length=100)
    text: str = Field(min_length=1, max_length=12_000)


class SemanticRequest(Model):
    task: TaskKind
    required_objective_ids: list[ObjectiveId] = Field(min_length=1, max_length=100)
    excerpts: list[Excerpt] = Field(min_length=1, max_length=50)
    local_supported: bool
    justification: str = Field(default="", max_length=500)
    advanced: bool = False
    model: ModelId | None = None
    max_output_tokens: Annotated[int, Field(strict=True, ge=1, le=MAX_OUTPUT_TOKENS)] = 2048
    reasoning_effort: Literal["none", "low", "medium", "high", "xhigh", "max"] | None = None

    @model_validator(mode="after")
    def selected_context(self):
        if self.max_output_tokens > 8192 and self.task != "scene_strategy":
            raise ValueError("Extended output is restricted to scene planning")
        required = set(self.required_objective_ids)
        covered = {o for excerpt in self.excerpts for o in excerpt.objective_ids}
        if not required <= covered or len(required) != len(self.required_objective_ids):
            raise ValueError("Selected context must cover each required objective")
        if sum(len(e.text.encode("utf-8")) for e in self.excerpts) > 16_000:
            raise ValueError("Selected context exceeds the transmission limit")
        return self


class SemanticItem(Model):
    concept_id: ConceptId
    objective_ids: list[ObjectiveId]
    source_ids: list[SourceId]
    text: str


class SemanticOutput(Model):
    # All fields required for strict structured outputs.
    items: list[SemanticItem]
    unresolved_objective_ids: list[ObjectiveId]

    def validate_references(self, request: SemanticRequest):
        sources = {e.source_id for e in request.excerpts}
        objectives = set(request.required_objective_ids)
        covered = set(self.unresolved_objective_ids)
        for item in self.items:
            if (not item.source_ids or not item.objective_ids or not item.text.strip()
                    or not set(item.source_ids) <= sources or not set(item.objective_ids) <= objectives):
                raise ValueError("Unknown reference")
            covered.update(item.objective_ids)
        if covered != objectives:
            raise ValueError("Output must account for every required objective")


class SemanticResult(Model):
    output: SemanticOutput
    model: ModelId
    reservation_id: str
    estimated_cost_nanos: int
    verification: Literal["not_independently_verified"] = "not_independently_verified"


class SpendAuthorization(Model):
    """Must be supplied by a trusted caller after explicit approval."""
    scope: Scope
    approval_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    request_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    max_request_nanos: int = Field(strict=True, gt=0, le=3_000_000_000)
    allow_sol: bool = False
