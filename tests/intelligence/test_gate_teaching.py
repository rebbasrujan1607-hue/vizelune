import json
from uuid import uuid4

import pytest

from backend.app.ai.creative_authorization import (CreativeGrant, authorized_direction, read_grant,
                                                  source_digest)
from backend.app.ai.ledger import Ledger
from backend.app.ai.service import prepare
from backend.app.generation.pipeline import build
from backend.app.intelligence import plan_intelligence
from backend.app.intelligence.creative_service import INSTRUCTIONS, direction_request
from backend.app.intelligence.gate_lesson import gate_lesson
from backend.app.intelligence.gate_teaching import circuit_objects, gate_teaching_plan
from backend.app.intelligence.general_direction import DirectorBrief
from backend.app.intelligence.models import IntelligenceInput
from backend.app.orchestration.registry import registry
from experiments.generalization_closure import PARAPHRASE
from tests.intelligence.test_gate_lesson import LESSON, INSTRUCTIONS as USER_INSTRUCTIONS


@pytest.mark.parametrize("source", [LESSON, PARAPHRASE])
def test_normal_build_derives_grouped_gate_scenes(source):
    data = IntelligenceInput(job_id=uuid4(), explanation=source, instructions=USER_INSTRUCTIONS)
    plan = plan_intelligence(data, block_chars=240)
    lesson = gate_lesson(plan.blocks)
    groups = gate_teaching_plan(plan.blocks, lesson)
    assert [g.kind for g in groups] == ["gate_rule", "gate_circuit", "gate_table", "gate_step", "gate_compare"]
    assert groups[3].order == [0, 1, 2, 3]
    result, execution, renders, _ = build(data.job_id, source, USER_INSTRUCTIONS, [], registry())
    assert len(renders) == 5
    assert [c for s in result.decision.bundle.scene_plan.scenes for c in s.concept_ids] == [
        c for s in plan.decision.bundle.scene_plan.scenes for c in s.concept_ids]
    boards = [t.arguments["storyboard"] for t in execution.tasks if t.request.capability == "render_manifest"]
    assert all(b and b["motion"]["gate"] == "xor" for b in boards)
    assert all("Learning Objectives" not in b["narration"] for b in boards)


def test_unknown_source_disables_grouping():
    data = IntelligenceInput(job_id=uuid4(), explanation=LESSON.replace("## Learning Objectives",
        "## Additional note\nAn unrelated observation needs separate review.\n\n## Learning Objectives"))
    plan = plan_intelligence(data, block_chars=240)
    assert gate_teaching_plan(plan.blocks, gate_lesson(plan.blocks)) is None


@pytest.mark.parametrize("gate", ["xor", "xnor"])
def test_exclusive_circuit_has_single_input_identities_and_checked_connections(gate):
    objects = circuit_objects(gate)
    assert len({o.id for o in objects}) == len(objects)
    assert [o.id for o in objects if o.shape == "circle" and o.signal in ("A", "B")] == ["cbit.a", "cbit.b"]
    wires = {o.id: o for o in objects if o.id.startswith("cwire.")}
    assert wires["cwire.a.inv"].points[0] == wires["cwire.a.second"].points[0]
    assert all(o.signal and o.pulse_stage is not None for o in wires.values())
    assert {o.signal for o in wires.values()} == {"A", "B", "notA", "notB", "term1", "term2", "Y"}


def test_worked_cases_follow_the_narrated_rows():
    from backend.app.engines.motion import event_schedule, gate_state
    from backend.app.intelligence.director import MotionPlan
    from backend.app.intelligence.gate_lesson import expected_rows

    rows = [list(r) for r in expected_rows("xor")]
    motion = MotionPlan(kind="gate_step", title="XOR gate", gate="xor", rows=rows, order=[0, 1, 2, 3])
    cues = [{"start": i*100, "end": (i+1)*100, "text": f"When A is {('zero','one')[a]} and B is "
             f"{('zero','one')[b]}, Y is {('zero','one')[y]}."} for i, (a, b, y) in enumerate(rows)]
    events = event_schedule(motion, 400, cues)
    assert events == [(0, 0), (100, 1), (200, 2), (300, 3)]
    assert [gate_state(motion, index)[-1] for _, index in events] == [0, 1, 1, 0]


def test_worked_case_output_reveals_in_each_case():
    from backend.app.engines.cinematic_state import evaluate
    from backend.app.intelligence.cinematic import storyboard
    from backend.app.intelligence.director import MotionPlan

    motion = MotionPlan(kind="gate_step", title="XOR gate", gate="xor",
                        rows=[[0, 0, 0], [0, 1, 1], [1, 0, 1], [1, 1, 0]], order=[0, 1, 2, 3])
    board = storyboard(motion, narration="Compare the inputs.", concept_ids=[], objective_ids=[])
    events = [(0, 0), (100, 1), (200, 2), (300, 3)]
    for start, index in events:
        early = {o["id"]: o for o in evaluate(board, start + 35, 400, events)}
        late = {o["id"]: o for o in evaluate(board, start + 80, 400, events)}
        assert "signal.y" not in early and "rule.caption" not in early
        assert late["signal.y"]["signal"] == motion.rows[index][-1]
        assert "rule.caption" in late
        assert late["wire.y"]["stroke"] == late["signal.y"]["stroke"]


def test_operator_grant_is_private_exact_and_disabled_by_default(tmp_path, monkeypatch):
    data = IntelligenceInput(job_id=uuid4(), explanation=PARAPHRASE, language="en-US")
    quote, _, _ = prepare(direction_request(data, registry()), output_type=DirectorBrief, instructions=INSTRUCTIONS)
    grant = CreativeGrant(source_digest=source_digest(data.explanation, data.instructions),
        request_digest=quote.request_digest, approval_id="test_grant", max_request_nanos=15_000_000)
    path = tmp_path / "grant.json"
    path.write_text(grant.model_dump_json())
    path.chmod(0o600)
    ledger = tmp_path / "ledger.sqlite3"
    Ledger(ledger)
    monkeypatch.setenv("VIZELUNE_CREATIVE_GRANT", str(path))
    monkeypatch.setenv("VIZELUNE_AI_LEDGER_PATH", str(ledger))
    monkeypatch.setenv("VIZELUNE_ENABLE_LIVE_AI", "0")
    assert authorized_direction(data, registry()) is None
    monkeypatch.setenv("VIZELUNE_ENABLE_LIVE_AI", "1")
    service, auth = authorized_direction(data, registry())
    assert auth.request_digest == quote.request_digest and service.live_enabled
    other = data.model_copy(update={"explanation": "Different educational content."})
    assert authorized_direction(other, registry()) is None
    path.chmod(0o644)
    with pytest.raises(ValueError, match="private"):
        read_grant(path)


def test_grant_rejects_changed_request(tmp_path, monkeypatch):
    data = IntelligenceInput(job_id=uuid4(), explanation=PARAPHRASE)
    path = tmp_path / "grant.json"
    path.write_text(json.dumps({"source_digest": source_digest(PARAPHRASE, ""), "request_digest": "0"*64,
                                "approval_id": "test_grant", "max_request_nanos": 15_000_000}))
    path.chmod(0o600)
    monkeypatch.setenv("VIZELUNE_CREATIVE_GRANT", str(path))
    monkeypatch.setenv("VIZELUNE_ENABLE_LIVE_AI", "1")
    with pytest.raises(ValueError, match="match"):
        authorized_direction(data, registry())
