import hashlib
import json
from pathlib import Path

import pytest
from backend.app.veim.semantic_indexed import IndexedPlan, fragments, materialize, validate
from backend.app.veim.semantic import compile_plan, checks, generic_outcome, SemanticPlan
from backend.app.veim.lesson_inputs import introduction
from backend.app.veim.training_preview import convert
from backend.app.veim.preflight import abstain_without_content
from backend.app.veim.operations import Operation, compile_operation
from backend.app.veim.trace import Trace, replay
from backend.app.veim.review_package import forms
from backend.app.veim.unseal import SEALED, unseal


def plan():
    return {"understanding":{"intent":"content","category":"process","concepts":[0],"misconceptions":[],"unresolved":[]},
            "pedagogy":[{"concept":0,"outcome":"Describe the change","method":"sequence","visual":"sequence",
                          "prerequisites":[],"capabilities":["screen_content"],"example":None}]}


def test_indexed_evidence_is_resolved_locally():
    source="The valve opens. Explain the change."
    assert [p["kind"] for p in fragments(source)] == ["content","instruction"]
    result=validate(source,json.dumps(plan()))
    assert result["valid"] and result["plan"]["understanding"]["concepts"] == ["The valve opens."]
    assert result["blueprint"]["objectives"][0]["id"] == "obj_0"
    assert any(c["state"] == "unverified" for c in result["checks"])


@pytest.mark.parametrize("index", [-1,1,100,True])
def test_bad_or_instruction_reference_rejected(index):
    p=plan(); p["understanding"]["concepts"]=[index]
    assert not validate("The valve opens. Explain the change.",json.dumps(p))["valid"]


def test_bad_transition_and_extra_fields_rejected():
    p=plan(); p["pedagogy"][0]["prerequisites"]=[0]
    assert not validate("The valve opens.",json.dumps(p))["valid"]
    p=plan(); p["pedagogy"][0]["execute"]="untrusted"
    assert not validate("The valve opens.",json.dumps(p))["valid"]


def test_multiple_distinct_decisions_can_reference_one_concept():
    p=plan(); p["pedagogy"].append({**p["pedagogy"][0], "outcome":"Identify the open state"})
    assert validate("The valve opens.",json.dumps(p))["valid"]
    p["pedagogy"][1]=p["pedagogy"][0].copy()
    assert not validate("The valve opens.",json.dumps(p))["valid"]


def test_missing_concept_and_requested_capability_are_not_silently_removed():
    p=plan()
    p["understanding"]["concepts"]=[0,1]
    resolved=materialize("The valve opens. The valve closes.",IndexedPlan.model_validate(p))
    b=compile_plan("The valve opens. The valve closes.",resolved,"Animate the changes.")
    assert any("no teaching decision" in s for s in b.unresolved)
    assert "animation_specification" in b.requested_capabilities
    assert any("capabilities" in s for s in b.unresolved)


def test_unlinked_source_is_explicitly_unresolved():
    source="The valve opens. The pump starts."
    result=validate(source,json.dumps(plan()))
    assert result["valid"]
    assert any("not linked" in s for s in result["blueprint"]["unresolved"])
    assert any(c["criterion"]=="objective_coverage" and c["state"]=="failed" for c in result["checks"])


@pytest.mark.parametrize("outcome", ["State the key relationship", "<source-specific observable learning outcome>"])
def test_placeholder_outcome_needs_review(outcome):
    p=plan(); p["pedagogy"][0]["outcome"]=outcome
    assert generic_outcome(outcome)
    result=validate("The valve opens.",json.dumps(p))
    assert any("generic learning outcome" in s for s in result["blueprint"]["unresolved"])


def test_pedagogical_decision_changes_narration():
    source="The valve opens."
    p=materialize(source,IndexedPlan.model_validate(plan()))
    changed=p.model_dump(); changed["pedagogy"][0]["method"]="comparison"
    assert introduction(p) != introduction(SemanticPlan.model_validate(changed))


def test_unverified_model_outcome_is_not_narrated():
    p=plan(); p["pedagogy"][0]["outcome"]="An unsupported claim about the valve"
    resolved=materialize("The valve opens.",IndexedPlan.model_validate(p))
    assert "unsupported claim" not in introduction(resolved)


def test_preflight_preserves_instruction_without_fabricating_content():
    result=abstain_without_content("Explain the process with a worked example.")
    assert result["blueprint"]["status"] == "needs_content"
    assert result["blueprint"]["unresolved"] and not result["blueprint"]["objectives"]
    assert abstain_without_content("The valve opens. Explain the change.") is None


def test_training_preview_is_never_approved():
    rows,_=forms()
    sample=convert(rows[0])
    assert sample["status"]=="review_required" and len(sample["messages"])==3


def test_trace_target_is_external_and_only_found_after_match():
    t=compile_operation(Operation(kind="linear_search",values=[9,1,4],target=4))
    states=replay(t)
    assert all(s["target"]==4 for s in states)
    assert all(s["found"] is None for s in states[:-1])
    assert states[-1]["found"]==2
    broken=t.model_dump(); broken["steps"][0]={"op":"found","line":0,"indices":[2]}
    with pytest.raises(ValueError,match="found position"):
        Trace.model_validate(broken)
    absent=replay(compile_operation(Operation(kind="linear_search",values=[1,2],target=8)))
    assert absent[-1]["found"] is None


def test_order_and_queue_states():
    ordered=replay(compile_operation(Operation(kind="selection_order",values=[6,2,7,3])))
    assert ordered[-1]["values"]==[2,3,6,7] and ordered[-1]["active"]==[4,4]
    assert ordered[-1]["inactive_state"]=="sorted"
    queue=replay(compile_operation(Operation(kind="consume_queue",values=[8,4])))
    assert queue[-1]["active"]==[2,2] and queue[-1]["inactive_state"]=="consumed"


@pytest.mark.parametrize("kind,seed,operand,expected", [
    ("additive_sequence",3,4,[3,7,11,15]),
    ("multiplicative_sequence",2,2,[2,4,8,16]),
])
def test_progressions_hide_uncomputed_values_and_validate_transitions(kind,seed,operand,expected):
    states=replay(compile_operation(Operation(kind=kind,values=[seed],operand=operand,terms=4)))
    assert states[0]["defined_ids"] == ["item_0"]
    assert states[-1]["values"] == expected
    assert len(states[-1]["defined_ids"]) == 4
    assert all(len(a["defined_ids"]) <= len(b["defined_ids"]) for a,b in zip(states,states[1:]))


def test_derive_rejects_undefined_source_and_overflow():
    with pytest.raises(ValueError,match="outside the trace bounds"):
        compile_operation(Operation(kind="multiplicative_sequence",values=[900],operand=2,terms=2))
    trace=compile_operation(Operation(kind="additive_sequence",values=[2],operand=3,terms=3)).model_dump()
    trace["steps"][0]={"op":"derive","line":0,"indices":[2,1],"arithmetic":"add","operand":3}
    with pytest.raises(ValueError):
        Trace.model_validate(trace)


def test_review_package_and_sealed_manifest():
    rows, _=forms()
    assert len(rows)==139 and all(r["reviewer_decision"]=="pending" for r in rows)
    assert all(r["independent_reviewer"] is None for r in rows)
    m=json.loads((SEALED/"manifest.json").read_text())
    assert hashlib.sha256((SEALED/"inputs.jsonl").read_bytes()).hexdigest()==m["input_sha256"]
    assert hashlib.sha256((SEALED/"labels.enc").read_bytes()).hexdigest()==m["ciphertext_sha256"]
    assert len(m["families"])==12


def test_unseal_rejects_wrong_key_without_opening_labels(tmp_path):
    key=tmp_path/"wrong.json"
    key.write_text(json.dumps({"mac_key":"00"*32,"password":"wrong"}))
    with pytest.raises(ValueError,match="authentication"):
        unseal(SEALED,key)
