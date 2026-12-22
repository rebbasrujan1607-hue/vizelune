"""Versioned proposals only. No contract authorizes execution or certifies truth."""
from typing import Literal
from pydantic import Field, model_validator
from ..contracts.common import Model

Intent = Literal["content", "instruction_only", "mixed", "unknown"]
Method = Literal["definition", "sequence", "comparison", "worked_example", "formula", "code", "diagram", "graph"]
Visual = Literal["text", "sequence", "comparison", "formula", "code", "diagram", "graph"]
Capability = Literal["screen_content", "code_analysis", "code_trace", "math_calculation",
                     "simulation_specification", "animation_specification", "diagram_specification",
                     "graph_specification"]


class Span(Model):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    kind: Literal["content", "instruction", "heading", "code", "unknown"]

    @model_validator(mode="after")
    def ordered(self):
        if self.end <= self.start:
            raise ValueError("Empty source span")
        return self


class Objective(Model):
    id: str = Field(pattern=r"^obj_[a-z0-9_]+$")
    outcome: str = Field(min_length=1, max_length=240)
    evidence: list[Span] = Field(min_length=1)
    method: Method
    visualization: Visual = "text"
    animation: Literal["required", "optional", "unnecessary", "unknown"] = "unknown"
    worked_example: str | None = None
    prerequisites: list[str] = Field(default_factory=list)
    required_capabilities: list[Capability] = Field(default_factory=list)
    correctness_evidence: list[str] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"] = "low"


class SceneRequirement(Model):
    objective_ids: list[str] = Field(min_length=1)
    visual: Visual
    state_evidence_required: bool = False


class Blueprint(Model):
    version: Literal["1.0.0"] = "1.0.0"
    source: str = Field(min_length=1, max_length=1_000_000)
    instructions: str = Field(default="", max_length=10_000)
    intent: Intent
    spans: list[Span]
    learner_assumptions: list[str] = Field(default_factory=list)
    misconceptions: list[str] = Field(default_factory=list)
    requested_capabilities: list[Capability] = Field(default_factory=list)
    objectives: list[Objective] = Field(default_factory=list)
    scene_requirements: list[SceneRequirement] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    status: Literal["proposed", "needs_content", "needs_capability", "needs_review"]
    factual_correctness: Literal["unverified"] = "unverified"

    @model_validator(mode="after")
    def consistent(self):
        pos = 0
        for s in self.spans:
            if s.start != pos or s.end > len(self.source):
                raise ValueError("Spans must partition the source")
            pos = s.end
        if pos != len(self.source):
            raise ValueError("Source coverage is incomplete")
        ids = [o.id for o in self.objectives]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate objectives")
        for o in self.objectives:
            if any(s not in self.spans or s.kind not in ("content", "code") for s in o.evidence):
                raise ValueError("Objective evidence must be a source content span")
            if not set(o.prerequisites) <= set(ids) or o.id in o.prerequisites:
                raise ValueError("Invalid prerequisite")
            if o.worked_example is not None and o.worked_example not in self.source:
                raise ValueError("Worked example must be source linked")
        if any(not set(s.objective_ids) <= set(ids) for s in self.scene_requirements):
            raise ValueError("Scene requirement refers to an unknown objective")
        # Detect cycles without treating an inferred dependency as verified knowledge.
        by_id = {o.id: o for o in self.objectives}
        def visit(key, active, done):
            if key in active:
                raise ValueError("Cyclic prerequisites")
            if key not in done:
                for p in by_id[key].prerequisites:
                    visit(p, active | {key}, done)
                done.add(key)
        done = set()
        for key in ids:
            visit(key, set(), done)
        if self.intent == "instruction_only" and (self.objectives or self.status != "needs_content"):
            raise ValueError("Instructions cannot serve as educational evidence")
        if self.status == "proposed" and (not self.objectives or self.unresolved):
            raise ValueError("Unresolved requirements prevent a proposal")
        return self


class Example(Model):
    version: Literal["1.0.0"] = "1.0.0"
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    family: str
    split: Literal["train", "validation", "test", "acceptance"]
    subject: str
    source: str = Field(min_length=1)
    intent: Intent
    method: Method | None
    capabilities: list[Capability] = Field(default_factory=list)
    objective_evidence: list[str] = Field(default_factory=list)
    visual_form: Visual | Literal["none"] = "none"
    needs_example: bool = False
    provenance: Literal["original_synthetic"] = "original_synthetic"
    license: Literal["CC0-1.0"] = "CC0-1.0"
    review: Literal["author_checked", "expert_reviewed", "unreviewed"] = "author_checked"
    review_record: str | None = None
    failure_category: str | None = None

    @model_validator(mode="after")
    def evidence_in_source(self):
        if any(not quote or quote not in self.source for quote in self.objective_evidence):
            raise ValueError("Reference evidence must be an exact source excerpt")
        if self.intent == "instruction_only" and self.objective_evidence:
            raise ValueError("Instruction-only examples cannot contain content evidence")
        if self.review == "expert_reviewed" and not self.review_record:
            raise ValueError("Expert review requires a review record")
        return self
