"""Prepare reviewed-before-use blueprint examples; no training is performed."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from .baseline import ROOT, group, read_rows
from .pretrained import Draft, DraftObjective, compile_draft
from .dimensions import dimensions

# Preserve V2 as historical evidence; quarantine known weak annotations in V3.
QUARANTINE = {
    "fraction_addition_3": "Numerator definition does not teach addition.",
    "energy_3": "Measurement sequence omits the energy formula.",
    "distance_plot_2": "Axis units alone do not establish a distance plot.",
    "network_links_2": "No concrete graph is provided.",
    "linear_equation_2": "Calculation lacks an expression and value.",
    "database_index_1": "Query-dependent behavior is oversimplified.",
}

# V2 used family-wide teaching labels. These row-level corrections remain author
# judgments, not independent review. V2 itself is preserved for comparison.
OVERRIDES = {id_: ("example", "worked_example", "text") for id_ in (
    "ratio_unit_2", "triangle_area_2", "fraction_reciprocal_2", "atom_number_2",
    "sample_bias_2", "percent_change_2", "variance_calc_2")}
OVERRIDES.update({"spring_force_2": ("definition", "definition", "text"),
                  "conditional_probability_2": ("definition", "definition", "text")})


def dimension_mapping():
    direct = {"concept_category": "category", "teaching_methodology": "objectives[].method",
              "visualization_type": "objectives[].visualization", "learning_objectives": "objectives[].quote",
              "prerequisite_knowledge": "objectives[].depends_on (within-plan only)"}
    result = []
    for d in dimensions():
        status = ("target_proxy" if d.id in direct else "deterministic_only" if d.id in (
            "source_fidelity", "logical_consistency", "mathematical_correctness", "code_execution_correctness")
                  else "human_or_independent_evidence" if d.role == "measured" else "not_trained")
        result.append({"dimension": d.id, "role": d.role, "training_use": status,
                       "field": direct.get(d.id), "unknown": d.unknown, "not_applicable": d.not_applicable})
    return result

def reference(row):
    objectives = []
    for quote in row["objective_evidence"]:
        if not row["method"]:
            raise ValueError("Content has no teaching method")
        if len(quote) > 240:
            raise ValueError("Source quote exceeds outcome bound")
        objectives.append(DraftObjective(quote=quote, outcome=quote, method=row["method"],
            visual=row["visual_form"], capabilities=row["capabilities"], depends_on=[],
            worked_example=quote if row["method"] == "worked_example" else None))
    unresolved = ["Source content is required."] if row["intent"] == "instruction_only" else []
    if row["needs_example"]:
        unresolved.append("A worked example requires evidence.")
    draft = Draft(intent=row["intent"], category=row["category"], objectives=objectives,
                  misconceptions=[], unresolved=unresolved)
    return draft, compile_draft(row["source"], draft)


def prepare():
    seed, expanded = read_rows()
    rows = seed + expanded
    splits = defaultdict(set)
    for row in rows:
        splits[group(row)].add(row["split"])
    output = {"train": [], "validation": []}
    excluded = {}
    for row in rows:
        id_ = row["id"]
        if id_ in QUARANTINE:
            excluded[id_] = QUARANTINE[id_]
        elif len(splits[group(row)]) != 1:
            excluded[id_] = "Related family crosses original splits."
        elif row["split"] in output:
            try:
                if id_ in OVERRIDES:
                    category, method, visual = OVERRIDES[id_]
                    row = {**row, "category": category, "method": method, "visual_form": visual,
                           "capabilities": ["screen_content"]}
                draft, blueprint = reference(row)
            except ValueError:
                excluded[id_] = "Reference failed typed source validation."
                continue
            from .pretrained import SYSTEM
            messages = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": "Source text (JSON string): " + json.dumps(row["source"], ensure_ascii=False)},
                        {"role": "assistant", "content": draft.model_dump_json()}]
            output[row["split"]].append({"id": id_, "family": group(row), "review": row["review"],
                "messages": messages, "blueprint": blueprint.model_dump()})
    return output, excluded


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    output, excluded = prepare()
    root = ROOT / "data/veim/blueprints_v3"
    manifest = {"version": "3.0.0", "status": "candidate_only_no_training", "excluded": excluded,
                "row_label_corrections": {k: list(v) for k, v in OVERRIDES.items()},
                "counts": {k: len(v) for k, v in output.items()},
                "review": {k: dict(Counter(r["review"] for r in v)) for k, v in output.items()}, "sha256": {}}
    for split, rows in output.items():
        # Keep full blueprints alongside MLX chat records for audit, never in the chat schema.
        for suffix, items in (("chat", [{"messages": r["messages"]} for r in rows]), ("reference", rows)):
            data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items)
            name = ("train.jsonl" if split == "train" else "valid.jsonl") if suffix == "chat" else f"{split}_reference.jsonl"
            manifest["sha256"][name] = hashlib.sha256(data.encode()).hexdigest()
            if args.write:
                root.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(data)
    if args.write:
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        (ROOT / "docs/veim/dimension_targets_v3.json").write_text(json.dumps(dimension_mapping(), indent=2) + "\n")
    print(json.dumps(manifest["counts"]), "excluded", len(excluded))


if __name__ == "__main__":
    main()
