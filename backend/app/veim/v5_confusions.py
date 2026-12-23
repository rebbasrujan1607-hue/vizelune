"""Confusion matrices from frozen comparison reports; rows are gold labels."""
import argparse
import json
from pathlib import Path

from .v5_data import OUT
from .v5_report import coarse, read


def matrix(gold, predictions):
    labels = sorted(set(gold) | set(predictions))
    counts = {label: {other: 0 for other in labels} for label in labels}
    for expected, actual in zip(gold, predictions):
        counts[expected][actual] += 1
    return {"labels": labels, "gold_to_prediction": counts}


def summarize(report):
    cases = report["cases"]
    result = {system: matrix([c["gold_intent"] for c in cases],
                             [c["predictions"][system]["intent"] for c in cases])
              for system in ("rules", "hybrid_v4", "base", "tuned")}
    if report["cohort"] == "validation":
        labels = {r["id"]: r["target"]["intent"] for r in read(OUT / "annotations.jsonl")}
        for system in ("base", "tuned"):
            result[system + "_fine"] = matrix([labels[c["id"]] for c in cases],
                                              [c["predictions"][system]["fine_intent"] for c in cases])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x") as out:
        json.dump(summarize(json.loads(args.report.read_text())), out, indent=2)
        out.write("\n")
