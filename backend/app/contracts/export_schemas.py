"""Export deterministic Draft 2020-12 schemas, or check without writing."""
import argparse
import json
from pathlib import Path

from .assets import AssetSpec
from .concepts import ConceptSpec
from .consistency import ContractBundle
from .engines import EngineCapability, EngineRequest, EngineResponse
from .scenes import ScenePlan, SceneSpec
from .strategies import ExplanationStrategy
from .timelines import TimelineSpec
from .validation import CorrectionRequest, CorrectionResult, ValidationRequest, ValidationResult

SCHEMAS = {
    "concept": ConceptSpec, "strategy": ExplanationStrategy, "scene": SceneSpec,
    "scene-plan": ScenePlan, "engine-request": EngineRequest, "engine-response": EngineResponse,
    "engine-capability": EngineCapability, "asset": AssetSpec, "timeline": TimelineSpec,
    "validation-request": ValidationRequest, "validation-result": ValidationResult,
    "correction-request": CorrectionRequest, "correction-result": CorrectionResult, "bundle": ContractBundle,
}
DEFAULT_OUTPUT = Path(__file__).resolve().parents[3] / "shared" / "schemas" / "v1"


def schema_text(name, model):
    schema = model.model_json_schema(mode="validation")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = f"urn:vizelune:contracts:1.0.0:{name}"
    return json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def export(output: Path, check: bool = False) -> list[str]:
    expected = {f"{name}.schema.json": schema_text(name, model) for name, model in SCHEMAS.items()}
    if check:
        problems = []
        for name, content in expected.items():
            path = output / name
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                problems.append(name)
        problems.extend(sorted(p.name for p in output.glob("*.schema.json") if p.name not in expected))
        return problems
    output.mkdir(parents=True, exist_ok=True)
    for name, content in expected.items():
        (output / name).write_text(content, encoding="utf-8")
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    problems = export(args.output, args.check)
    if problems:
        parser.exit(1, "Schema drift: " + ", ".join(problems) + "\n")
    print("Schemas match." if args.check else f"Exported {len(SCHEMAS)} schemas to {args.output}")


if __name__ == "__main__":
    main()
