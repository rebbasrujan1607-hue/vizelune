import math

import pytest
from pydantic import ValidationError

from backend.app.decision import classifier, complexity, dependencies, visualization
from backend.app.decision.models import DecisionInput
from backend.app.decision.planner import plan
from backend.app.decision.policy import load_policy
from backend.app.decision.prepared import DiagramInput, GraphInput, LogicInput, MathInput
from experiments.decision_cases import cases, make_input
from experiments.decision_evaluate import evaluate_case

CASES = {case["name"]: case for case in cases()}


def fixture(name):
    return make_input(CASES[name])


def edit(data, **changes):
    return DecisionInput.model_validate({**data.model_dump(), **changes})


@pytest.mark.parametrize("name", sorted(CASES))
def test_reviewed_reference_case(name):
    checks = evaluate_case(CASES[name])["checks"]
    assert checks["acceptable_strategy"]
    assert checks["mandatory_constraints"]
    assert checks["expected_coverage"]
    assert checks["determinism"]
    for key in ("fallback_suitability", "unresolved_detection", "prerequisite_ordering", "unsupported_rejection"):
        assert checks[key] is not False, key
    assert checks["unnecessary_visualization"] in (None, False)


def test_structural_classification_and_ambiguity():
    d = fixture("threads")
    result = classifier.classify(d.concepts[0], d.structures[0])
    assert {"code", "temporal", "interconnection", "description"} <= result.features.keys()
    plain = fixture("rainbow")
    structure = plain.structures[0].model_copy(update={"features": []})
    assert classifier.classify(plain.concepts[0], structure).ambiguities


def test_missing_and_unsupported_evidence_is_reported():
    data = fixture("rainbow").model_dump()
    data["structures"][0]["features"].append({"feature": "math", "evidence": "A formula is requested"})
    data["structures"][0]["unsupported_characteristics"] = ["Unparsed notation"]
    result = plan(DecisionInput.model_validate(data))
    assert result.feasibility == "partially_feasible"
    assert any("math" in u.reason for u in result.unresolved)
    assert any("Unparsed" in u.reason for u in result.unresolved)


def test_complexity_is_structural_and_deterministic():
    policy = load_policy()
    simple, complex_ = fixture("rainbow"), fixture("counter")
    a = complexity.assess(simple.concepts[0], simple.structures[0], policy)
    b = complexity.assess(complex_.concepts[0], complex_.structures[0], policy)
    assert a.level == "introductory" and b.score > a.score
    assert b == complexity.assess(complex_.concepts[0], complex_.structures[0], policy)
    assert b.factors["transitions"] > 0


def test_visualization_decisions_follow_structure():
    assert plan(fixture("rainbow")).decisions[0].visualization.necessity == "unnecessary"
    assert plan(fixture("counter")).decisions[0].visualization.necessity == "beneficial"
    data = fixture("rainbow").model_dump()
    data["structures"][0]["visual_feasibility_unknown"] = True
    result = plan(DecisionInput.model_validate(data))
    assert result.decisions[0].visualization.necessity == "unresolved"
    assert result.unresolved


def test_required_visual_without_supported_input_is_unresolved():
    data = fixture("rainbow").model_dump()
    data["structures"][0]["visual_required"] = True
    result = plan(DecisionInput.model_validate(data))
    assert result.decisions[0].visualization.necessity == "unresolved"
    assert result.decisions[0].visualization.feasible is False
    assert result.unresolved


def test_score_components_and_weighted_total():
    policy = load_policy()
    result = plan(fixture("threads"))
    for candidate in result.decisions[0].candidates:
        if candidate.total is None:
            assert candidate.rejected
        else:
            assert all(0 <= score <= 1 for score in candidate.scores.values())
            assert candidate.total == pytest.approx(sum(policy.weights[k] * v for k, v in candidate.scores.items()))
    assert result.policy_version == "1.0.0" and result.policy_digest


@pytest.mark.parametrize("weight", [-1, math.inf, math.nan, 0.9])
def test_invalid_policy_weights_rejected(weight):
    policy = load_policy().model_dump()
    policy["weights"]["relevance"] = weight
    with pytest.raises(ValidationError):
        type(load_policy()).model_validate(policy)


def test_policy_cannot_upgrade_snapshot():
    policy = load_policy()
    policy.operations["physical_simulation"].maturity = "verified"
    policy.operations["physical_simulation"].capability = "simulation_specification"
    with pytest.raises(ValueError):
        plan(fixture("physical"), policy)


def test_user_constraints_and_budget_precede_scoring():
    data = fixture("threads").model_dump()
    data["instructions"] = {"require": ["execution_trace"], "max_contributions": 1}
    result = plan(DecisionInput.model_validate(data))
    assert result.feasibility == "unresolved"
    assert not result.decisions[0].selected
    assert all(c.total is None for c in result.decisions[0].candidates)
    with pytest.raises(ValidationError):
        DecisionInput.model_validate({**data, "instructions": {"require": ["text"], "prohibit": ["text"]}})


def test_missing_dependencies_and_partial_capabilities():
    data = fixture("trusted_trace").model_dump()
    data["available_dependencies"] = ["visual_local"]
    result = plan(DecisionInput.model_validate(data))
    match = next(m for m in result.decisions[0].matches if m.operation == "trusted_trace")
    assert match.maturity == "unavailable" and not match.usable
    assert result.unresolved
    trace = next(m for m in plan(fixture("trusted_trace")).decisions[0].matches if m.operation == "trusted_trace")
    assert trace.maturity == "partial" and trace.usable


def test_untrusted_code_falls_back_without_execution():
    result = plan(fixture("uploaded_code"))
    trace = next(m for m in result.decisions[0].matches if m.operation == "trusted_trace")
    assert trace.maturity == "unsupported" and not trace.usable
    assert result.fallbacks[0].alternative == "code_walkthrough"
    assert "execution_trace" not in result.decisions[0].selected
    assert not result.bundle.engine_requests and not result.bundle.engine_responses


def test_fallback_cannot_claim_missing_objective():
    data = fixture("physical").model_dump()
    data["structures"][0]["alternatives"] = [{"operation": "physical_simulation", "method": "diagram",
        "preserves_objective": False, "rationale": "No physical model"}]
    result = plan(DecisionInput.model_validate(data))
    assert result.feasibility == "partially_feasible"
    assert result.fallbacks[0].alternative is None
    assert {r.state for r in result.coverage} >= {"partial", "unresolved"}


def test_blocked_fallback_does_not_claim_preservation():
    data = fixture("uploaded_code").model_dump()
    data["instructions"] = {"max_contributions": 1}
    result = plan(DecisionInput.model_validate(data))
    assert not result.fallbacks[0].preserves_objective
    assert any("Fallback blocked" in u.reason for u in result.unresolved)


def test_missing_objectives_and_minimum_are_not_silently_covered():
    data = fixture("rainbow").model_dump()
    data["concepts"][0]["coverage"]["minimum_objectives"] = 2
    result = plan(DecisionInput.model_validate(data))
    assert any("Minimum" in u.reason for u in result.unresolved)
    data["concepts"][0]["learning_objectives"] = []
    result = plan(DecisionInput.model_validate(data))
    assert result.bundle is None and result.feasibility == "unresolved"


def test_unmapped_content_and_foreign_objective():
    data = fixture("rainbow").model_dump()
    data["structures"][0]["parts"] = [{"text": "Unmapped", "objective_ids": []}]
    result = plan(DecisionInput.model_validate(data))
    assert any("no mapped" in u.reason for u in result.unresolved)
    data["structures"][0]["parts"][0]["objective_ids"] = ["obj_foreign"]
    assert plan(DecisionInput.model_validate(data)).feasibility == "invalid"


def test_prerequisites_shared_order_and_reciprocal_relations():
    data = fixture("state_machine")
    result = plan(data)
    assert result.order == ["con_foundation", "con_state_machine"]
    assert result.bundle.scene_plan.scenes[1].dependency_ids
    concepts = [c.model_copy(update={"related_concepts": [data.concepts[1-i].concept_id]})
                for i, c in enumerate(data.concepts)]
    order, _, errors = dependencies.order_concepts(concepts)
    assert order and not errors


def test_graph_rejects_cycles_duplicates_missing_and_conflicting_order():
    data = fixture("state_machine")
    by_id = {c.concept_id: c for c in data.concepts}
    a, b = by_id["con_foundation"], by_id["con_state_machine"]
    cycle = b.model_copy(update={"prerequisites": ["con_foundation"]})
    root = a.model_copy(update={"dependencies": ["con_state_machine"]})
    assert dependencies.order_concepts([cycle, root])[2]
    assert dependencies.order_concepts([a, a])[2]
    assert dependencies.order_concepts([b])[2]
    assert dependencies.order_concepts([a, b], [(b.concept_id, a.concept_id)])[2]
    self_dep = a.model_copy(update={"dependencies": [a.concept_id]})
    assert dependencies.order_concepts([self_dep])[2]


def test_scenes_split_and_keep_content_and_sources():
    result = plan(fixture("counter"))
    scenes = result.bundle.scene_plan.scenes
    assert len(scenes) > 1
    assert all(s.timing.measured_duration_us is None for s in scenes)
    assert all(s.contributions for s in scenes)
    image = plan(fixture("image"))
    assert image.bundle.scene_plan.scenes
    assert image.bundle.scene_plan.scenes[0].source_asset_ids == ["asset_image"]
    assert image.bundle.concepts[0].source_references[0].source_id == "src_image"


def test_no_source_or_cross_job_reference_bypass():
    data = fixture("image").model_dump()
    data["assets"][0]["job_id"] = "00000000-0000-0000-0000-000000000006"
    assert plan(DecisionInput.model_validate(data)).feasibility == "invalid"
    data = fixture("image").model_dump()
    data["assets"][0]["category"] = "diagram"
    assert plan(DecisionInput.model_validate(data)).feasibility == "invalid"


def test_structured_capability_inputs_are_bounded():
    with pytest.raises(ValidationError):
        LogicInput(gate="and", bits=9, ticks=1)
    with pytest.raises(ValidationError):
        GraphInput(points=[(0, 1), (1, 1)])
    with pytest.raises(ValidationError):
        MathInput(expression="x+2", tree=["add", ["symbol", "x"], ["int", 3]])
    with pytest.raises(ValidationError):
        MathInput(expression="__import__('os')", tree=["int", 1])
    with pytest.raises(ValidationError):
        DiagramInput(nodes={"a": "A"}, edges=[("a", "missing", "")])
    cycle = DiagramInput(nodes={"a": "A", "b": "B"}, edges=[("a", "b", ""), ("b", "a", "")])
    assert not cycle.is_tree()


def test_no_ready_label_without_prepared_input():
    data = fixture("and_gate").model_dump()
    data["structures"][0]["logic"] = None
    result = plan(DecisionInput.model_validate(data))
    match = next(m for m in result.decisions[0].matches if m.operation == "digital_logic")
    assert not match.usable and result.unresolved


def test_unknown_instructions_preserved_for_future_review():
    data = fixture("document").model_dump()
    data["instructions"] = {"uninterpreted": [{"source_id": "src_document"}]}
    result = plan(DecisionInput.model_validate(data))
    assert any(u.assistance == "future_semantic_review" for u in result.unresolved)


def test_comparison_requested_without_evidence_is_unresolved():
    data = fixture("rainbow").model_dump()
    data["instructions"] = {"include_comparison": True}
    assert any("comparison" in u.reason for u in plan(DecisionInput.model_validate(data)).unresolved)


def test_grouped_independent_concepts_keep_distinct_coverage():
    data = fixture("rainbow").model_dump()
    other = {**data["concepts"][0], "concept_id": "con_light", "title": "Light",
             "learning_objectives": [{"objective_id": "obj_light", "description": "Define light",
                                      "target_concept_ids": ["con_light"]}]}
    data["concepts"].append(other)
    data["structures"][0]["group"] = "optics"
    data["structures"].append({"concept_id": "con_light", "group": "optics",
                               "features": [{"feature": "definition", "evidence": "Definition"}]})
    result = plan(DecisionInput.model_validate(data))
    assert result.structurally_valid
    assert len(result.bundle.scene_plan.scenes) == 1
    assert set(result.bundle.scene_plan.scenes[0].concept_ids) == {"con_light", "con_rainbow"}
    assert {r.objective_id for r in result.coverage if r.state == "planned"} == {"obj_light", "obj_rainbow"}
    assert result.alternative_orders == [list(reversed(result.order))]


def test_narration_requires_explicit_language_and_respects_budget():
    data = fixture("rainbow").model_dump()
    data["language"] = None
    data["structures"][0]["required_operations"] = ["local_narration"]
    result = plan(DecisionInput.model_validate(data))
    assert result.unresolved
    assert not result.bundle.scene_plan.scenes[0].narration
    data["language"] = "en-US"
    result = plan(DecisionInput.model_validate(data))
    scene = result.bundle.scene_plan.scenes[0]
    assert scene.narration.language == "en-US"
    assert next(c for c in scene.contributions if c.engine_id == "E17").required


def test_equal_scores_use_documented_tie_break():
    policy = load_policy()
    policy.weights = {"relevance": 0, "benefit": 0, "accuracy": 1, "coverage": 0, "efficiency": 0}
    result = plan(fixture("threads"), policy)
    decision = result.decisions[0]
    valid = [c for c in decision.candidates if c.total is not None]
    winner = min(valid, key=lambda c: (-c.total, len(c.methods), c.methods))
    assert decision.selected == winner.methods


def test_long_content_is_split_without_truncation():
    data = fixture("rainbow").model_dump()
    original = "a" * 8500
    data["concepts"][0]["description"] = original
    data["concepts"][0]["learning_objectives"][0]["description"] = original
    result = plan(DecisionInput.model_validate(data))
    scenes = result.bundle.scene_plan.scenes
    assert "".join(text for s in scenes for text in s.content_requirements) == original
    assert all(sum(map(len, s.content_requirements)) <= 4000 for s in scenes)
    assert all(s.narration is None for s in scenes)
