import json
from pathlib import Path

import pytest

from backend.app.veim.audit_v2 import audit, challenge_records, probe_report
from backend.app.veim.baseline import group, read_rows, train_models, metrics
from backend.app.veim.propose import propose
from scripts.veim_build_seed_v2 import records

ROOT = Path(__file__).resolve().parents[2]


def test_expansion_reproducible_and_unreviewed():
    saved = [json.loads(s) for s in (ROOT / "data/veim/expansion_v2.jsonl").read_text().splitlines()]
    assert saved == list(records())
    assert len(saved) >= 150
    assert all(r["review"] == "unreviewed" and r["license"] == "CC0-1.0" for r in saved)


def test_training_and_evaluation_groups_are_separate():
    seed, expanded = read_rows()
    training = {group(r) for r in seed if r["split"] == "train"}
    for r in seed + expanded:
        if r["split"] == "acceptance":
            assert group(r) not in training
    assert any(group(r) in training for r in seed if r["split"] == "validation")
    # Related queue rows are excluded by the evaluator, not silently scored.
    assert all(group(r) not in training for r in expanded if r["split"] in ("validation", "test"))


def test_audit_does_not_certify_truth_and_probes_are_bounded():
    result = audit()
    assert len(result["seed_audit"]) == 49
    assert all(r["factual_status"] == "not_independently_verified" for r in result["seed_audit"])
    assert result["distribution"]["exact_duplicate_sources"] == 0
    assert "unverified_truth" in next(r for r in probe_report() if r["id"] == "false_math")["observed_flags"]
    saved = [json.loads(s) for s in (ROOT / "data/veim/challenges_v2.jsonl").read_text().splitlines()]
    assert saved == list(challenge_records())
    assert all(r["split"] == "challenge_only" for r in saved)


def test_noun_request_is_not_treated_as_content():
    assert propose("A lesson on plate tectonics, please.").status == "needs_content"
    assert propose("A lesson on plate tectonics describes moving plates.").intent == "content"


def test_training_rejects_unreviewed_data():
    _, expanded = read_rows()
    with pytest.raises(ValueError, match="author-checked"):
        train_models([r for r in expanded if r["split"] == "train"])


def test_smoke_fit_and_multilabel_metrics():
    pytest.importorskip("sklearn")
    from backend.app.veim.baseline import predict
    seed, _ = read_rows()
    models = train_models([r for r in seed if r["split"] == "train"])
    rows = [r for r in seed if r["split"] == "test"]
    predictions = predict(models, [r["source"] for r in rows])
    scores = metrics(rows, predictions, ("intent", "capabilities"))
    assert len(predictions) == len(rows)
    assert 0 <= scores["capabilities"]["exact_match"] <= 1
