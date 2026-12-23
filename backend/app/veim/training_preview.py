"""Mechanical, review-only conversion of reference blueprints to semantic targets."""
import argparse
from collections import Counter
import json
from pathlib import Path

from .review_package import forms
from .semantic_indexed import SYSTEM, fragments, validate


def convert(row):
    identity = (row["id"] + " " + row["family"]).casefold().replace("_", " ")
    if "xor" in identity or "binary search" in identity:
        raise ValueError("Acceptance families are excluded from training previews")
    b = row["reference_blueprint"]
    source = b["source"]
    parts = fragments(source)
    concepts, decisions, ids = [], [], {}
    issues = []
    for o in b["objectives"]:
        matches = [p for p in parts if p["kind"] in ("content", "code") and any(
            s["start"] <= p["start"] and p["end"] <= s["end"] for s in o["evidence"])]
        if len(matches) != 1 or matches[0]["index"] in concepts:
            issues.append(o["id"] + ": ambiguous or duplicate fragment mapping")
            continue
        index = matches[0]["index"]
        concepts.append(index)
        ids[o["id"]] = len(decisions)
        example = o.get("worked_example")
        examples = [p["index"] for p in parts if p["kind"] in ("content", "code")
                    and example and example in p["text"]]
        if example and len(examples) != 1:
            issues.append(o["id"] + ": example needs review")
        if any(p not in ids for p in o["prerequisites"]):
            issues.append(o["id"] + ": prerequisite order needs review")
        decisions.append({"concept":len(concepts)-1, "outcome":o["outcome"], "method":o["method"],
            "visual":o["visualization"], "prerequisites":[ids[p] for p in o["prerequisites"] if p in ids],
            "capabilities":o["required_capabilities"], "example":examples[0] if len(examples)==1 else None})
    if len(b["unresolved"]) > 8 or len(b["misconceptions"]) > 4:
        issues.append("Reference exceeds semantic target limits")
    category = {"sequence":"process", "comparison":"comparison", "formula":"formula",
                "worked_example":"example"}.get(decisions[0]["method"] if decisions else "", "definition")
    misconceptions = []
    for q in b["misconceptions"]:
        matches = [p["index"] for p in parts if p["kind"] in ("content", "code") and q in p["text"]]
        if len(matches) != 1:
            issues.append("Misconception reference needs review")
        else:
            misconceptions.append(matches[0])
    target = {"understanding":{"intent":b["intent"], "category":category, "concepts":concepts,
              "misconceptions":misconceptions, "unresolved":b["unresolved"]}, "pedagogy":decisions}
    result = validate(source, json.dumps(target), b.get("instructions", ""))
    if not result["valid"]:
        issues.append(result["error"])
    data = {"fragments":[{k:p[k] for k in ("index", "kind", "text")} for p in parts],
            "selectable_content_indices":[p["index"] for p in parts if p["kind"] in ("content", "code")],
            "instructions":b.get("instructions", "")}
    messages = [{"role":"system", "content":SYSTEM}, {"role":"user", "content":json.dumps(data, ensure_ascii=False)},
                {"role":"assistant", "content":json.dumps(target, ensure_ascii=False)}]
    return {"id":row["id"], "split":row["split"], "status":"review_required", "mapping_issues":issues,
            "messages":messages}


def write(output):
    rows, _ = forms()
    output.mkdir(parents=True, exist_ok=True)
    converted = [convert(r) for r in rows]
    with (output/"semantic_preview.jsonl").open("x") as f:
        for r in converted:
            f.write(json.dumps(r, ensure_ascii=False)+"\n")
    return {"rows":len(converted), "mapping_clean":sum(not r["mapping_issues"] for r in converted),
            "issues":dict(Counter(i for r in converted for i in r["mapping_issues"])),
            "approved_for_training":0}


if __name__ == "__main__":
    p=argparse.ArgumentParser(); p.add_argument("--output",type=Path,required=True)
    print(json.dumps(write(p.parse_args().output),indent=2))
