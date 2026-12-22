"""Evidence checks for proposed blueprints, not semantic certification."""
import re
from typing import Literal
from pydantic import Field
from ..contracts.common import Model


class EvidenceCheck(Model):
    criterion: str
    state: Literal["passed", "partial", "failed", "unverified", "not_applicable"]
    evidence: list[str] = Field(default_factory=list)


def missing_example(text, spans, instructions=""):
    directions = "\n".join([instructions, *(text[s.start:s.end] for s in spans if s.kind == "instruction")])
    content = "\n".join(text[s.start:s.end] for s in spans if s.kind in ("content", "code"))
    return bool(re.search(r"(?i)\b(?:worked example|example with|step.by.step)\b", directions)
                and not re.search(r"(?i)\b(?:for example|for instance|worked example)\b", content))


def opposing_claims(text, spans):
    claims = set()
    for s in spans:
        if s.kind != "content":
            continue
        for m in re.finditer(r"(?im)^\s*([\w -]{1,70})\s+is\s+(not\s+)?([\w -]{1,70})[.!]?\s*$",
                             text[s.start:s.end]):
            key = (m[1].strip().casefold(), m[3].strip().casefold())
            neg = bool(m[2])
            if (key, not neg) in claims:
                return True
            claims.add((key, neg))
    return False


def reference_coverage(blueprint, quotes):
    """Compare reference evidence to proposed objective spans, not to raw source."""
    evidence = [s for o in blueprint.objectives for s in o.evidence]
    result = []
    for quote in quotes:
        start = blueprint.source.find(quote)
        result.append(start >= 0 and any(s.start <= start and start + len(quote) <= s.end for s in evidence))
    return result


def assess(blueprint):
    # Pydantic validation checks the partition, source references and dependency DAG.
    blueprint = type(blueprint).model_validate(blueprint.model_dump())
    kinds = {s.kind for s in blueprint.spans}
    def check(name, state, *evidence):
        return EvidenceCheck(criterion=name, state=state, evidence=list(evidence))
    return [
        check("source_fidelity", "passed", "Spans partition the original text; meaning is not verified."),
        check("instruction_separation", "partial" if "instruction" in kinds else "not_applicable",
              "Line and sentence cues only; implicit requests may be missed."),
        check("objective_coverage", "partial" if blueprint.objectives else "failed",
              "Proposed source links are not proof of rendered coverage."),
        check("worked_example", "failed" if missing_example(blueprint.source, blueprint.spans, blueprint.instructions) else "unverified",
              "Only explicit example requests and source markers are checked."),
        check("contradiction", "failed" if opposing_claims(blueprint.source, blueprint.spans) else "unverified",
              "Only directly opposing simple statements are detected."),
        check("logical_correctness", "unverified", "Requires an independent domain adapter."),
        check("visual_correctness", "unverified", "Requires rendered-state evidence."),
        check("pedagogical_effectiveness", "unverified", "Requires independent learner review."),
    ]
