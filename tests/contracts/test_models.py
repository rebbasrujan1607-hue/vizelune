import pytest
from pydantic import ValidationError

from backend.app.contracts.assets import AssetSpec, Dimensions
from backend.app.contracts.common import Provenance, TargetRef
from backend.app.contracts.concepts import ConceptSpec, DataTable
from backend.app.contracts.engines import BINDINGS, EngineCapability, EngineRequest, EngineResponse, SimulationPayload
from backend.app.contracts.scenes import SceneTiming
from backend.app.contracts.validation import CorrectionRequest, CorrectionResult, ValidationResult


@pytest.mark.parametrize("change", [
    {"contract_version": "2.0.0"}, {"concept_id": "../escape"}, {"unexpected": True},
    {"title": ""},
    {"extensions": {"bad": {"schema_version": "1.0.0", "values": {}}}},
    {"extensions": {"vizelune.test": {"schema_version": "1.0.0", "values": {"nested": {"x": 1}}}}},
    {"extensions": {"vizelune.test": {"schema_version": "1.0.0", "values": {"many": list(range(33))}}}},
])
def test_concept_rejects_invalid_fields(example_data, change):
    data = example_data["concepts"][1] | change
    with pytest.raises(ValidationError):
        ConceptSpec.model_validate(data)


def test_missing_required_and_extension_round_trip(example_data):
    data = example_data["concepts"][1].copy()
    del data["description"]
    with pytest.raises(ValidationError):
        ConceptSpec.model_validate(data)
    data = example_data["concepts"][1] | {"extensions": {
        "vizelune.test": {"schema_version": "1.0.0", "values": {"labels": ["one", "two"], "weight": 0.5}}}}
    model = ConceptSpec.model_validate(data)
    assert ConceptSpec.model_validate_json(model.model_dump_json()) == model


def test_concept_cannot_depend_on_itself(example_data):
    data = example_data["concepts"][1].copy()
    data["prerequisites"] = [data["concept_id"]]
    with pytest.raises(ValidationError):
        ConceptSpec.model_validate(data)


def test_typed_data_and_source_content():
    data = {"dataset_id": "sample", "columns": [{"name": "count", "type": "integer"}], "rows": [[1], [2]]}
    assert DataTable.model_validate(data).rows == [[1], [2]]
    for rows in ([[True]], [["1"]], [[1, 2]]):
        with pytest.raises(ValidationError):
            DataTable.model_validate(data | {"rows": rows})
    with pytest.raises(ValidationError):
        Provenance(origin="user_provided")
    with pytest.raises(ValidationError):
        Provenance(origin="derived")
    with pytest.raises(ValidationError):
        Provenance(origin="external", verification="verified")
    with pytest.raises(ValidationError):
        TargetRef(kind="scene", id="asset_wrong")


@pytest.mark.parametrize("change", [
    {"engine_id": "E99"}, {"engine_id": "E14"}, {"output_kind": "report"},
    {"payload": {"kind": "references"}}, {"constraints": {"max_attempts": 0}},
    {"request_id": "req_../x"},
])
def test_engine_request_binding_and_types(example_data, change):
    with pytest.raises(ValidationError):
        EngineRequest.model_validate(example_data["engine_requests"][0] | change)


def test_simulation_states_are_referenced():
    with pytest.raises(ValidationError):
        SimulationPayload(kind="simulation", states=["zero"],
                          transitions=[{"from_state": "zero", "to_state": "one", "condition": "edge"}])


def test_capability_descriptions_match_typed_bindings():
    for capability, (engine, payload, output) in BINDINGS.items():
        data = {"contract_version": "1.0.0", "engine_id": engine, "capability": capability,
                "description": "Contract description", "accepted_input_types": [payload],
                "produced_output_types": [output], "supported_versions": ["1.0.0"]}
        assert EngineCapability.model_validate(data).engine_id == engine
        with pytest.raises(ValidationError):
            EngineCapability.model_validate(data | {"engine_id": "E24" if engine != "E24" else "E01"})


@pytest.mark.parametrize("change", [
    {"status": "pending"}, {"status": "execution_failed"},
    {"status": "succeeded", "output": None},
    {"asset_ids": ["asset_other"]},
    {"error": {"category": "execution_failed", "code": "failed", "message": "failure", "retryable": False}},
])
def test_response_cannot_masquerade_as_success(example_data, change):
    with pytest.raises(ValidationError):
        EngineResponse.model_validate(example_data["engine_responses"][0] | change)


def test_failure_and_pending_are_distinct(example_data):
    base = {k: example_data["engine_responses"][0][k] for k in ("contract_version", "request_id", "engine_id")}
    assert EngineResponse.model_validate(base | {"status": "pending"}).output is None
    failed = EngineResponse.model_validate(base | {"status": "missing_dependency", "error": {
        "category": "missing_dependency", "code": "missing_input", "message": "Input unavailable", "retryable": True}})
    assert failed.error.retryable
    with pytest.raises(ValidationError):
        EngineResponse.model_validate(base | {"status": "invalid_request", "error": {
            "category": "invalid_request", "code": "invalid", "message": "Invalid input", "retryable": True}})


def test_asset_and_timing_constraints(example_data):
    data = example_data["assets"][0]
    for change in ({"storage_reference": {"key": "../file"}}, {"size_bytes": -1},
                   {"provenance": {"origin": "generated"}, "producing_request_id": None}):
        with pytest.raises(ValidationError):
            AssetSpec.model_validate(data | change)
    with pytest.raises(ValidationError):
        Dimensions(width=0, height=10)
    with pytest.raises(ValidationError):
        SceneTiming(minimum_us=20, maximum_us=10)
    with pytest.raises(ValidationError):
        SceneTiming(measured_duration_us=100)


def test_validation_and_correction_lifecycle(example_data):
    result = example_data["validation_results"][1]
    for change in ({"evidence": []}, {"state": "not_evaluated", "reason": None},
                   {"state": "not_applicable", "reason": None}):
        with pytest.raises(ValidationError):
            ValidationResult.model_validate(result | change)
    with pytest.raises(ValidationError):
        CorrectionRequest.model_validate(example_data["corrections"][0] | {"attempt": 3})
    with pytest.raises(ValidationError):
        CorrectionResult.model_validate(example_data["correction_results"][0] | {"followup_validation_id": None})
