"""Validation evidence and targeted correction records, without evaluators."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .assets import Evaluation
from .common import (
    AssetId, Contract, CorrectionId, IssueId, Model, RequestId, SourceReference,
    TargetRef, Text, TraceId, ValidationId,
)
from .scenes import Category, Criterion


class Evidence(Model):
    description: Text
    source: SourceReference | None = None
    asset_id: AssetId | None = None
    request_id: RequestId | None = None

    @model_validator(mode="after")
    def reference_required(self):
        if self.source is None and self.asset_id is None and self.request_id is None:
            raise ValueError("evidence requires a source, asset or request reference")
        return self


class DetectedIssue(Model):
    issue_id: IssueId
    category: Category
    severity: Literal["info", "warning", "error", "critical"]
    description: Text
    affected: list[TargetRef] = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    recommended_change: Text | None = None


class ValidationRequest(Contract):
    validation_id: ValidationId
    job_id: UUID
    target: TargetRef
    category: Category
    criteria: list[Criterion] = Field(min_length=1)
    supporting_evidence: list[Evidence] = Field(default_factory=list)
    constraints: list[Text] = Field(default_factory=list)
    trace_id: TraceId
    after_correction_id: CorrectionId | None = None

    @model_validator(mode="after")
    def category_matches(self):
        if any(c.category != self.category for c in self.criteria):
            raise ValueError("criteria must match the validation category")
        return self


class ValidationResult(Contract):
    validation_id: ValidationId
    job_id: UUID
    target: TargetRef
    category: Category
    state: Evaluation
    evidence: list[Evidence] = Field(default_factory=list)
    issues: list[DetectedIssue] = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)
    reason: Text | None = None

    @model_validator(mode="after")
    def evidence_and_state(self):
        if self.state == "passed" and (not self.evidence or self.issues):
            raise ValueError("passed validation requires evidence and no issues")
        if self.state in ("not_evaluated", "not_applicable") and (not self.reason or self.issues):
            raise ValueError("unevaluated or inapplicable validation requires a reason and no issues")
        if self.state == "failed" and not self.issues:
            raise ValueError("failed validation requires a detected issue")
        if any(issue.category != self.category for issue in self.issues):
            raise ValueError("issue category differs from validation")
        return self


Attempt = Annotated[int, Field(strict=True, ge=1, le=100)]


class CorrectionRequest(Contract):
    correction_id: CorrectionId
    job_id: UUID
    target: TargetRef
    issue_ids: list[IssueId] = Field(min_length=1)
    requested_change: Text
    attempt: Attempt
    max_attempts: Attempt
    previous_correction_id: CorrectionId | None = None
    constraints: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def bounded_attempt(self):
        if self.attempt > self.max_attempts:
            raise ValueError("correction attempt exceeds limit")
        if (self.attempt == 1) != (self.previous_correction_id is None):
            raise ValueError("later attempts require a previous correction")
        if self.previous_correction_id == self.correction_id:
            raise ValueError("correction cannot reference itself")
        return self


class CorrectionResult(Contract):
    correction_id: CorrectionId
    job_id: UUID
    status: Literal["requested", "applied", "rejected", "failed", "unresolved", "resolved"]
    affected: list[TargetRef] = Field(min_length=1)
    replacements: list[TargetRef] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    followup_validation_id: ValidationId | None = None
    limitations: list[Text] = Field(default_factory=list)

    @model_validator(mode="after")
    def resolution_requires_validation(self):
        if self.status == "resolved" and self.followup_validation_id is None:
            raise ValueError("resolved correction requires subsequent validation")
        return self
