"""Validated, versioned engineering heuristics and static Phase 4 capability snapshot."""
import json
import math
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.engines import BINDINGS
from ..capability_catalog import load_catalog
from ..contracts.strategies import CapabilityId, Method
from .models import Feature, Maturity, Model, Operation

POLICY_PATH = Path(__file__).resolve().parents[3] / "shared/decision/policies/v1.json"
FACTORS = ("relevance", "benefit", "accuracy", "coverage", "efficiency")


class MethodPolicy(Model):
    features: list[Feature] = Field(min_length=1)
    operations: list[Operation] = Field(min_length=1)
    cost: int = Field(ge=1, le=3)


class OperationPolicy(Model):
    capability: CapabilityId | None
    maturity: Maturity
    input: str
    dependencies: list[str]
    limits: list[str]

    @model_validator(mode="after")
    def valid_capability(self):
        if self.maturity in ("verified", "partial") and self.capability not in BINDINGS:
            raise ValueError("Usable operations require an existing contract capability")
        return self


class Policy(Model):
    version: Literal["1.0.0"]
    capability_version: str
    weights: dict[str, float]
    complexity_thresholds: tuple[int, int]
    fallbacks: dict[Operation, list[Method]]
    methods: dict[Method, MethodPolicy]
    operations: dict[Operation, OperationPolicy]

    @model_validator(mode="after")
    def valid_policy(self):
        if (set(self.weights) != set(FACTORS) or any(not math.isfinite(v) or v < 0 for v in self.weights.values())
                or not math.isclose(sum(self.weights.values()), 1, abs_tol=1e-9)):
            raise ValueError("Weights must be finite, nonnegative and sum to one")
        a, b = self.complexity_thresholds
        if not 0 <= a < b:
            raise ValueError("Invalid complexity thresholds")
        if set(self.methods) != set(Method.__args__) or set(self.operations) != set(Operation.__args__):
            raise ValueError("Policy must define every method and operation")
        if any(len(values) != len(set(values)) for values in self.fallbacks.values()):
            raise ValueError("Duplicate fallback method")
        return self


def load_policy(path=POLICY_PATH):
    data = json.loads(Path(path).read_text())
    catalog = load_catalog()
    if data["capability_version"] != catalog["version"]:
        raise ValueError("Decision policy and capability catalog versions differ")
    data["operations"] = catalog["decision_operations"]
    return Policy.model_validate(data)


def validate_snapshot(policy):
    """Weights and thresholds may vary; capability claims and method bindings may not."""
    baseline = load_policy()
    if policy.capability_version != baseline.capability_version or policy.operations != baseline.operations:
        raise ValueError("Policy cannot alter the verified capability snapshot")
    if any(policy.methods[m].operations != baseline.methods[m].operations for m in baseline.methods):
        raise ValueError("Policy cannot alter teaching method capability bindings")
    if policy.fallbacks != baseline.fallbacks:
        raise ValueError("Policy cannot introduce unreviewed fallback rules")
