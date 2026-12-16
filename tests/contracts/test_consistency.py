from copy import deepcopy
import re
from pathlib import Path

import pytest

from backend.app.contracts.consistency import ContractBundle, validate_bundle
from backend.app.contracts.engines import BINDINGS


def codes(data):
    return {d.code for d in validate_bundle(ContractBundle.model_validate(data))}


def test_registry_bindings_cover_authoritative_ids():
    architecture = (Path(__file__).resolve().parents[2] / "docs" / "ARCHITECTURE.md").read_text()
    registry = set(re.findall(r"^\| (E\d{2}) \|", architecture, re.MULTILINE))
    assert registry == {binding[0] for binding in BINDINGS.values()}


@pytest.mark.parametrize(("mutation", "expected"), [
    ("duplicate", "duplicate_id"), ("missing", "missing_reference"), ("concept_cycle", "dependency_cycle"),
    ("scene_cycle", "dependency_cycle"), ("request_cycle", "dependency_cycle"),
    ("asset_cycle", "dependency_cycle"), ("wrong_job", "job_mismatch"),
    ("wrong_engine", "engine_mismatch"), ("wrong_asset", "producer_mismatch"),
    ("wrong_output", "output_mismatch"), ("wrong_synthetic", "synthetic_mismatch"),
    ("wrong_target", "validation_mismatch"), ("wrong_followup", "followup_required"),
    ("missing_issue", "missing_reference"), ("bad_history", "correction_history"),
    ("missing_timeline_asset", "missing_reference"), ("wrong_followup_target", "correction_target"),
    ("wrong_asset_category", "asset_category"),
])
def test_cross_contract_failures(example_data, mutation, expected):
    b = deepcopy(example_data)
    scene = b["scene_plan"]["scenes"][0]
    if mutation == "duplicate":
        b["concepts"].append(deepcopy(b["concepts"][0]))
    elif mutation == "missing":
        scene["concept_ids"] = ["con_missing"]
    elif mutation == "concept_cycle":
        b["concepts"][0]["dependencies"] = [b["concepts"][1]["concept_id"]]
    elif mutation == "scene_cycle":
        scene["dependency_ids"] = [scene["scene_id"]]
    elif mutation == "request_cycle":
        b["engine_requests"][0]["dependency_request_ids"] = [b["engine_requests"][1]["request_id"]]
        b["engine_requests"][1]["dependency_request_ids"] = [b["engine_requests"][0]["request_id"]]
    elif mutation == "asset_cycle":
        b["assets"][0]["dependency_asset_ids"] = [b["assets"][1]["asset_id"]]
        b["assets"][1]["dependency_asset_ids"] = [b["assets"][0]["asset_id"]]
    elif mutation == "wrong_job":
        b["assets"][0]["job_id"] = "550e8400-e29b-41d4-a716-446655440001"
    elif mutation == "wrong_engine":
        b["engine_responses"][0]["engine_id"] = "E10"
    elif mutation == "wrong_asset":
        b["assets"][0]["producing_request_id"] = b["engine_requests"][0]["request_id"]
    elif mutation == "wrong_output":
        b["engine_responses"][0].update(output={"kind": "report", "summary": "Not an asset"}, asset_ids=[])
    elif mutation == "wrong_synthetic":
        b["engine_responses"][0]["execution_metadata"]["synthetic"] = False
    elif mutation == "wrong_target":
        b["validation_results"][0]["target"] = {"kind": "concept", "id": b["concepts"][1]["concept_id"]}
    elif mutation == "wrong_followup":
        b["correction_results"][0]["followup_validation_id"] = b["validation_results"][0]["validation_id"]
    elif mutation == "missing_issue":
        b["corrections"][0]["issue_ids"] = ["issue_missing"]
    elif mutation == "bad_history":
        b["corrections"].append(b["corrections"][0] | {
            "correction_id": "corr_second", "attempt": 2, "previous_correction_id": "corr_missing"})
    elif mutation == "missing_timeline_asset":
        b["timelines"][0]["tracks"][0]["events"][0]["asset_id"] = "asset_missing"
    elif mutation == "wrong_followup_target":
        b["validation_requests"][1]["target"] = {"kind": "concept", "id": b["concepts"][0]["concept_id"]}
    elif mutation == "wrong_asset_category":
        b["assets"][0]["category"] = "video_segment"
    assert expected in codes(b)


def test_draft_declarations_never_bypass_resolved_validation(example_data):
    b = example_data
    b["concepts"][1]["related_concepts"] = ["con_future"]
    b["unresolved_references"] = [{"kind": "concept", "id": "con_future", "reason": "Awaiting source"}]
    assert "unresolved_bundle" in codes(b)
    b["lifecycle"] = "draft"
    assert codes(b) == set()
    b["scene_plan"]["lifecycle"] = "draft"
    b["scene_plan"]["scenes"][0]["concept_ids"].append("con_future")
    assert "missing_reference" in codes(b)  # resolved scene cannot use a draft reference
    b["scene_plan"]["scenes"][0]["lifecycle"] = "planned"
    assert codes(b) == set()
    b["unresolved_references"] = []
    assert "missing_reference" in codes(b)


def test_diagnostics_are_stable_and_do_not_mutate(example_data):
    example_data["scene_plan"]["scenes"][0]["dependency_ids"] = ["scene_missing"]
    bundle = ContractBundle.model_validate(example_data)
    before = bundle.model_dump_json()
    assert validate_bundle(bundle) == validate_bundle(bundle)
    assert bundle.model_dump_json() == before
