"""Evaluate authored expectations and measure local planning, not educational quality."""
import argparse
import json
import statistics
import time
import tracemalloc
from pathlib import Path

from backend.app.decision.planner import plan
from .decision_cases import cases, make_input

VISUAL = {"diagram", "flowchart", "mind_map", "graph", "animation", "source_illustration"}


def evaluate_case(case):
    data = make_input(case)
    result = plan(data)
    selected = set(result.decisions[-1].selected)
    expected = set(case["any"])
    constraints = (set(case.get("required", [])) <= selected
                   and not selected.intersection(case.get("forbid", []))
                   and set(data.instructions.require) <= selected
                   and not selected.intersection(data.instructions.prohibit)
                   and not result.diagnostics)
    required = {}
    for row in result.coverage:
        if row.importance == "core" and row.objective_id:
            required.setdefault((row.concept_id, row.objective_id), []).append(row.state)
    planned = sum(all(state == "planned" for state in states) for states in required.values())
    coverage_ok = bool(required) and planned == len(required)
    fallback = case.get("fallback")
    fallback_ok = (None if not fallback else
                   any(f.preserves_objective and f.alternative in selected for f in result.fallbacks)
                   if fallback == "preserved" else
                   any(not f.preserves_objective and f.alternative is None for f in result.fallbacks)
                   and bool(result.unresolved))
    checks = {
        "acceptable_strategy": bool(selected & expected),
        "mandatory_constraints": constraints,
        "expected_coverage": coverage_ok if case["coverage"] == "all" else not coverage_ok and bool(result.unresolved),
        "fallback_suitability": fallback_ok,
        "unresolved_detection": bool(result.unresolved) if case["coverage"] == "partial" else None,
        "unnecessary_visualization": (bool(selected & VISUAL)
                                     if result.decisions[-1].visualization.necessity == "unnecessary" else None),
    }
    unsupported = [m for d in result.decisions for m in d.matches if not m.usable]
    requested = set(case.get("ops", []))
    rejected = [m for m in unsupported if m.operation in requested]
    chosen_operations = {op for d in result.decisions for candidate in d.candidates
                         if candidate.methods == d.selected and candidate.total is not None
                         for op in candidate.operations}
    scenes = result.bundle.scene_plan.scenes if result.bundle else []
    position = {}
    for s in scenes:
        for cid in s.concept_ids:
            position.setdefault(cid, []).append(s.order)
    ordering = all(dep in position and c.concept_id in position and
                   max(position[dep]) < min(position[c.concept_id])
                   for c in data.concepts for dep in c.prerequisites + c.dependencies)
    checks["prerequisite_ordering"] = ordering if any(c.prerequisites + c.dependencies for c in data.concepts) else None
    checks["unsupported_rejection"] = (all(
        m.operation not in chosen_operations and
        (m.capability is None or not any(c.capability == m.capability for s in scenes for c in s.contributions))
        for m in rejected) if rejected else None)
    checks["determinism"] = result.model_dump_json() == plan(data).model_dump_json()
    return {"name": case["name"], "split": case.get("split", "evaluation"),
            "selected": sorted(selected), "feasibility": result.feasibility, "checks": checks,
            "planned_objectives": planned, "required_objectives": len(required)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    fixtures = cases()
    results = [evaluate_case(c) for c in fixtures]
    metrics = {}
    for key in results[0]["checks"]:
        values = [r["checks"][key] for r in results if r["split"] == "evaluation" and r["checks"][key] is not None]
        metrics[key] = {"count": sum(values), "denominator": len(values)}
    metrics["unnecessary_visualization"] = {
        "count": metrics["unnecessary_visualization"]["count"],
        "denominator": metrics["unnecessary_visualization"]["denominator"]}
    samples = []
    data = [make_input(c) for c in fixtures]
    for _ in range(5):
        for d in data:
            start = time.perf_counter()
            plan(d)
            samples.append((time.perf_counter() - start) * 1000)
    tracemalloc.start()
    for d in data:
        plan(d)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    report = {"calibration_cases": sum(r["split"] == "calibration" for r in results),
              "evaluation_cases": sum(r["split"] == "evaluation" for r in results),
              "metrics_evaluation_only": metrics,
              "planned_objectives": sum(r["planned_objectives"] for r in results if r["split"] == "evaluation"),
              "required_objectives": sum(r["required_objectives"] for r in results if r["split"] == "evaluation"),
              "benchmark": {"runs": len(samples), "median_ms": statistics.median(samples),
                            "max_ms": max(samples), "python_tracemalloc_peak_bytes": peak},
              "cases": results}
    content = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content)
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()
