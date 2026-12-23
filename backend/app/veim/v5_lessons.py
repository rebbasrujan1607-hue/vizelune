"""Render only supported V5 plans using separately prepared trusted operations."""
import argparse
import json
from pathlib import Path

from .lesson_inputs import LESSONS
from .lesson_video import generate
from .semantic import SemanticPlan
from .v5_data import Target


def bridge(source, target):
    t = Target.model_validate(target)
    if (t.intent not in ("source_content", "mixed") or not t.source_context or t.source_context not in source
        or t.method != "sequence" or t.visual != "sequence" or t.unresolved
        or "animation_specification" not in t.capabilities):
        raise ValueError("V5 did not provide a resolved, source-linked sequence plan")
    # A trusted operation supplies all values and state transitions separately.
    return SemanticPlan.model_validate({"understanding": {"intent": "content", "category": "process",
        "concepts": [t.source_context], "misconceptions": [], "unresolved": []},
        "pedagogy": [{"concept": 0, "outcome": t.outcome, "method": "sequence", "visual": "sequence",
                      "prerequisites": [], "capabilities": t.capabilities, "example": None}]})


def render(run, output):
    records = [json.loads(s) for s in run.read_text().splitlines()]
    lessons = LESSONS[:4]
    if [r["id"] for r in records] != [r["id"] for r in lessons]:
        raise ValueError("Lesson inputs do not match")
    output.mkdir(parents=True, exist_ok=False)
    result = {}
    for lesson, record in zip(lessons, records):
        try:
            if not record["target"]:
                raise ValueError("Invalid V5 output")
            plan = bridge(lesson["source"], record["target"])
            result[lesson["id"]] = generate(lesson, {"id": lesson["id"], "valid": True, "plan": plan.model_dump()},
                                           output / (lesson["id"] + ".mp4"), concise=True)
        except ValueError as exc:
            result[lesson["id"]] = {"unresolved": str(exc)}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps({k: "rendered" if "sha256" in v else v["unresolved"]
                      for k, v in render(a.run, a.output).items()}, indent=2))
