import json

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from backend.app.contracts.engines import EngineRequest
from backend.app.contracts.export_schemas import DEFAULT_OUTPUT, SCHEMAS, export, schema_text


def test_exported_schemas_are_valid_and_match_models():
    assert export(DEFAULT_OUTPUT, check=True) == []
    for name, model in SCHEMAS.items():
        content = (DEFAULT_OUTPUT / f"{name}.schema.json").read_text(encoding="utf-8")
        assert content == schema_text(name, model)
        Draft202012Validator.check_schema(json.loads(content))


def test_export_is_deterministic_and_check_does_not_write(tmp_path):
    export(tmp_path)
    first = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    export(tmp_path)
    assert first == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    damaged = tmp_path / "scene.schema.json"
    damaged.write_text("{}", encoding="utf-8")
    assert export(tmp_path, check=True) == ["scene.schema.json"]
    assert damaged.read_text() == "{}"


def test_structural_schema_and_python_relationship_checks_are_distinct(example_data):
    request = example_data["engine_requests"][0]
    schema = json.loads((DEFAULT_OUTPUT / "engine-request.schema.json").read_text())
    Draft202012Validator(schema).validate(request)
    request["engine_id"] = "E14"  # structurally valid, incompatible with this capability
    Draft202012Validator(schema).validate(request)
    with pytest.raises(ValidationError):
        EngineRequest.model_validate(request)
    request["contract_version"] = "2.0.0"
    assert not Draft202012Validator(schema).is_valid(request)
