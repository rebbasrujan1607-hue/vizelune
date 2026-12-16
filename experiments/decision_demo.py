"""Write complete synthetic planning demonstrations, without running engines."""
import argparse
import json
from pathlib import Path

from backend.app.decision.planner import plan
from .decision_cases import cases, make_input

DEMONSTRATIONS = ("uploaded_code", "counter", "function_graph", "water_cycle", "image")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("storage/experiments/decision/demo"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    by_name = {c["name"]: c for c in cases()}
    for name in DEMONSTRATIONS:
        data = make_input(by_name[name])
        result = plan(data)
        document = {"fixture": name, "synthetic": True, "input": data.model_dump(mode="json"),
                    "decision": result.model_dump(mode="json")}
        (args.output / (name + ".json")).write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")
        print(name, result.feasibility, [d.selected for d in result.decisions],
              "scenes:", len(result.bundle.scene_plan.scenes) if result.bundle else 0)


if __name__ == "__main__":
    main()
