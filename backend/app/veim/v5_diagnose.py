"""Summarize frozen inference failures without exposing generated text."""
import argparse
from collections import Counter
import json
from pathlib import Path

from pydantic import ValidationError

from .v5_data import Target


def summarize(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    failures, fields = Counter(), Counter()
    for row in rows:
        try:
            Target.model_validate_json(row["output"])
        except ValidationError as exc:
            errors = exc.errors(include_input=False, include_url=False)
            failures["invalid_json" if any(e["type"] == "json_invalid" for e in errors)
                     else "schema_mismatch"] += 1
            fields.update(f"{'.'.join(map(str, e['loc'])) or 'root'}:{e['type']}" for e in errors)
        else:
            failures["valid" if row["target"] else "source_or_lifecycle_mismatch"] += 1
    return {"rows": len(rows), "results": dict(failures), "field_errors": dict(fields.most_common())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x") as out:
        json.dump(summarize(args.input), out, indent=2)
        out.write("\n")
