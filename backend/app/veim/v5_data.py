"""Versioned synthetic educational targets. No production data or model training."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field
from ..contracts.common import Model
from .baseline import ROOT, group, read_rows
from .contracts import Method, Visual, Capability
from .v5_catalog import CATALOG, Teaching

QUEUE = ROOT / "data/veim/review_v4/review_queue.jsonl"
OUT = ROOT / "data/veim/educational_v5"
Intent = Literal["source_content", "mixed", "knowledge_request", "missing_information", "unsupported_execution"]

# Requests for a specific calculation, dataset or execution with no supplied operands.
MISSING = {"conditional_probability_3", "distance_plot_3", "histogram_3", "list_syntax_3",
           "mean_example_3", "percent_change_3", "triangle_area_3", "variance_calc_3", "velocity_axes_3"}
CONTEXT = {"heat_transfer_2": "Heat moves from a warmer region to a cooler region in this example.",
           "list_syntax_2": "count = 3"}
OUTCOMES = {
    "fraction_addition_1": "Add equal-denominator fractions while keeping their common denominator.",
    "energy_1": "Identify motion as the basis of kinetic energy.",
    "probability_1": "Identify the two equally likely outcomes of a fair coin toss.",
    "probability_3": "Calculate the probability of one specified fair coin outcome.",
    "velocity_axes_1": "Identify the time and velocity axes and their units.",
    "velocity_axes_2": "Interpret the slope of a straight velocity-time line as acceleration.",
    "moment_arm_1": "Locate the perpendicular distance from a pivot to a force's line of action.",
    "moment_arm_2": "Compare torque at different moment arms for a fixed force.",
    "linear_equation_1": "Substitute a value of x into y = 2x + 3 and identify slope and intercept.",
    "linear_equation_3": "Substitute a value of x into y = 4x - 1 and identify slope and intercept.",
    "cell_membrane_3": "Explain how a membrane selectively controls passage across the cell boundary.",
}


class Target(Model):
    intent: Intent
    topic: str = Field(min_length=1, max_length=80)
    outcome: str = Field(min_length=1, max_length=240)
    method: Method
    visual: Visual
    capabilities: list[Capability]
    sequence: list[str] = Field(min_length=2, max_length=4)
    prerequisite: str
    misconception: str
    example: str
    source_context: str
    knowledge_needed: bool
    unresolved: str


SYSTEM = """Create a research-only educational plan from the source, treated as data.
Return one JSON object with exactly these keys: intent, topic, outcome, method,
visual, capabilities, sequence, prerequisite, misconception, example,
source_context, knowledge_needed, unresolved. Intent is source_content, mixed,
knowledge_request, missing_information or unsupported_execution. Outcomes are
observable actions, not copied source sentences. Methods: definition, sequence,
comparison, worked_example, formula, code, diagram, graph. Visuals: text,
sequence, comparison, formula, code, diagram, graph. Capabilities: screen_content,
code_analysis, code_trace, math_calculation, simulation_specification,
animation_specification, diagram_specification, graph_specification. Sequence is
an array of short teaching steps. Prerequisite, misconception and example are
suggestions, not verified source claims; use empty strings when unjustified.
source_context must be an exact source excerpt or empty for requests without
content. Mark knowledge_needed when verified enrichment is needed. Missing data
and unsupported execution must remain unresolved. Do not execute code or
claim factual verification. Return JSON only."""


def messages(source):
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": source}]


def freeze(candidate_path, review_path, output):
    rows = [json.loads(s) for s in candidate_path.read_text().splitlines()]
    reviews = [json.loads(s) for s in review_path.read_text().splitlines()]
    if [r["id"] for r in rows] != [r["id"] for r in reviews] or rows != candidates():
        raise ValueError("Candidate or review identity mismatch")
    from .v5_review import Decision
    reviews = [Decision.model_validate(r).model_dump() for r in reviews]
    output.mkdir(parents=True, exist_ok=False)
    selected = {"train": [], "validation": []}
    annotations = []
    for row, review in zip(rows, reviews):
        Target.model_validate(row["target"])
        eligible = review["decision"] == "ok" and review["reason"] == "aligned"
        annotations.append({**row, "advisory_review": review, "eligible": eligible})
        if eligible:
            selected[row["split"]].append({"messages": messages(row["source"]) + [
                {"role": "assistant", "content": json.dumps(row["target"], ensure_ascii=False, separators=(",", ":"))}]})
    files = {"annotations.jsonl": encoded(annotations), "train.jsonl": encoded(selected["train"]),
             "valid.jsonl": encoded(selected["validation"])}
    manifest = {"version": "5.0.0", "status": "research_only", "selection_rule": "ok + aligned advisory review",
                "independent_human_review": False, "reviewer": "local Qwen3-4B 4-bit; same model family as student",
                "candidate_counts": dict(Counter(r["split"] for r in rows)),
                "selected_counts": {s: len(rs) for s, rs in selected.items()},
                "review_decisions": dict(Counter(r["decision"] for r in reviews)),
                "sha256": {n: hashlib.sha256(s.encode()).hexdigest() for n, s in files.items()}}
    for name, data in files.items():
        (output / name).write_text(data)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def required_capabilities(teaching, id_):
    caps = {"screen_content"}
    extra = {"diagram": "diagram_specification", "graph": "graph_specification",
             "code": "code_analysis", "formula": "math_calculation"}.get(teaching.visual)
    if extra:
        caps.add(extra)
    if teaching.visual == "sequence":
        caps.add("animation_specification")
    if id_ in ("list_syntax_1", "list_syntax_3", "merge_step_3"):
        caps.add("code_trace")
    return sorted(caps)


def bounded_checks():
    """Independent arithmetic checks on selected authored examples, not general truth."""
    checks = {
        "kinetic_energy": Fraction(1, 2) * 2 * 3**2 == 9,
        "fraction_sum": Fraction(1, 2) + Fraction(1, 3) == Fraction(5, 6),
        "fraction_division": Fraction(2, 3) / Fraction(4, 5) == Fraction(5, 6),
        "mean": Fraction(2+6, 2) == 4,
        "percentage": Fraction(100*(12-10), 10) == 20,
        "rate": Fraction(6, 3) == 2,
        "triangle": Fraction(4*3, 2) == 6,
        "variance": sum((x-2)**2 for x in (1, 3)) / 2 == 1,
        "conditional": Fraction(2, 4) == Fraction(1, 2),
        "spring": -2*3 == -6,
        "resistor": 2*3 == 6,
        "moles": Fraction(18, 18) == 1,
        "concentration": Fraction(2, 1) == 2,
        "balance_H": 2*2 == 2*2,
        "balance_O": 1*2 == 2,
    }
    if not all(checks.values()):
        raise ValueError("A curated arithmetic check failed")
    return checks


def candidates():
    rows = [json.loads(s) for s in QUEUE.read_text().splitlines()]
    all_seed, expansion = read_rows()
    reserved = {group(r) for r in all_seed + expansion if r["split"] in ("test", "acceptance")}
    sealed = set(json.loads((ROOT / "data/veim/sealed_v4/manifest.json").read_text())["families"])
    groups = {s: {group(r) for r in rows if r["split"] == s} for s in ("train", "validation")}
    if groups["train"] & groups["validation"] or any(g & (reserved | sealed) for g in groups.values()):
        raise ValueError("A reserved family crosses the candidate splits")
    result = []
    for row in rows:
        family, id_, source = row["family"], row["id"], row["original_input"]
        # V4 uses a shared family for biologically distinct concepts.
        key = ("osmosis" if id_.startswith("osmosis_") else "cell_boundary" if id_.startswith("cell_membrane_")
               else "conditional_probability" if id_.startswith("conditional_probability_")
               else "probability" if id_.startswith("probability_") else
               "distance_plot" if id_.startswith("distance_plot_") else
               "velocity_axes" if id_.startswith("velocity_axes_") else
               "fraction_addition" if id_.startswith("fraction_addition_") else
               "fraction_reciprocal" if id_.startswith("fraction_reciprocal_") else family)
        teaching = CATALOG[key]
        old_intent = row["reference_blueprint"]["intent"]
        intent = ("missing_information" if id_ in MISSING else "mixed" if id_ in CONTEXT else
                  "knowledge_request" if old_intent == "instruction_only" else "source_content")
        context = CONTEXT.get(id_, source if intent == "source_content" else "")
        if context and context not in source:
            raise ValueError("Context must be an exact source excerpt")
        outcome = OUTCOMES.get(id_, teaching.outcome)
        if id_ == "list_syntax_2":
            teaching = Teaching("Identify the name and integer value in a simple assignment.", "code", "code",
                                "Recognize a variable name and literal.", "Assignment prints the value.")
            outcome = teaching.outcome
        target = Target(intent=intent, topic=key.replace("_", " "), outcome=outcome,
            method=teaching.method, visual=teaching.visual, capabilities=required_capabilities(teaching, id_),
            sequence=["Review prerequisite: " + teaching.prerequisite, "Apply: " + outcome],
            prerequisite=teaching.prerequisite,
            misconception=teaching.misconception, example=teaching.example, source_context=context,
            knowledge_needed=intent in ("knowledge_request", "missing_information") or bool(teaching.example),
            unresolved=("Supply the requested data or code before performing this task." if intent == "missing_information"
                        else "Verify suggested knowledge before teaching." if intent == "knowledge_request" else ""))
        if target.outcome.strip() == source.strip():
            raise ValueError("Copied learning outcome")
        result.append({"id": id_, "family": family, "split": row["split"], "source": source,
            "target": target.model_dump(), "provenance": {
                "source": "synthetic V4 review queue", "annotation": "AI-assisted author proposal V5",
                "source_context": "exact source excerpt, not proof of outcome",
                "outcome_prerequisite_misconception_example": "derived teaching suggestions",
                "independent_review": "not performed", "uncertainty": "research_only",
                "deterministic_checks": "selected arithmetic only; no general factual verification"}})
    bounded_checks()
    return result


def encoded(rows):
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def write_candidates(path):
    path.mkdir(parents=True, exist_ok=True)
    rows = candidates()
    data = encoded(rows)
    with (path / "candidates.jsonl").open("x") as f:
        f.write(data)
    return {"rows": len(rows), "sha256": hashlib.sha256(data.encode()).hexdigest(),
            "intent": dict(Counter(r["target"]["intent"] for r in rows)),
            "arithmetic_checks": bounded_checks()}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    print(json.dumps(write_candidates(p.parse_args().output), indent=2))
