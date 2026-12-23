"""Compare frozen synthetic runs. Never evaluates the sealed future holdout."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from .baseline import ROOT, TARGETS, metrics, predict, rule_prediction
from .benchmark_report import draft_prediction
from .pretrained import benchmark_rows, supplement_rows
from .evaluate import PRIORITY
from .propose import propose
from .capabilities import assess_capabilities
from .audit_v2 import PROBES
from .semantic_indexed import IndexedPlan
from ..orchestration.registry import registry


def read(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def prediction(record):
    if not record["valid"]:
        return {"intent":"invalid", "category":"invalid", "method":"invalid", "visual_form":"invalid", "capabilities":[]}
    p = record["plan"]; decisions = p["pedagogy"]
    method = next((m for m in PRIORITY if any(d["method"] == m for d in decisions)), "none")
    visual = next((d["visual"] for d in decisions if d["method"] == method), "none")
    return {"intent":p["understanding"]["intent"], "category":p["understanding"]["category"],
            "method":method, "visual_form":visual, "capabilities":sorted({c for d in decisions for c in d["capabilities"]})}


def structural_stage(record):
    if record.get("generation_source") == "deterministic_preflight":
        return "preflight_abstention"
    try:
        IndexedPlan.model_validate_json(record["output"])
    except ValueError:
        return "typed_invalid"
    return "compiled" if record["valid"] else "relationship_invalid"


def compare(new_path, old_path, model_path, semantic_path=None):
    import joblib
    expected = json.loads((ROOT/"docs/veim/smoke_v2.json").read_text())["artifact_sha256"]
    if hashlib.sha256(Path(model_path).read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected baseline artifact hash")
    rows, new, old = benchmark_rows(), read(new_path), read(old_path)
    if [r["id"] for r in rows] != [r["id"] for r in new] or [r["id"] for r in rows] != [r["id"] for r in old]:
        raise ValueError("Benchmark run is incomplete or mismatched")
    models = joblib.load(model_path)["models"]  # hash-pinned local artifact only
    tfidf = predict(models, [r["source"] for r in rows])
    rules = [rule_prediction(r["source"]) for r in rows]
    groups, probes, cases = defaultdict(list), [], {}
    expected_caps = {"probe_"+id_: caps for id_,_,_,caps in PROBES if caps}
    snap = registry()
    for row, n, o, t, rule in zip(rows,new,old,tfidf,rules):
        pred = prediction(n)
        if row["cohort"] == "capability_challenge":
            required = set(expected_caps[row["id"]])
            deterministic = set(propose(row["source"]).requested_capabilities)
            selected = set(pred["capabilities"]) | deterministic
            checks = assess_capabilities(selected, snap, prepared=())
            probes.append({"id":row["id"], "required":sorted(required), "detected":sorted(selected),
                "model_detected":sorted(set(pred["capabilities"]) & required),
                "deterministic_detected":sorted(deterministic & required),
                "missing":sorted(required-selected), "unprepared":sorted(c.capability for c in checks if c.state != "prepared")})
            continue
        concepts = n.get("plan",{}).get("understanding",{}).get("concepts",[])
        evidence = row["objective_evidence"]
        coverage = sum(any(q in c for c in concepts) for q in evidence)
        groups[row["cohort"]].append((row,n,o,t,rule,pred,coverage))
        cases[row["id"]] = {"valid":n["valid"], "structure":structural_stage(n), "error":n.get("error"), "prediction":pred,
                           "unresolved":n.get("blueprint",{}).get("unresolved",[]),
                           "blueprint_status":n.get("blueprint",{}).get("status"),
                           "evidence_covered":coverage, "evidence_total":len(evidence),
                           "checks":n.get("checks", [])}
    summary = {"scope":"synthetic agreement; not educational effectiveness", "cohorts":{},
               "capability_probes":probes, "cases":cases}
    summary["routing"] = dict(Counter(r.get("generation_source", "local_qwen") for r in new))
    for name, entries in groups.items():
        gold=[e[0] for e in entries]
        summary["cohorts"][name] = {"rows":len(entries), "valid":sum(e[1]["valid"] for e in entries),
            "content_without_unresolved":sum(e[1]["valid"] and e[1].get("blueprint",{}).get("status") == "needs_review"
                and not e[1].get("blueprint",{}).get("unresolved") for e in entries),
            "hybrid":metrics(gold,[e[5] for e in entries],TARGETS),
            "original_qwen":metrics(gold,[draft_prediction(e[2]) for e in entries],TARGETS),
            "tfidf":metrics(gold,[e[3] for e in entries],TARGETS),
            "rules":metrics(gold,[e[4] for e in entries],("intent","method","visual_form","capabilities")),
            "source_evidence": [sum(e[6] for e in entries),sum(len(e[0]["objective_evidence"]) for e in entries)]}
    summary["runtime"] = {"cases":len(new), "requests":sum(len(r.get("attempts", [r])) for r in new),
        "seconds":sum(r["seconds"] for r in new),
        "generated_tokens":sum(sum(a.get("generation_tokens") or 0 for a in r.get("attempts", [r])) for r in new),
        "peak_mlx_gb":max(r.get("peak_mlx_gb") or 0 for r in new)}
    if semantic_path:
        sr, records = supplement_rows(), read(semantic_path)
        if [r["id"] for r in sr] != [r["id"] for r in records]:
            raise ValueError("Incomplete semantic probes")
        checks=[]
        for row,rec in zip(sr,records):
            p=rec.get("plan",{}); concepts=p.get("understanding",{}).get("concepts",[])
            decisions=p.get("pedagogy",[])
            links=sum(any(b.casefold() in concepts[d["concept"]].casefold() and any(
                a.casefold() in concepts[decisions[i]["concept"]].casefold() for i in d["prerequisites"])
                for d in decisions) for a,b in row["dependencies"])
            predicted={x.casefold() for x in p.get("understanding",{}).get("misconceptions",[])}
            expected={x.casefold() for x in row["misconceptions"]}
            checks.append({"id":row["id"], "valid":rec["valid"], "links_correct":links,
                "links_total":len(row["dependencies"]), "misconceptions_correct":len(predicted & expected),
                "misconceptions_expected":len(expected), "misconceptions_extra":len(predicted-expected)})
        summary["semantic_probes"]=checks
    return summary


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for arg in ("new","old","tfidf","report"):
        p.add_argument("--"+arg, required=True)
    p.add_argument("--semantic")
    a=p.parse_args()
    Path(a.report).write_text(json.dumps(compare(a.new,a.old,a.tfidf,a.semantic),indent=2,sort_keys=True)+"\n")
