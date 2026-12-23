"""Reconstruct the deterministic boundary for the eight release scenes."""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

from backend.app.generation.pipeline import build
from backend.app.intelligence.knowledge import key
from backend.app.intelligence.semantic_world import extract_world
from backend.app.intelligence.universal_planner import default_choice, layouts, universal_board
from backend.app.intelligence.universal_catalog import catalog
from backend.app.orchestration.registry import registry

# Manual review of the eight historical release scenes; never used for routing.
REVIEWED_VISUALS = {
    "astronomy": ["Sun, Earth and Moon alignment and shadow", "Shadow regions and partial passage"],
    "computing": ["Reuse of recently accessed data", "Nearby versus scattered accesses"],
    "language": ["Word and meaningful parts", "Segmentation of the example word"],
    "mathematics": ["Parallel bases and perpendicular height", "Matching shapes and area calculation"],
}


def audit(directory):
    os.environ["VIZELUNE_LOCAL_VISUAL"] = "0"
    os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
    result = []
    for path in sorted(directory.glob("*.txt")):
        plan, execution, _, _ = build(uuid4(), path.read_text(), "", [], registry())
        blocks = {key("con", b): b.text for b in plan.blocks if b.source_id == "src_primary"}
        boards = {t.scene_id: t.arguments.get("storyboard") for t in execution.tasks
                  if t.request.capability == "render_manifest"}
        for index, scene in enumerate(plan.decision.bundle.scene_plan.scenes):
            source = " ".join(blocks[c] for c in scene.concept_ids)
            world = extract_world(source)
            options = layouts(world)
            board = boards.get(scene.scene_id)
            adopted = bool(board and board.get("universal_evidence"))
            reason = ("accepted" if adopted else "no_explicit_relationship" if not world.relations else
                      "entity_or_relation_limit" if len(world.entities) > 4 or len(world.relations) > 3 else
                      "unsupported_relationship_combination" if not options else "pipeline_bypassed")
            attempt = "not_attempted"
            if options:
                try:
                    universal_board(source, source, scene.concept_ids, scene.objective_ids, default_choice(world))
                    attempt = "accepted_by_compiler"
                except ValueError:
                    attempt = "compiler_rejected"
            result.append({"case": path.stem, "scene_id": scene.scene_id, "source": source,
                "required_visual_review": REVIEWED_VISUALS.get(path.stem, [])[index]
                    if path.stem in REVIEWED_VISUALS and index < len(REVIEWED_VISUALS[path.stem]) else None,
                "available_capabilities": {k: catalog()[k] for k in ("shapes", "actions")},
                "objectives": scene.objective_ids, "entities": [e.label for e in world.entities],
                "relations": [r.kind for r in world.relations], "unrepresented": world.unrepresented_count,
                "available_layouts": options, "director": "deterministic", "plan_attempt": attempt,
                "director_decision": "universal" if adopted else "legacy_text",
                "compiler_result": attempt, "adopted": adopted, "fallback_reason": reason})
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(audit(a.directory), indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
