"""Offline evaluation. No network, training, generation or private job access."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5

from .contracts import Blueprint, Example
from .dimensions import DimensionAnnotation, dimensions
from .propose import propose
from .quality import assess, missing_example, reference_coverage

ROOT = Path(__file__).resolve().parents[3]
SEED = ROOT / "data/veim/seed_v1.jsonl"
PRIORITY = ("code", "formula", "graph", "diagram", "sequence", "comparison", "worked_example", "definition")


def load_examples(path=SEED):
    examples = [Example.model_validate_json(line) for line in Path(path).read_text().splitlines() if line.strip()]
    ids, families, sources = set(), {}, {}
    for e in examples:
        if e.id in ids:
            raise ValueError("Duplicate example ID")
        ids.add(e.id)
        if families.setdefault(e.family, e.split) != e.split:
            raise ValueError("A family crosses splits")
        normalized = " ".join(e.source.casefold().split())
        if sources.setdefault(normalized, e.split) != e.split:
            raise ValueError("Duplicate source crosses splits")
    if not examples:
        raise ValueError("Empty dataset")
    return examples


def primary_method(blueprint):
    methods = {o.method for o in blueprint.objectives}
    return next((m for m in PRIORITY if m in methods), None)


def near_duplicates(examples):
    """Flag high token overlap across splits for review; not a paraphrase detector."""
    tokens = [set(re.findall(r"\w+", e.source.casefold())) for e in examples]
    return [[a.id, b.id] for i, a in enumerate(examples) for j, b in enumerate(examples[:i])
            if a.split != b.split and min(len(tokens[i]), len(tokens[j])) >= 6
            and len(tokens[i] & tokens[j]) / len(tokens[i] | tokens[j]) >= .85]


def legacy_method(example, snapshot):
    # Map existing E04 profile vocabulary to the seed's teaching vocabulary.
    # The production workflow has no explicit intent classifier.
    from ..intelligence.models import IntelligenceInput
    from ..intelligence.workflow import plan_intelligence
    p = plan_intelligence(IntelligenceInput(job_id=uuid5(NAMESPACE_URL, example.id),
        explanation=example.source), snapshot=snapshot, block_chars=240)
    if not p.review_passed or not p.decision or p.decision.feasibility != "feasible":
        return None
    methods = {m for profile in p.learning_profiles for m in profile.methods}
    mapping = {"code": "code", "formula": "formula", "sequence": "sequence",
               "comparison": "comparison", "logic": "diagram", "graph": "graph",
               "relationship": "diagram", "statement": "definition"}
    mapped = {mapping[m] for m in methods if m in mapping}
    return next((m for m in PRIORITY if m in mapped), None)


def evaluate(examples, include_legacy=True):
    if include_legacy:
        from ..orchestration.registry import registry
        snapshot = registry()
    rows, metrics = [], defaultdict(Counter)
    for e in examples:
        b = propose(e.source)
        checks = assess(b)
        method = primary_method(b)
        caps = {c for o in b.objectives for c in o.required_capabilities}
        legacy = legacy_method(e, snapshot) if include_legacy else None
        row = {"id": e.id, "family": e.family, "split": e.split, "intent": b.intent,
               "method": method, "status": b.status, "legacy_method": legacy}
        rows.append(row)
        m = metrics[e.split]
        m["examples"] += 1
        m["intent_correct"] += b.intent == e.intent
        m["method_correct"] += method == e.method
        m["source_partition_valid"] += any(c.criterion == "source_fidelity" and c.state == "passed" for c in checks)
        coverage = reference_coverage(b, e.objective_evidence)
        m["reference_evidence_total"] += len(coverage)
        m["reference_evidence_covered"] += sum(coverage)
        visual = method if method in ("sequence", "comparison", "formula", "code", "diagram", "graph") else (
            "text" if method else "none")
        m["visual_form_correct"] += visual == e.visual_form
        if e.intent in ("content", "mixed"):
            m["content_examples"] += 1
            m["legacy_method_correct"] += legacy == e.method
            m["capability_exact"] += caps == set(e.capabilities)
        if e.intent == "instruction_only":
            m["instruction_examples"] += 1
            m["instruction_abstentions"] += b.status == "needs_content" and not b.objectives
        m["missing_example_correct"] += missing_example(b.source, b.spans) == e.needs_example
    return {"version": "1.0.0", "scope": "synthetic structural labels; no human teaching scores",
            "legacy_intent": "not available", "legacy_method": "mapped E04 profile, not rendered quality",
            "near_duplicate_flags": near_duplicates(examples),
            "distribution": dict(Counter(e.subject for e in examples)),
            "metrics": {k: dict(v) for k, v in sorted(metrics.items())}, "rows": rows}


def schema_document():
    return {"version": "1.0.0", "blueprint": Blueprint.model_json_schema(),
            "example": Example.model_json_schema(), "dimension_annotation": DimensionAnnotation.model_json_schema(),
            "dimensions": [d.model_dump() for d in dimensions()]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = evaluate(load_examples())
    files = {ROOT / "docs/veim/baseline_v1.json": report, ROOT / "docs/veim/contracts_v1.json": schema_document()}
    for path, data in files.items():
        rendered = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.write:
            path.write_text(rendered)
        elif args.check:
            if not path.exists() or path.read_text() != rendered:
                raise SystemExit("VEIM artifact drift: " + str(path))
    print(json.dumps(report["metrics"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
