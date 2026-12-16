"""Teaching requirements, without teaching decision algorithms."""
from typing import Literal

from pydantic import Field

from .common import ConceptId, Contract, Coverage, Model, ObjectiveId, SourceReference, StepId, StrategyId, Text

Method = Literal[
    "text", "code_first", "code_walkthrough", "execution_trace", "functional_simulation",
    "mathematical_reasoning", "animation", "diagram", "flowchart", "mind_map",
    "graph", "comparison_table", "source_illustration",
]
CapabilityId = Literal[
    "concept_specification", "scene_planning", "math_calculation", "code_trace",
    "simulation_specification", "diagram_specification", "graph_specification",
    "animation_specification", "narration_specification", "subtitle_specification",
    "timeline_specification", "validation_report", "correction_specification", "delivery_metadata",
    "hybrid_input", "source_inventory", "knowledge_index", "knowledge_reasoning",
    "enrichment_plan", "orchestration_plan", "code_analysis", "mind_map_specification",
    "source_asset_specification", "screen_content", "composition_specification",
    "render_manifest",
]


class TeachingStep(Model):
    step_id: StepId
    purpose: Text
    concept_ids: list[ConceptId] = Field(min_length=1)
    methods: list[Method] = Field(min_length=1)
    content_requirements: list[Text] = Field(default_factory=list)
    prerequisite_step_ids: list[StepId] = Field(default_factory=list)


class ExplanationStrategy(Contract):
    strategy_id: StrategyId
    concept_ids: list[ConceptId] = Field(min_length=1)
    learning_objectives: list[ObjectiveId] = Field(min_length=1)
    methods: list[Method] = Field(min_length=1)
    rationale: Text
    explanation_requirements: list[Text] = Field(min_length=1)
    visualization_requirements: list[CapabilityId] = Field(default_factory=list)
    engine_requirements: list[CapabilityId] = Field(default_factory=list)
    prerequisite_ids: list[ConceptId] = Field(default_factory=list)
    sequence: list[TeachingStep] = Field(min_length=1)
    coverage: Coverage
    instruction_references: list[SourceReference] = Field(default_factory=list)
    constraints: list[Text] = Field(default_factory=list)
    fallback_strategy_ids: list[StrategyId] = Field(default_factory=list)
