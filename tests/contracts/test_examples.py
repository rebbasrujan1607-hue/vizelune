import json

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from backend.app.contracts.consistency import ContractBundle, validate_bundle
from backend.app.contracts.export_schemas import DEFAULT_OUTPUT
from .conftest import EXAMPLES


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_synthetic_examples_round_trip_and_validate(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    schema = json.loads((DEFAULT_OUTPUT / "bundle.schema.json").read_text())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(raw)
    bundle = ContractBundle.model_validate(raw)
    assert validate_bundle(bundle) == []
    assert ContractBundle.model_validate_json(bundle.model_dump_json()) == bundle
    assert bundle.extensions["vizelune.fixture"].values["synthetic"] is True
    assert all(r.execution_metadata.synthetic for r in bundle.engine_responses)
    assert len(bundle.scene_plan.scenes[0].contributions) >= 2
