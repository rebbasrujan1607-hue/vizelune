"""Build review forms without asserting external verification or reviewer approval."""
import argparse
from collections import Counter, defaultdict, deque
import hashlib
import json
from pathlib import Path
from .dataset_v3 import prepare
from .baseline import ROOT

RATIONALE = {
    "definition": "Introduce the meaning before asking learners to apply it.",
    "sequence": "Expose ordered transitions and check each state.",
    "comparison": "Contrast the properties on the same basis.",
    "worked_example": "Use the provided example to connect steps to the result.",
    "formula": "Connect symbols and relationships before calculation.",
    "code": "Inspect the source without executing untrusted code.",
    "diagram": "Use explicit relationships where the source supports them.",
    "graph": "Show axes and values only when data is available.",
}


def forms():
    candidates, excluded = prepare()
    groups = defaultdict(deque)
    for split, rows in candidates.items():
        for r in rows:
            b = r["blueprint"]
            source = b["source"]
            form = {"id": r["id"], "family": r["family"], "split": split, "original_input": source,
                "reference_blueprint": b, "claims_to_verify": [
                    {"claim": source[s["start"]:s["end"]], "source": "original_input",
                     "independent_evidence": [], "verification": "unverified"}
                    for s in b["spans"] if s["kind"] == "content"],
                "teaching_rationale": [{"objective": o["id"], "rationale": RATIONALE[o["method"]],
                                      "status": "mechanical_suggestion"} for o in b["objectives"]],
                "visualization_requirements": b["scene_requirements"],
                "capability_requirements": sorted({c for o in b["objectives"] for c in o["required_capabilities"]}),
                "annotation_status": r["review"], "mechanical_checks": "typed source links only",
                "author_review": "existing label; not independent", "ai_assisted_review": None,
                "independent_reviewer": None, "reviewer_decision": "pending", "corrections": [],
                "evidence_to_obtain": ["Check claims against an authoritative source and record a citation.",
                                      "Review objectives, prerequisites, examples and visual feasibility."]}
            groups[r["family"]].append(form)
    # Round-robin families; prefer items with multiple requirements within each family.
    for q in groups.values():
        ordered = sorted(q, key=lambda r: (-len(r["capability_requirements"]), -len(r["reference_blueprint"]["objectives"]), r["id"]))
        q.clear(); q.extend(ordered)
    result = []
    while any(groups.values()):
        for family in sorted(groups):
            if groups[family]:
                result.append(groups[family].popleft())
    return result, excluded


def write(directory):
    rows, excluded = forms()
    directory.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps({**r, "review_priority": i+1}, ensure_ascii=False)+"\n" for i,r in enumerate(rows))
    (directory/"review_queue.jsonl").write_text(data)
    manifest = {"status": "pending_independent_review", "count": len(rows), "excluded": excluded,
                "annotation_status": dict(Counter(r["annotation_status"] for r in rows)),
                "sha256": hashlib.sha256(data.encode()).hexdigest(),
                "priority": "Round robin by family, then capability and objective count; not a quality score."}
    (directory/"manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    write(p.parse_args().output)
