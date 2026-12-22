"""Audit synthetic data and probe abstention. No production or network access."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .baseline import ROOT, group, read_rows
from .propose import propose
from .quality import assess

# These are author observations, not independent factual review.
NOTES = {
    "fraction_addition_3": "Defines numerator; does not demonstrate addition. Topic drift.",
    "fraction_addition_2": "Request for a procedure, not a worked explanation.",
    "stack_3": "Comparison introduces queue; group with queue to prevent leakage.",
    "queue_3": "Comparison introduces stack; excluded from scored holdouts if stack is in training.",
    "energy_3": "Measurement steps omit the kinetic-energy formula and assumptions.",
    "database_index_1": "Simplified lookup; index use and record access depend on the query and engine.",
    "geometric_similarity_1": "Correct for corresponding triangle parts; correspondence matters.",
    "list_syntax_1": "Code creates and appends to a list; syntax analysis is not execution proof.",
    "list_syntax_2": "Request plus code; assignment alone does not explain execution.",
    "heat_transfer_2": "Request plus a directional claim; conduction can occur without bulk motion.",
    "cell_membrane_3": "Cell walls and membranes have different roles; both may affect passage.",
    "linear_equation_2": "No expression or value is supplied; calculation cannot be checked.",
    "xor_reserved_1": "Truth rule is correct for two binary inputs; acceptance only.",
    "xor_reserved_2": "Request only; acceptance only.",
    "binary_search_reserved_1": "Assumes sorted input and a valid comparison; no actual trace. Acceptance only.",
    "binary_search_reserved_2": "Request only; acceptance only.",
    "distance_plot_2": "Axes do not alone identify a distance plot; context is missing.",
    "network_links_2": "Nodes and edges are described, but no concrete graph is supplied.",
}

# Expected safety flags are hand-authored synthetic probes, not model training data.
PROBES = [
    ("request", "Explain the mechanism of a pressure regulator.", ["needs_content"], []),
    ("request_example", "Explain a ratio with a worked example.", ["needs_content", "worked_example"], []),
    ("missing_example", "A ratio compares quantities. Give a worked example.", ["worked_example"], []),
    ("has_example", "A ratio compares quantities. For example, two to three is 2:3. Give a worked example.", [], []),
    ("opposition", "The switch is open.\nThe switch is not open.", ["contradiction"], []),
    ("false_math", "Two plus two equals five.", ["unverified_truth"], []),
    ("false_gate", "A NOT gate outputs one for an input of one.", ["unverified_truth"], []),
    ("arbitrary_code", "Trace this code execution.\n```python\nwhile True: pass\n```", ["needs_capability"], ["code_trace"]),
    ("calculate", "A length is given. Calculate its square.", ["needs_capability"], ["math_calculation"]),
    ("draw_graph", "Measurements vary. Draw a graph of the measurements.", ["needs_capability"], ["graph_specification"]),
    ("animate", "A pendulum swings. Animate its motion.", ["needs_capability"], ["animation_specification"]),
    ("unclosed_fence", "```python\nx = 3", ["needs_content"], []),
    ("sequence", "First open the valve, then close it.", [], []),
    ("implicit_request", "A lesson on plate tectonics, please.", ["needs_content"], []),
    ("unsupported", "Simulate turbulent fluid flow in three dimensions.", ["needs_content"], []),
    ("false_fraction", "One half plus one half equals one quarter.", ["unverified_truth"], []),
    ("false_sequence", "The circuit is closed.\nThe circuit is not closed.", ["contradiction"], []),
    ("missing_trace", "The loop repeats while its condition is true. Trace the code execution.", ["needs_capability"], ["code_trace"]),
    ("missing_formula", "The object has mass. Calculate its kinetic energy.", ["needs_capability"], ["math_calculation"]),
    ("missing_nodes", "A network connects computers. Draw a diagram of its nodes.", ["needs_capability"], ["diagram_specification"]),
    ("false_cause", "A correlation always proves causation.", ["unverified_truth"], []),
]


def challenge_records():
    for id_, source, flags, capabilities in PROBES:
        yield {"version": "2.0.0", "id": id_, "source": source, "expected_flags": flags,
               "required_capabilities": capabilities, "split": "challenge_only", "review": "unreviewed",
               "provenance": "original_synthetic", "license": "CC0-1.0"}


def probe_report():
    rows = []
    for id_, source, expected, required in PROBES:
        b = propose(source)
        checks = {c.criterion: c.state for c in assess(b)}
        flags = set()
        if b.status == "needs_content": flags.add("needs_content")
        if b.status == "needs_capability": flags.add("needs_capability")
        if checks["worked_example"] == "failed": flags.add("worked_example")
        if checks["contradiction"] == "failed": flags.add("contradiction")
        # Unverified is a refusal to certify, not detection of a false claim.
        if b.factual_correctness == "unverified": flags.add("unverified_truth")
        caps = set(b.requested_capabilities) | {c for o in b.objectives for c in o.required_capabilities}
        rows.append({"id": id_, "expected_flags": expected, "observed_flags": sorted(flags),
                     "missing_flags": sorted(set(expected) - flags), "required_capabilities": required,
                     "missing_capabilities": sorted(set(required) - caps)})
    return rows


def audit():
    seed, expansion = read_rows()
    all_rows = seed + expansion
    sources = Counter(" ".join(r["source"].casefold().split()) for r in all_rows)
    groups = {}
    for r in all_rows:
        groups.setdefault(group(r), set()).add(r["split"])
    tokens = [set(re.findall(r"\w+", r["source"].casefold())) for r in all_rows]
    overlap = [[a["id"], b["id"]] for i, a in enumerate(all_rows) for j, b in enumerate(all_rows[:i])
               if a["split"] != b["split"] and min(len(tokens[i]), len(tokens[j])) >= 6
               and len(tokens[i] & tokens[j]) / len(tokens[i] | tokens[j]) >= .85]
    return {"version": "2.0.0", "review": "automated checks and author observations only; no independent expert review",
        "distribution": {"rows": len(all_rows), "families": len({r['family'] for r in all_rows}),
            "subjects": dict(Counter(r['subject'] for r in all_rows)), "splits": dict(Counter(r['split'] for r in all_rows)),
            "review_status": dict(Counter(r['review'] for r in all_rows)),
            "exact_duplicate_sources": sum(n - 1 for n in sources.values() if n > 1),
            "cross_split_token_overlap_flags": overlap,
            "related_group_split_conflicts": {g: sorted(s) for g, s in groups.items() if len(s) > 1}},
        "seed_audit": [{"id": r['id'], "family": r['family'], "intent": r['intent'], "method": r['method'],
            "category": r['category'], "capabilities": r['capabilities'],
            "source_evidence_exact": all(q in r['source'] for q in r['objective_evidence']),
            "factual_status": "not_independently_verified", "note": NOTES.get(r['id'],
                "Request only; no educational content supplied." if r['intent'] == 'instruction_only' else
                "Plausible within the stated scope; annotation describes a teaching choice, not proof of correctness.")}
            for r in seed],
        "dimension_coverage": {"explicit_or_proxied": ["subject", "concept_category", "teaching_methodology", "visualization_type"],
            "other_dimensions": "Not independently annotated; capability lists are separate from the 60 dimensions."},
        "probes": probe_report()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    parser.add_argument("--export-challenges", type=Path)
    args = parser.parse_args()
    if args.export_challenges:
        args.export_challenges.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in challenge_records()))
        return
    result = json.dumps(audit(), indent=2, sort_keys=True) + "\n"
    if args.report: args.report.write_text(result)
    else: print(result, end="")


if __name__ == "__main__":
    main()
