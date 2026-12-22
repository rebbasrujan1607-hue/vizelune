import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.veim.contracts import Blueprint, Objective, Span
from backend.app.veim.dimensions import DimensionAnnotation, dimensions
from backend.app.veim.evaluate import load_examples, primary_method
from backend.app.veim.propose import propose, source_spans
from backend.app.veim.quality import assess, missing_example, opposing_claims, reference_coverage
from backend.app.veim.train import train
from backend.app.veim.retrieval import retrieve
from backend.app.veim.capabilities import assess_capabilities
from backend.app.veim.verification import verify_gate, verify_math, verify_stack


def test_dimension_catalog_and_evidence_values():
    dims = dimensions()
    assert len(dims) == len({d.id for d in dims}) == 60
    assert all(d.evidence and d.annotation and d.subjects for d in dims)
    assert all(set(d.dependencies) <= {x.id for x in dims} for d in dims)
    DimensionAnnotation(dimension_id="education_level", state="known", value="secondary",
                        evidence=["Explicit learner statement"])
    with pytest.raises(ValidationError):
        DimensionAnnotation(dimension_id="education_level", state="known", value="invented")
    with pytest.raises(ValidationError):
        DimensionAnnotation(dimension_id="education_level", state="unknown", value="secondary")


def test_instruction_only_does_not_become_teaching_content():
    b = propose("Explain the algorithm with a worked example.")
    assert b.intent == "instruction_only" and b.status == "needs_content" and not b.objectives
    assert missing_example(b.source, b.spans)
    assert next(c for c in assess(b) if c.criterion == "worked_example").state == "failed"


def test_mixed_source_and_separate_instructions_remain_distinct():
    b = propose("Explain the process. Water moves through the pipe.", instructions="Animate the process.")
    assert b.intent == "mixed" and b.status == "needs_capability"
    assert len(b.objectives) == 1
    assert all(s.kind == "content" for o in b.objectives for s in o.evidence)
    assert "animation_specification" in " ".join(b.unresolved)
    assert b.instructions == "Animate the process."


def test_long_fenced_code_preserved_without_execution(tmp_path):
    marker = tmp_path / "must_not_exist"
    code = "x = 1\n" * 100 + f"open({str(marker)!r}, 'w').write('unsafe')\n"
    source = "```python\n" + code + "```\n"
    spans = source_spans(source)
    assert len(spans) == 1 and spans[0].kind == "code"
    b = propose(source)
    assert primary_method(b) == "code" and not marker.exists()
    assert b.source[spans[0].start:spans[0].end] == source
    incomplete = propose("```python\nx = 1\n")
    assert incomplete.status == "needs_content" and any("Unclosed" in r for r in incomplete.unresolved)


def test_blueprint_rejects_gaps_instruction_evidence_and_cycles():
    b = propose("A value is positive.\nExplain the value.")
    data = b.model_dump()
    data["spans"][0]["start"] = 1
    with pytest.raises(ValidationError):
        Blueprint.model_validate(data)
    data = b.model_dump()
    data["objectives"][0]["evidence"] = [b.spans[-1].model_dump()]
    with pytest.raises(ValidationError):
        Blueprint.model_validate(data)
    data = b.model_dump()
    data["objectives"][0]["prerequisites"] = [data["objectives"][0]["id"]]
    with pytest.raises(ValidationError):
        Blueprint.model_validate(data)


def test_contradiction_and_missing_example_require_review():
    b = propose("The switch is open.\nThe switch is not open.", instructions="Give a worked example.")
    assert opposing_claims(b.source, b.spans)
    assert b.status == "needs_review"
    assert any("opposing" in r for r in b.unresolved)
    assert any("worked example" in r for r in b.unresolved)


def test_seed_splits_and_offline_training_guard(tmp_path):
    examples = load_examples()
    assert len(examples) == 49
    assert {e.review for e in examples} == {"author_checked"}
    assert {e.family for e in examples if e.split == "acceptance"} == {"xor_reserved", "binary_search_reserved"}
    with pytest.raises(ValueError, match="expert-reviewed"):
        train(Path(__file__).resolve().parents[2] / "data/veim/seed_v1.jsonl", tmp_path / "model")
    assert not (tmp_path / "model").exists()


def test_seed_family_and_duplicate_leakage(tmp_path):
    row = load_examples()[0].model_dump()
    other = {**row, "id": "different_id", "split": "test"}
    path = tmp_path / "seed.jsonl"
    path.write_text(json.dumps(row) + "\n" + json.dumps(other) + "\n")
    with pytest.raises(ValueError, match="family"):
        load_examples(path)


def test_unknown_source_and_unsupported_execution():
    assert propose("# Heading\n").status == "needs_content"
    b = propose("A function returns a value.", instructions="Execute the code.")
    assert b.status == "needs_capability"
    assert b.factual_correctness == "unverified"
    assert all(c.state != "passed" for c in assess(b) if c.criterion == "pedagogical_effectiveness")


def test_reference_coverage_detects_omitted_objective():
    b = propose("Water flows downhill. Ice floats on water.")
    assert reference_coverage(b, ["Water flows downhill.", "Ice floats on water."]) == [True, True]
    omitted = b.model_copy(update={"objectives": []})
    assert reference_coverage(omitted, ["Water flows downhill.", "Ice floats on water."]) == [False, False]


def test_retrieval_excludes_instructions_and_capabilities_need_evidence():
    from backend.app.orchestration.registry import registry
    b = propose("Explain the membrane. A membrane controls passage.")
    matches = retrieve(b, "membrane")
    assert len(matches) == 1 and matches[0].kind == "content"
    checks = assess_capabilities(["code_trace", "screen_content"], registry(), prepared=["screen_content"])
    assert {c.capability: c.state for c in checks} == {"code_trace": "needs_input", "screen_content": "prepared"}


def test_bounded_checks_do_not_execute_or_certify_unknown_code():
    assert verify_gate("xor", [[0, 0, 0], [0, 1, 1], [1, 0, 1], [1, 1, 0]]).state == "passed"
    assert verify_gate("xor", [[0, 0, 1]]).state == "failed"
    assert verify_stack("items = []\nitems.append(2)\nitems.pop()", [[2], []]).state == "passed"
    assert verify_stack("import os\nos.system('anything')", []).state == "unverified"
    tree = ["add", ["symbol", "x"], ["symbol", "x"]]
    assert verify_math("x+x", tree, "simplify", "2*x").state == "passed"
    assert verify_math("x+x", tree, "simplify", "3*x").state == "failed"
    assert verify_math("__import__('os')", tree, "simplify", "2*x").state == "unverified"


def test_generated_contract_schemas_validate_seed_and_proposals():
    from jsonschema import Draft202012Validator
    from backend.app.veim.evaluate import schema_document
    schemas = schema_document()
    example_validator = Draft202012Validator(schemas["example"])
    blueprint_validator = Draft202012Validator(schemas["blueprint"])
    for row in load_examples():
        example_validator.validate(row.model_dump())
        blueprint_validator.validate(propose(row.source).model_dump())
