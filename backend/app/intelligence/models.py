from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from ..contracts.common import Model, SourceReference
from ..decision.models import DecisionResult
from ..decision.models import DecisionInput
from ..contracts.validation import CorrectionRequest, CorrectionResult, ValidationRequest, ValidationResult
from ..ai.contracts import SemanticOutput, TaskKind
from .learning_profile import LearningProfile

BlockKind = Literal["heading", "definition", "example", "calculation", "code", "explanation"]


class SupportingMaterial(Model):
    """Already available text only; no file extraction is performed here."""
    source_id: str = Field(pattern=r"^src_[a-z0-9][a-z0-9_]{0,63}$")
    label: str = Field(min_length=1, max_length=256)
    kind: Literal["text", "code", "pdf_text", "slides_text", "unavailable"]
    text: str = Field(default="", max_length=100_000)
    primary_starts: list[int] = Field(default_factory=list, max_length=200)


class IntelligenceInput(Model):
    job_id: UUID
    explanation: str = Field(min_length=1, max_length=1_000_000)
    instructions: str = Field(default="", max_length=10_000)
    language: str | None = Field(default=None, pattern=r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}$")
    supporting: list[SupportingMaterial] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def valid_input(self):
        if not self.explanation.strip():
            raise ValueError("Primary explanation is required")
        try:
            for text in [self.explanation, self.instructions, *(s.text for s in self.supporting)]:
                text.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Input must contain valid Unicode scalar values") from None
        ids = [s.source_id for s in self.supporting]
        if len(set(ids)) != len(ids) or {"src_primary", "src_instructions"}.intersection(ids):
            raise ValueError("Source identifiers must be unique")
        if sum(len(s.text) for s in self.supporting) > 500_000:
            raise ValueError("Combined supporting text exceeds limit")
        return self


class Block(Model):
    source_id: str
    start: int
    end: int
    text: str
    kind: BlockKind
    language: str | None = None
    continued: bool = False

    def reference(self):
        return SourceReference.model_validate({"source_id": self.source_id,
            "locator": {"kind": "text_range", "start": self.start, "end": self.end}})


class Finding(Model):
    concept_id: str
    category: Literal["ambiguity", "missing_context", "possible_contradiction", "syntax", "coverage", "dependency"]
    detail: str
    sources: list[SourceReference] = Field(default_factory=list)
    status: Literal["unresolved", "observed"] = "unresolved"


class Annotation(Model):
    concept_id: str
    responsibility: Literal["E05", "E08", "E10", "E13", "E17", "E21", "E22"]
    text: str
    sources: list[SourceReference] = Field(default_factory=list)
    provenance: Literal["source", "deterministic", "model_interpretation"]
    verification: Literal["structural_only", "unverified"]


class SemanticObservation(Model):
    concept_id: str
    task: TaskKind
    model: str | None = None
    state: Literal["fixture_validated", "refusal", "model_unavailable", "invalid_output", "not_needed",
                   "assistance_required", "context_unavailable"]
    output: SemanticOutput | None = None
    origin: Literal["offline_fixture"] = "offline_fixture"


class SemanticFixture(Model):
    """Explicit offline test input, never a provider or a live authorization."""
    primary_start: int = Field(ge=0)
    task: TaskKind
    state: Literal["output", "refusal", "model_unavailable"]
    output: SemanticOutput | None = None


class IntelligencePlan(Model):
    original: IntelligenceInput
    blocks: list[Block]
    findings: list[Finding]
    annotations: list[Annotation]
    semantic_results: list[SemanticObservation]
    decision: DecisionResult | None
    prepared: DecisionInput | None = None
    learning_profiles: list[LearningProfile] = Field(default_factory=list)
    math_operations: dict[str, Literal["simplify", "differentiate", "integrate"]] = Field(default_factory=dict)
    validation_requests: list[ValidationRequest] = Field(default_factory=list)
    validation_results: list[ValidationResult] = Field(default_factory=list)
    corrections: list[CorrectionRequest] = Field(default_factory=list)
    correction_results: list[CorrectionResult] = Field(default_factory=list)
    review_passed: bool
    execution_ready: bool = False
    limitations: list[str] = Field(default_factory=list)
    visual_planning: list[dict] = Field(default_factory=list)
