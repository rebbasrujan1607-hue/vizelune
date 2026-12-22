"""Score explicit prerequisite links and quoted misconceptions on synthetic probes."""
import argparse
import json
from pathlib import Path

from .pretrained import supplement_rows, REVISION, TEMPLATE_VERSION
from .benchmark_report import failure_stage


def evaluate(path):
    rows = supplement_rows()
    records = [json.loads(s) for s in Path(path).read_text().splitlines()]
    if [r["id"] for r in records] != [r["id"] for r in rows]:
        raise ValueError("Incomplete supplement")
    cases = []
    for row, record in zip(rows, records):
        if record["revision"] != REVISION or record["template"] != TEMPLATE_VERSION:
            raise ValueError("Revision mismatch")
        draft = record.get("draft", {})
        objectives = draft.get("objectives", [])
        links = []
        for first, second in row["dependencies"]:
            found = any(second.casefold() in o["quote"].casefold() and any(
                first.casefold() in objectives[i]["quote"].casefold() for i in o["depends_on"])
                for o in objectives)
            links.append(found)
        predicted = {s.casefold() for s in draft.get("misconceptions", [])}
        expected = {s.casefold() for s in row["misconceptions"]}
        cases.append({"id": row["id"], "valid": record["valid"], "validation_failure": failure_stage(row["source"], record),
            "dependencies_correct": sum(links),
            "dependencies_total": len(links), "misconceptions_correct": len(predicted & expected),
            "misconceptions_expected": len(expected), "misconceptions_extra": len(predicted - expected)})
    return {"scope": "explicit source-linked synthetic labels only", "cases": cases,
            "totals": {k: sum(c[k] for c in cases) for k in ("dependencies_correct", "dependencies_total",
                "misconceptions_correct", "misconceptions_expected", "misconceptions_extra")}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--report", required=True)
    args = p.parse_args()
    Path(args.report).write_text(json.dumps(evaluate(args.run), indent=2) + "\n")


if __name__ == "__main__":
    main()
