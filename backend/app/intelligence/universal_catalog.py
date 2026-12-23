"""Export or check the deterministic visual language schema and capability catalog."""
import argparse
import json
from pathlib import Path
from typing import get_args

from .semantic_world import RelationKind, SemanticWorld
from .universal_planner import Layout, UniversalDirectorBrief
from .universal_visual import ActionKind, Shape, UniversalScene

ROOT = Path(__file__).resolve().parents[3] / "docs" / "contracts"


def catalog():
    return {
        "version": "1.0.0",
        "scope": "declarative conceptual visualization; not independent factual verification",
        "canvas": [960, 540],
        "shapes": list(get_args(Shape)),
        "actions": list(get_args(ActionKind)),
        "source_relationships": list(get_args(RelationKind)),
        "layouts": list(get_args(Layout)),
        "limits": {"objects": 60, "actions": 80, "path_vertices": 80, "group_depth": 4,
                   "compiled_keyframes_per_object": 16},
        "constructors": {
            "table": "bounded 5x5 text cells",
            "collection": "bounded ordered text cells",
            "graph": "axes and supplied finite numeric samples; no formula execution",
            "code_display": "inert source text, at most six lines",
        },
        "automatic_planning": {
            "source": "explicit affirmative prose relationships only",
            "specialized_adapters": "existing checked adapters retain priority",
            "image": "existing approved asset pipeline only; no arbitrary paths in this language",
            "verification": "source-linked and geometric; source claims are not independently verified",
        },
    }


def exports():
    return {"universal-visual.schema.json": UniversalScene.model_json_schema(),
            "semantic-world.schema.json": SemanticWorld.model_json_schema(),
            "universal-director.schema.json": UniversalDirectorBrief.model_json_schema(),
            "universal-visual-capabilities.json": catalog()}


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    bad = []
    for name, value in exports().items():
        data = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        path = ROOT / name
        if args.write:
            path.write_text(data, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != data:
            bad.append(name)
    if bad:
        raise SystemExit("Visual contract drift: " + ", ".join(bad))
    print("Visual contracts " + ("written" if args.write else "match"))


if __name__ == "__main__":
    main()
