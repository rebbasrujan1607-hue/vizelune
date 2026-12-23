"""Offline audit of saved synthetic generations; never loads models or the ledger."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from .pretrained import Draft, benchmark_rows, supplement_rows, compile_draft, MAX_TOKENS
from .propose import source_spans


def diagnose(source, record):
    text = record["output"].strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"stage": "json", "reason": "possible_truncation" if
                record.get("generation_tokens", 0) >= MAX_TOKENS else "invalid_json",
                "offset": exc.pos, "message": exc.msg}
    try:
        draft = Draft.model_validate(parsed)
    except ValueError as exc:
        return {"stage": "draft_schema", "errors": [
            {"path": ".".join(map(str, e["loc"])), "type": e["type"]}
            for e in exc.errors(include_input=False)]}
    spans = source_spans(source)
    details = []
    for i, obj in enumerate(draft.objectives):
        start = source.find(obj.quote)
        if start < 0:
            details.append({"path": f"objectives.{i}.quote", "reason": "not_exact_source"})
        elif not any(s.kind in ("content", "code") and s.start <= start and start+len(obj.quote) <= s.end for s in spans):
            details.append({"path": f"objectives.{i}.quote", "reason": "not_within_one_content_span"})
        if any(type(n) is not int or not 0 <= n < i for n in obj.depends_on):
            details.append({"path": f"objectives.{i}.depends_on", "reason": "invalid_prior_index"})
        if obj.worked_example and obj.worked_example not in source:
            details.append({"path": f"objectives.{i}.worked_example", "reason": "not_exact_source"})
    try:
        compile_draft(source, draft)
    except ValueError as exc:
        return {"stage": "source_relationship", "reason": str(exc), "details": details}
    return {"stage": "valid"}


def audit(main, supplement):
    result = {}
    for label, path, rows in (("benchmark", main, benchmark_rows()),
                              ("semantic", supplement, supplement_rows())):
        records = [json.loads(line) for line in Path(path).read_text().splitlines()]
        if [r["id"] for r in records] != [r["id"] for r in rows]:
            raise ValueError("Saved records do not match benchmark order")
        cases = {row["id"]: diagnose(row["source"], rec) for row, rec in zip(rows, records)}
        cohorts = {}
        for row in rows:
            cohort = row.get("cohort", "semantic")
            cohorts.setdefault(cohort, Counter())[cases[row["id"]]["stage"]] += 1
        result[label] = {"sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                         "counts": dict(Counter(c["stage"] for c in cases.values())),
                         "cohorts": {k: dict(v) for k,v in cohorts.items()}, "cases": cases}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--main", required=True)
    p.add_argument("--supplement", required=True)
    p.add_argument("--report", required=True)
    a = p.parse_args()
    Path(a.report).write_text(json.dumps(audit(a.main, a.supplement), indent=2, sort_keys=True) + "\n")
