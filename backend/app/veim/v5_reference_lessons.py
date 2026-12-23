"""Render concise V4 reference plans separately from V5 model results."""
import argparse
import json
from pathlib import Path

from .baseline import ROOT
from .lesson_inputs import LESSONS
from .lesson_video import generate


def render(output):
    reference = json.loads((ROOT / "docs/veim/lesson_evidence_v4.json").read_text())
    output.mkdir(parents=True, exist_ok=False)
    result = {}
    for lesson in LESSONS[:4]:
        plan = reference[lesson["id"]].get("semantic_plan")
        if not plan:
            result[lesson["id"]] = {"unresolved": "No validated V4 reference plan"}
            continue
        try:
            result[lesson["id"]] = generate(lesson, {"id": lesson["id"], "valid": True, "plan": plan},
                                            output / (lesson["id"] + ".mp4"), concise=True)
        except ValueError as exc:
            result[lesson["id"]] = {"unresolved": str(exc)}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    render(parser.parse_args().output)
