"""Compare offline outputs on identical frozen rows. No model inference here."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from .audit_v2 import PROBES
from .baseline import ROOT, TARGETS, metrics, predict, rule_prediction
from .evaluate import PRIORITY, legacy_method
from .pretrained import benchmark_rows, TEMPLATE_VERSION, REVISION, Draft, compile_draft
from .capabilities import assess_capabilities


def draft_prediction(record):
    if not record["valid"]:
        return {"intent": "invalid", "category": "invalid", "method": "invalid",
                "visual_form": "invalid", "capabilities": []}
    d = record["draft"]
    methods = {o["method"] for o in d["objectives"]}
    method = next((m for m in PRIORITY if m in methods), "none")
    visual = next((o["visual"] for o in d["objectives"] if o["method"] == method), "none")
    return {"intent": d["intent"], "category": d["category"], "method": method, "visual_form": visual,
            "capabilities": sorted({c for o in d["objectives"] for c in o["capabilities"]})}


def failure_stage(source, record):
    if record["valid"]:
        return None
    try:
        parsed = json.loads(record["output"].strip())
    except ValueError:
        return "json_syntax_or_truncation"
    try:
        draft = Draft.model_validate(parsed)
    except ValueError:
        return "draft_schema"
    try:
        compile_draft(source, draft)
    except ValueError:
        return "source_or_relationship"
    return "unclassified"


def report(path, model_path):
    import joblib
    from ..orchestration.registry import registry
    rows = benchmark_rows()
    records = [json.loads(s) for s in Path(path).read_text().splitlines()]
    if [r["id"] for r in records] != [r["id"] for r in rows]:
        raise ValueError("Benchmark is incomplete or out of order")
    if any(r["revision"] != REVISION or r["template"] != TEMPLATE_VERSION for r in records):
        raise ValueError("Benchmark revision mismatch")
    # Only load the locally trained, hash-verified project artifact.
    expected = json.loads((ROOT / "docs/veim/smoke_v2.json").read_text())["artifact_sha256"]
    if hashlib.sha256(Path(model_path).read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected TF-IDF artifact")
    models = joblib.load(model_path)["models"]
    tfidf = predict(models, [r["source"] for r in rows])
    rules = [rule_prediction(r["source"]) for r in rows]
    snapshot = registry()
    results = defaultdict(list)
    probe_gold = {"probe_" + id_: caps for id_, _, _, caps in PROBES if caps}
    probes = []
    for row, rec, ml, rule in zip(rows, records, tfidf, rules):
        q = draft_prediction(rec)
        needed = set(q["capabilities"]) | set(row.get("capabilities", []))
        capability_evidence = [c.model_dump() for c in assess_capabilities(needed, snapshot, prepared=())]
        if row["cohort"] == "capability_challenge":
            required = set(probe_gold[row["id"]])
            from .propose import propose
            requested = set(propose(row["source"]).requested_capabilities)
            probes.append({"id": row["id"], "valid": rec["valid"], "required": sorted(required),
                "qwen_missing": sorted(required - set(q["capabilities"])),
                "tfidf_missing": sorted(required - set(ml["capabilities"])),
                "rules_missing": sorted(required - requested),
                "capability_evidence": [c.model_dump() for c in assess_capabilities(required, snapshot, prepared=())]})
            continue
        quotes = [o["quote"] for o in rec.get("draft", {}).get("objectives", [])]
        gold = row["objective_evidence"]
        covered = sum(any(g in qquote for qquote in quotes) for g in gold)
        legacy = legacy_method(SimpleNamespace(**row), snapshot) if row["intent"] in ("content", "mixed") else None
        failures = [name for name in ("intent", "category", "method", "visual_form")
                    if q[name] != (row[name] or "none")]
        if set(q["capabilities"]) != set(row["capabilities"]): failures.append("capabilities")
        if not rec["valid"]: failures.append("invalid_blueprint")
        if covered != len(gold): failures.append("source_objective_evidence")
        results[row["cohort"]].append((row, rec, q, ml, rule, legacy, covered, failures, capability_evidence))
    summary = {"scope": "synthetic structural agreement, not educational effectiveness", "cohorts": {},
               "capability_challenge": probes, "per_example": {}}
    for cohort, entries in results.items():
        gold = [e[0] for e in entries]
        q = [e[2] for e in entries]
        ml = [e[3] for e in entries]
        rule = [e[4] for e in entries]
        content = [e for e in entries if e[0]["intent"] in ("content", "mixed")]
        times = [e[1]["seconds"] for e in entries]
        abstain = [(e[0]["intent"] == "instruction_only", e[2]["intent"] == "instruction_only") for e in entries]
        tp = sum(a and b for a, b in abstain)
        fp = sum(not a and b for a, b in abstain)
        fn = sum(a and not b for a, b in abstain)
        summary["cohorts"][cohort] = {"rows": len(entries), "valid_blueprints": sum(e[1]["valid"] for e in entries),
            "validation_failures": dict(Counter(failure_stage(e[0]["source"], e[1]) for e in entries if not e[1]["valid"])),
            "qwen": metrics(gold, q, TARGETS), "tfidf": metrics(gold, ml, TARGETS),
            "rules": metrics(gold, rule, ("intent", "method", "visual_form", "capabilities")),
            "legacy_e04": {"content_rows": len(content), "method_correct": sum(e[5] == e[0]["method"] for e in content),
                            "no_feasible_mapping": sum(e[5] is None for e in content)},
            "source_evidence_covered": sum(e[6] for e in entries),
            "source_evidence_total": sum(len(e[0]["objective_evidence"]) for e in entries),
            "seconds_total": sum(times), "seconds_mean": sum(times)/len(times),
            "generation_tokens": sum(e[1]["generation_tokens"] or 0 for e in entries),
            "prompt_tokens": sum(e[1]["prompt_tokens"] or 0 for e in entries),
            "instruction_abstention": {"true_positive": tp, "false_positive": fp, "false_negative": fn,
                "precision": tp/(tp+fp) if tp+fp else 0, "recall": tp/(tp+fn) if tp+fn else 0},
            "worked_example_requests": sum(bool(e[0].get("needs_example")) for e in entries),
            "prerequisite_and_misconception_quality": "No independent labels; unscored"}
        for row, rec, qp, mp, rp, legacy, covered, failures, evidence in entries:
            summary["per_example"][cohort + ":" + row["id"]] = {"valid": rec["valid"], "error": rec.get("error"),
                "qwen": qp, "tfidf": mp, "rules": rp, "legacy_method": legacy,
                "evidence_covered": covered, "evidence_total": len(row["objective_evidence"]), "failures": failures,
                "capability_evidence": evidence, "execution_authorized": False,
                "validation_failure": failure_stage(row["source"], rec)}
    summary["load_seconds"] = records[0]["load_seconds"]
    total_seconds = sum(r["seconds"] for r in records)
    total_generated = sum(r["generation_tokens"] or 0 for r in records)
    summary["runtime"] = {"requests": len(records), "seconds": total_seconds,
        "prompt_tokens": sum(r["prompt_tokens"] or 0 for r in records), "generation_tokens": total_generated,
        "end_to_end_generation_tokens_per_second": total_generated / total_seconds if total_seconds else 0,
        "scope": "includes prompt processing and decoding, excludes model load"}
    summary["peak_mlx_gb"] = max(r.get("peak_mlx_gb", r.get("peak_mlx_gib", 0)) or 0 for r in records)
    summary["peak_process_rss_bytes"] = max(r["peak_rss"] for r in records)  # macOS units
    summary["revision"] = REVISION
    summary["template"] = TEMPLATE_VERSION
    return summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--tfidf", required=True)
    p.add_argument("--report", required=True)
    p.add_argument("--samples", help="Write fixed synthetic example outputs for review")
    args = p.parse_args()
    Path(args.report).write_text(json.dumps(report(args.run, args.tfidf), indent=2, sort_keys=True) + "\n")
    if args.samples:
        ids = {"mod_remainder", "multiplexer", "catalyst"}
        samples = [{k: r[k] for k in ("id", "valid", "blueprint", "error") if k in r}
                   for r in map(json.loads, Path(args.run).read_text().splitlines()) if r["id"] in ids]
        Path(args.samples).write_text(json.dumps(samples, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
