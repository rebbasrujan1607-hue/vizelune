"""Local-only normal-job evaluation. Inputs are ordinary UTF-8 explanation files.

Run with .venv312/bin/python -m experiments.universal_visual_evaluation INPUT_DIR --frames.
All artifacts stay in ignored storage; this never enables live AI.
"""
import argparse
import json
import os
import re
import resource
import sys
from pathlib import Path
from uuid import uuid4


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--frames", action="store_true")
    args = parser.parse_args()
    os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
    os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
    from fastapi.testclient import TestClient
    from backend.app.core.config import Settings
    from backend.app.generation.pipeline import build
    from backend.app.intelligence.cinematic import Storyboard
    from backend.app.intelligence.universal_planner import universal_board, visual_positions
    from backend.app.main import create_app
    from backend.app.orchestration.registry import registry
    from experiments.product_first_benchmarks import submit
    from experiments.creative_closure_review import review

    inputs = sorted(args.inputs.glob("*.txt"))
    if not inputs or any(not re.fullmatch(r"[a-z0-9-]+", p.stem) for p in inputs):
        raise SystemExit("Provide lowercase, hyphenated .txt files")
    root = Path("storage/universal_visual") / str(uuid4())
    root.mkdir(parents=True, mode=0o700)
    settings = Settings(storage_dir=root, database_url=f"sqlite:///{root.resolve() / 'jobs.sqlite3'}",
                        generation_enabled=True)
    results = {}
    with TestClient(create_app(settings)) as client:
        for path in inputs:
            source = path.read_text(encoding="utf-8")
            name = path.stem
            result = submit(client, root, name, source)
            if result["status"] == "completed":
                # Compile independently with the same deterministic normal planner.
                # Compare actual compiled tracks before attributing the spec to the job.
                _, execution, _, _ = build(uuid4(), source, "", [], registry())
                scenes, previous = [], {}
                for task in execution.tasks:
                    if task.request.capability != "render_manifest" or not task.arguments.get("storyboard"):
                        continue
                    board = Storyboard.model_validate(task.arguments["storyboard"])
                    record = {"storyboard": board.model_dump(mode="json")}
                    if board.universal_evidence:
                        evidence = board.universal_evidence
                        rebuilt, world, spec = universal_board(evidence.source_text, board.narration,
                            board.concept_ids, board.objective_ids, previous=previous)
                        if rebuilt.objects != board.objects:
                            raise ValueError("Reconstructed visual tracks differ from normal compilation")
                        previous = visual_positions(spec)
                        record.update(world=world.model_dump(mode="json"), spec=spec.model_dump(mode="json"))
                    else:
                        previous = {}
                    scenes.append(record)
                dump(root / f"{name}-scenes.json", scenes)
                result["universal_scenes"] = sum("spec" in scene for scene in scenes)
                if args.frames:
                    result["media_review"] = review(root / f"{name}.mp4", root / f"{name}-report.json")
            results[name] = result
            print(name, result["status"], flush=True)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    dump(root / "summary.json", {"cases": results, "live_ai": False,
        "child_cpu_seconds": round(usage.ru_utime+usage.ru_stime, 3),
        "child_peak_rss_bytes": usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)})
    print(root.resolve())


if __name__ == "__main__":
    main()
