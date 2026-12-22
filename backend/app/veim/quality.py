"""Evidence checks for proposed blueprints, not semantic certification."""
import re
from typing import Literal
from pydantic import Field
from ..contracts.common import Model


class EvidenceCheck(Model):
    criterion: str
    state: Literal["passed", "partial", "failed", "unverified", "not_applicable"]
    evidence: list[str] = Field(default_factory=list)


def assess_trace_requirement(blueprint, objective_id, trace=None, video=None):
    """Experimental E21 gate for objectives explicitly requiring a dynamic trace.

    Only trusted local trace/video inputs belong here. Source links and decoded
    markers are necessary evidence, not proof of pedagogical or factual quality.
    """
    from .trace import Trace
    from .trace_render import validate

    def result(state, message):
        return EvidenceCheck(criterion="rendered_trace", state=state, evidence=[message])

    blueprint = type(blueprint).model_validate(blueprint.model_dump())
    objective = next((o for o in blueprint.objectives if o.id == objective_id), None)
    if objective is None:
        return result("failed", "Unknown objective.")
    if "code_trace" not in objective.required_capabilities:
        return result("not_applicable", "Objective does not explicitly require a code trace.")
    if trace is None or video is None:
        return result("failed", "A source-linked trace and decoded video are required; text is insufficient.")
    try:
        trace = Trace.model_validate(trace)
        source = "\n".join(trace.source_lines)
        if not source.strip() or not any(source in blueprint.source[s.start:s.end] for s in objective.evidence):
            return result("failed", "Trace source is not linked to this objective's evidence.")
        checked = validate(trace, video)
    except (ValueError, OSError, RuntimeError):
        return result("failed", "Trace or decoded video validation failed.")
    if checked.get("state") != "passed":
        return result("failed", "Decoded validation did not pass.")
    return result("passed", f"Decoded {checked['states_checked']} event boundaries; semantics and teaching remain unverified.")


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
