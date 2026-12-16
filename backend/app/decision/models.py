"""Decision-specific inputs and explanations around the Phase 3 contracts."""
from typing import Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator
from typing import Annotated

from ..contracts.assets import AssetSpec
from ..contracts.common import ConceptId, Model, ObjectiveId, Source, SourceReference, Text
from ..contracts.concepts import ConceptSpec
from ..contracts.consistency import ContractBundle
from ..contracts.strategies import CapabilityId, Method
from .prepared import DiagramInput, GraphInput, LogicInput, MathInput

Feature = Literal[
    "definition", "description", "procedure", "sequence", "state", "math", "calculation",
    "code", "execution", "system", "comparison", "hierarchy", "interconnection",
    "spatial", "temporal", "illustration", "data",
]
Operation = Literal[
    "screen_text", "screen_code", "screen_formula", "code_analysis", "trusted_trace",
    "digital_logic", "physical_simulation", "polynomial_math", "unsupported_math",
    "diagram", "numeric_graph", "animation", "mind_map", "source_image",
    "local_narration", "estimated_subtitles", "measured_subtitles",
    "pdf_text", "legacy_office",
]
Maturity = Literal["verified", "partial", "unsupported", "unavailable", "future"]
Viz = Literal["required", "beneficial", "optional", "unnecessary", "unresolved"]
Feasibility = Literal["feasible", "partially_feasible", "unresolved", "invalid"]


class Part(Model):
    text: Text
    objective_ids: list[ObjectiveId] = Field(default_factory=list)
    sources: list[SourceReference] = Field(default_factory=list)


class FeatureEvidence(Model):
    feature: Feature
    evidence: Text


class Alternative(Model):
    operation: Operation
    method: Method
    preserves_objective: bool
    rationale: Text


class Structure(Model):
    concept_id: ConceptId
    features: list[FeatureEvidence] = Field(default_factory=list)
    parts: list[Part] = Field(default_factory=list)
    required_operations: list[Operation] = Field(default_factory=list)
    ready_operations: list[Operation] = Field(default_factory=list)
    alternatives: list[Alternative] = Field(default_factory=list)
    trusted_fixture: bool = False
    visual_required: bool = False
    visual_feasibility_unknown: bool = False
    source_asset_ids: list[str] = Field(default_factory=list)
    logic: LogicInput | None = None
    math_input: MathInput | None = None
    diagram: DiagramInput | None = None
    graph: GraphInput | None = None
    motion_states: list[Text] = Field(default_factory=list, max_length=100)
    document_format: Literal["pdf", "doc", "ppt", "docx", "pptx"] | None = None
    unsupported_characteristics: list[Text] = Field(default_factory=list)
    group: str | None = Field(default=None, max_length=80)


class Instructions(Model):
    sources: list[SourceReference] = Field(default_factory=list)
    prefer: list[Method] = Field(default_factory=list)
    prohibit: list[Method] = Field(default_factory=list)
    require: list[Method] = Field(default_factory=list)
    preserve_terms: list[Text] = Field(default_factory=list)
    include_prerequisites: bool = True
    include_comparison: bool = False
    max_contributions: int = Field(default=12, ge=1, le=30)
    uninterpreted: list[SourceReference] = Field(default_factory=list)

    @model_validator(mode="after")
    def compatible(self):
        if set(self.require) & set(self.prohibit):
            raise ValueError("A method cannot be both required and prohibited")
        return self


class DecisionInput(Model):
    job_id: UUID
    concepts: list[ConceptSpec] = Field(min_length=1, max_length=200)
    sources: list[Source] = Field(default_factory=list)
    assets: list[AssetSpec] = Field(default_factory=list)
    structures: list[Structure] = Field(default_factory=list)
    order_before: list[tuple[ConceptId, ConceptId]] = Field(default_factory=list)
    instructions: Instructions = Field(default_factory=Instructions)
    available_dependencies: set[str] = Field(default_factory=set)
    language: Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$", max_length=35)] | None = None


class Classification(Model):
    concept_id: ConceptId
    features: dict[Feature, list[str]]
    rationale: str
    ambiguities: list[str] = Field(default_factory=list)
    unresolved_requirements: list[str] = Field(default_factory=list)


class Complexity(Model):
    level: Literal["introductory", "intermediate", "advanced"]
    score: int
    factors: dict[str, int]
    depth: str


class Visualization(Model):
    necessity: Viz
    preferred: list[Method] = Field(default_factory=list)
    rationale: str
    feasible: bool | None = None


class CapabilityMatch(Model):
    operation: Operation
    engine_id: str | None
    capability: CapabilityId | None
    maturity: Maturity
    input_kind: str
    output_kind: str
    dependencies: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    usable: bool


class Candidate(Model):
    methods: list[Method]
    scores: dict[str, float]
    total: float | None
    rejected: list[str] = Field(default_factory=list)
    operations: list[Operation] = Field(default_factory=list)


class Unresolved(Model):
    concept_id: ConceptId | None = None
    objective_id: ObjectiveId | None = None
    reason: str
    assistance: Literal["structured_input", "future_semantic_review", "capability"] = "structured_input"


class Fallback(Model):
    concept_id: ConceptId
    requested: str
    alternative: str | None
    rationale: str
    preserves_objective: bool


class ReviewedAlternative(Alternative):
    concept_id: ConceptId


class CoverageItem(Model):
    concept_id: ConceptId
    objective_id: ObjectiveId | None
    requirement: str
    state: Literal["planned", "partial", "uncovered", "unresolved"]
    scene_ids: list[str] = Field(default_factory=list)
    importance: Literal["core", "supporting", "contextual"] = "supporting"
    required: bool = True


class ConceptDecision(Model):
    classification: Classification
    complexity: Complexity
    visualization: Visualization
    candidates: list[Candidate]
    selected: list[Method]
    matches: list[CapabilityMatch]
    rationale: list[str]


class DecisionResult(Model):
    policy_version: str
    policy_digest: str
    capability_version: str
    capability_snapshot_id: str | None = None
    feasibility: Feasibility
    structurally_valid: bool
    decisions: list[ConceptDecision]
    bundle: ContractBundle | None
    coverage: list[CoverageItem]
    fallbacks: list[Fallback]
    recovery_options: list[ReviewedAlternative] = Field(default_factory=list)
    unresolved: list[Unresolved]
    diagnostics: list[str]
    order: list[ConceptId]
    alternative_orders: list[list[ConceptId]] = Field(default_factory=list)
    instruction_references: list[SourceReference]
    coverage_scope: Literal["planned_structure"] = "planned_structure"
