"""Compare frozen synthetic runs without treating agreement as educational truth."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from .baseline import ROOT, rule_prediction
from .hybrid_report import prediction
from .pretrained import benchmark_rows
from .semantic import generic_outcome
from .v5_data import OUT
from .v5_eval import rows_for


def read(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines()]


def coarse(intent):
    return {"source_content": "content", "knowledge_request": "instruction_only",
            "missing_information": "instruction_only", "unsupported_execution": "instruction_only"}.get(intent, intent)


def v5_prediction(target):
    if not target:
        return {"intent": "invalid", "fine_intent": "invalid", "method": "invalid",
                "visual_form": "invalid", "capabilities": [], "valid": False}
    return {"intent": coarse(target["intent"]), "fine_intent": target["intent"], "method": target["method"],
            "visual_form": target["visual"], "capabilities": target["capabilities"], "valid": True}


def classify(gold, pred):
    labels = sorted(set(gold) | set(pred))
    result = {}
    for label in labels:
        tp = sum(g == label and p == label for g, p in zip(gold, pred))
        fp = sum(g != label and p == label for g, p in zip(gold, pred))
        fn = sum(g == label and p != label for g, p in zip(gold, pred))
        precision = tp/(tp+fp) if tp+fp else 0
        recall = tp/(tp+fn) if tp+fn else 0
        result[label] = {"precision": precision, "recall": recall,
                         "f1": 2*precision*recall/(precision+recall) if precision+recall else 0,
                         "support": tp+fn}
    return {"correct": sum(g == p for g, p in zip(gold, pred)), "total": len(gold), "per_class": result}


def multivalue(gold, pred):
    tp = sum(len(set(g) & set(p)) for g, p in zip(gold, pred))
    fp = sum(len(set(p) - set(g)) for g, p in zip(gold, pred))
    fn = sum(len(set(g) - set(p)) for g, p in zip(gold, pred))
    precision = tp/(tp+fp) if tp+fp else 0
    recall = tp/(tp+fn) if tp+fn else 0
    return {"exact": sum(set(g) == set(p) for g, p in zip(gold, pred)), "total": len(gold),
            "micro_precision": precision, "micro_recall": recall,
            "micro_f1": 2*precision*recall/(precision+recall) if precision+recall else 0}


def overlap(a, b):
    words = lambda s: set(re.findall(r"\w+", s.casefold()))
    x, y = words(a), words(b)
    return len(x & y)/len(x | y) if x | y else 0


def report(cohort, base_path, tuned_path):
    rows = rows_for(cohort)
    base, tuned = read(base_path), read(tuned_path)
    if [r["id"] for r in rows] != [r["id"] for r in base] or [r["id"] for r in rows] != [r["id"] for r in tuned]:
        raise ValueError("Incomplete or mismatched evaluation")
    if any(r["adapter"] for r in base) or not all(r["adapter"] for r in tuned):
        raise ValueError("Expected base and frozen adapter runs")
    hashes = {r["adapter_sha256"] for r in tuned}
    if len(hashes) != 1 or None in hashes or any(r["revision"] != base[0]["revision"] for r in base + tuned):
        raise ValueError("Model or adapter identity changed")
    if cohort == "validation":
        annotations = {r["id"]: r for r in read(OUT / "annotations.jsonl") if r["split"] == "validation"}
        gold = [{**annotations[r["id"]]["target"], "intent": coarse(annotations[r["id"]]["target"]["intent"])}
                for r in rows]
        for g in gold:
            g["visual_form"] = g["visual"]
    elif cohort == "development":
        gold = rows
    else:
        raise ValueError("Lessons are visual demonstrations, not scored here")
    saved_v4 = json.loads((ROOT/"docs/veim/hybrid_v4.json").read_text())["cases"]
    systems = {"base": [], "tuned": [], "rules": [], "hybrid_v4": []}
    cases = []
    for r, g, b, t in zip(rows, gold, base, tuned):
        rule = rule_prediction(r["source"])
        rule["valid"] = None  # Rules do not emit a V5 or V4 blueprint.
        if cohort == "validation":
            v4 = prediction(b["v4"]["result"])
            v4["valid"] = b["v4"]["result"]["valid"]
        else:
            v4 = dict(saved_v4[r["id"]]["prediction"])
            v4["valid"] = saved_v4[r["id"]]["valid"]
        preds = {"base": v5_prediction(b["target"]), "tuned": v5_prediction(t["target"]),
                 "rules": rule, "hybrid_v4": v4}
        for name, pred in preds.items():
            systems[name].append(pred)
        case = {"id": r["id"], "gold_intent": g["intent"], "predictions": preds}
        if cohort == "validation":
            case["outcome_proxy"] = {}
            for name, result in (("base", b), ("tuned", t)):
                target = result["target"]
                case["outcome_proxy"][name] = {"token_jaccard": overlap(target["outcome"] if target else "", g["outcome"]),
                    "prerequisite_overlap": overlap(target["prerequisite"] if target else "", g["prerequisite"]),
                    "misconception_overlap": overlap(target["misconception"] if target else "", g["misconception"]),
                    "example_overlap": overlap(target["example"] if target else "", g["example"]),
                    "ready_content": bool(target and target["intent"] in ("source_content", "mixed")
                                          and target["source_context"] and not target["unresolved"]),
                    "source_linked": bool(target and target["source_context"] and target["source_context"] in r["source"]),
                    "copied_outcome": bool(target and target["outcome"].strip().casefold() == r["source"].strip().casefold()),
                    "knowledge_flag_correct": bool(target and target["knowledge_needed"] == g["knowledge_needed"]),
                    "unmarked_suggested_example": bool(target and target["example"] and
                        target["example"] not in r["source"] and not target["knowledge_needed"]),
                    "generic": bool(target and generic_outcome(target["outcome"])),
                    "fine_intent_correct": bool(target and target["intent"] == annotations[r["id"]]["target"]["intent"]),
                    "unsupported_content_claim": bool(target and target["intent"] in ("source_content", "mixed")
                        and g["intent"] == "instruction_only")}
        cases.append(case)
    content = [i for i, g in enumerate(gold) if g["intent"] in ("content", "mixed")]
    summary = {}
    for name, preds in systems.items():
        summary[name] = {"valid": None if name == "rules" else sum(bool(p.get("valid", True)) for p in preds), "rows": len(preds),
            "intent": classify([g["intent"] for g in gold], [p["intent"] for p in preds]),
            "content_method": classify([gold[i]["method"] or "none" for i in content],
                                       [preds[i]["method"] for i in content]),
            "content_visual": classify([gold[i]["visual_form"] or "none" for i in content],
                                       [preds[i]["visual_form"] for i in content]),
            "content_capabilities": multivalue([gold[i]["capabilities"] for i in content],
                                                [preds[i]["capabilities"] for i in content])}
        if cohort == "validation" and name in ("base", "tuned"):
            records = base if name == "base" else tuned
            summary[name]["fine_intent"] = classify(
                [annotations[r["id"]]["target"]["intent"] for r in rows],
                [r["target"]["intent"] if r["target"] else "invalid" for r in records])
            summary[name]["outcome_proxy"] = {
                "fine_intent_correct": sum(c["outcome_proxy"][name]["fine_intent_correct"] for c in cases),
                "generic": sum(c["outcome_proxy"][name]["generic"] for c in cases),
                "unsupported_content_claims": sum(c["outcome_proxy"][name]["unsupported_content_claim"] for c in cases),
                "unmarked_suggested_examples": sum(c["outcome_proxy"][name]["unmarked_suggested_example"] for c in cases),
                "ready_content": sum(c["outcome_proxy"][name]["ready_content"] for c in cases),
                **{key: sum(c["outcome_proxy"][name][key] for c in cases)
                   for key in ("source_linked", "copied_outcome", "knowledge_flag_correct")},
                **{"mean_" + key: sum(c["outcome_proxy"][name][key] for c in cases)/len(cases)
                   for key in ("token_jaccard", "prerequisite_overlap", "misconception_overlap", "example_overlap")}}
    return {"scope": "synthetic label agreement; lexical outcome proxy is not educational effectiveness",
            "adapter_sha256": next(iter(hashes)),
            "cohort": cohort, "summary": summary, "cases": cases,
            "runtime": {name: {"seconds": sum(r["seconds"] for r in records),
                              "generated_tokens": sum(r["tokens"] or 0 for r in records),
                              "peak_mlx_bytes": max((r.get("resources", {}).get("mlx_peak_bytes", 0)
                                                     for r in records), default=0) or None,
                              "peak_rss_bytes": max((r.get("resources", {}).get("peak_rss_bytes", 0)
                                                     for r in records), default=0) or None}
                        for name, records in (("base", base), ("tuned", tuned))}}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cohort", choices=("validation", "development"), required=True)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--tuned", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    a = p.parse_args()
    with a.report.open("x") as f:
        json.dump(report(a.cohort, a.base, a.tuned), f, indent=2, ensure_ascii=False)
        f.write("\n")
