from types import SimpleNamespace

import pytest

from backend.app.ai.errors import ReferenceError
from backend.app.intelligence.universal_visual import compile_visual
from backend.app.intelligence.visual_intelligence import compile_proposal
from experiments.controlled_visual import TeachingPlan, quote_checked, request, sources
from experiments.controlled_visual_controls import control
from experiments.controlled_visual_evidence import inspect_scene


@pytest.mark.parametrize("name", ["opportunity-cost", "surface-tension"])
def test_authored_controls_compile_without_a_model(name):
    source = next(s for n, _, _, s in sources() if n == name)
    spec = control(name, source)
    board = compile_visual(spec, source, ["con_control"], ["obj_control"], "uv.control")
    assert len(board.objects) == len(spec.objects)
    assert board.narration == source
    assert len(spec.objects) >= 5
    assert spec.actions


def test_evidence_rejection_is_not_repaired():
    req, _ = request()
    excerpt = req.excerpts[0]
    scene = {
        "source_id": excerpt.source_id,
        "objective": "Identify the cost of the best alternative.",
        "narration": "Choosing to study rules out working for pay.",
        "visual": {"mode": "visual", "required": True, "reason": "demonstration",
                   "objects": [
                       {"shape": "rectangle", "label": "studying", "x": 20, "y": 40, "w": 10, "h": 10},
                       {"shape": "rectangle", "label": "working for pay", "x": 75, "y": 40, "w": 10, "h": 10}],
                   "links": [{"a": 0, "b": 1, "evidence": "If paid work is the best alternative to studying"}]}
    }
    plan = TeachingPlan.model_validate({"scenes": [scene, {**scene, "source_id": "src_surface"}]})
    before = plan.scenes[0].model_dump()
    result = inspect_scene(plan.scenes[0], excerpt)
    assert result["first_compilation"]["category"] == "link_evidence"
    assert result["additional_preflight_findings"][0]["issue"] == "endpoint_labels_not_in_same_exact_evidence"
    assert plan.scenes[0].model_dump() == before
    with pytest.raises(ValueError, match="Link lacks source evidence"):
        compile_proposal(plan.scenes[0].visual, excerpt.text, scene["narration"], ["con_control"], excerpt.objective_ids)
    with pytest.raises(ReferenceError) as exc:
        plan.validate_references(req)
    assert (exc.value.reason, exc.value.scene_index) == ("link_evidence", 0)


def test_consumed_authorization_cannot_be_quoted(monkeypatch):
    import experiments.controlled_visual as experiment
    import backend.app.ai.pricing as pricing

    quote = SimpleNamespace(model="gpt-6-luna", reserved_nanos=1)
    monkeypatch.setattr(experiment, "prepare", lambda *a, **kw: (quote, None, None))
    monkeypatch.setattr(experiment, "ledger_state", lambda: (0, [
        (experiment.APPROVAL, "cinematic_upgrade", "settled", 1, 1)]))
    monkeypatch.setattr(pricing, "pricing_current", lambda: True)
    with pytest.raises(RuntimeError, match="single-use"):
        quote_checked()
