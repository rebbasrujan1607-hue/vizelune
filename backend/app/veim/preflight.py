"""Conservative source-only abstention before semantic generation.

An instruction without source content cannot support a grounded lesson. Preserve
the request and report the missing input rather than manufacturing evidence.
"""
from .propose import source_spans, intent_of
from .semantic import SemanticPlan, validate_semantic


def abstain_without_content(source, instructions=""):
    if intent_of(source_spans(source)) != "instruction_only":
        return None
    plan=SemanticPlan.model_validate({"understanding":{"intent":"instruction_only", "category":"unknown",
        "concepts":[], "misconceptions":[], "unresolved":["Supply source content or a reviewed reference."]},
        "pedagogy":[]})
    result=validate_semantic(source, plan.model_dump_json(), instructions)
    return {**result, "generation_source":"deterministic_preflight"}
