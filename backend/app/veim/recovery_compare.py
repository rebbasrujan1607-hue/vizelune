"""Summarize the fixed six synthetic development cases; never opens holdout."""
import argparse
import json
from pathlib import Path

from .baseline import ROOT
from .propose import propose
from .recovery_run import IDS
from .v5_eval import parse, rows_for


def read_rows(path):
    return {r["id"]: r for r in map(json.loads, path.read_text().splitlines())}


def compare(run):
    sources = {r["id"]: r["source"] for r in rows_for("validation")}
    saved = read_rows(ROOT / "storage/veim/v5_evaluation_batch2/validation_base.jsonl")
    variants = {v: read_rows(run / f"{v}.jsonl") for v in ("base", "tuned")}
    cases = []
    for id_ in IDS:
        source = sources[id_]
        local = propose(source)
        v4 = saved[id_]["v4"]["result"]
        case = {"id": id_, "source": source,
                "rules": {"intent": local.intent, "objectives": [
                    o.model_dump() for o in local.objectives], "unresolved": local.unresolved},
                "v4": {"valid": v4["valid"], "plan": v4.get("plan"), "error": v4.get("error")}}
        for v, rows in variants.items():
            r = rows[id_]
            entry = {"choice": r["compiled"], "teaching": r["teaching"]}
            if "prefill_diagnostic" in r:
                p = r["prefill_diagnostic"]
                target, error = parse(source, p["text"])
                entry["prefill"] = {**p, "source_schema_valid": target is not None, "error": error}
            case[v] = entry
        cases.append(case)
    return {"scope": "Six inspected synthetic validation cases; no sealed holdout",
            "warning": "Schema and source linkage do not establish factual or teaching quality.",
            "cases": cases}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    with a.output.open("x") as f:
        json.dump(compare(a.run), f, ensure_ascii=False, indent=2)
        f.write("\n")
