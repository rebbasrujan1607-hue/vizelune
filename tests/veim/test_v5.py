import hashlib
import json

import pytest

from backend.app.veim.v5_data import OUT, Target, bounded_checks, candidates
from backend.app.veim.v5_eval import parse
from backend.app.veim.v5_lessons import bridge
from backend.app.veim.v5_report import classify, multivalue
from backend.app.veim.v5_resources import GIB, enforce
from backend.app.veim.v5_audit import static_list
from backend.app.veim.v5_gate import decide
from backend.app.veim.v5_intent import review_intent
from backend.app.veim.lesson_video import speech


def test_v5_frozen_annotations_and_boundaries():
    rows = candidates()
    assert len(rows) == 139 and len({r["family"] for r in rows}) == 44
    assert all(r["target"]["outcome"] != r["source"] for r in rows)
    assert all(not r["target"]["source_context"] or r["target"]["source_context"] in r["source"] for r in rows)
    requests = [r for r in rows if r["target"]["intent"] == "knowledge_request"]
    assert requests and all(r["target"]["knowledge_needed"] and not r["target"]["source_context"] for r in requests)
    assert all(bounded_checks().values())
    manifest = json.loads((OUT / "manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == digest
    annotations = [json.loads(s) for s in (OUT / "annotations.jsonl").read_text().splitlines()]
    assert [r["id"] for r in rows] == [r["id"] for r in annotations]
    assert not {r["family"] for r in annotations if r["split"] == "train"} & {
        r["family"] for r in annotations if r["split"] == "validation"}


def test_v5_rejects_invented_source_and_missing_requirements():
    row = next(r for r in candidates() if r["target"]["intent"] == "source_content")
    target = row["target"]
    assert parse(row["source"], json.dumps(target))[0]
    assert parse(row["source"], json.dumps({**target, "source_context": "invented evidence"}))[0] is None
    assert parse(row["source"], json.dumps({**target, "intent": "missing_information", "unresolved": ""}))[0] is None
    with pytest.raises(ValueError, match="sequence"):
        bridge(row["source"], {**target, "method": "definition", "visual": "text"})


def test_v5_resource_guards_and_metrics():
    initial = {"disk_free_bytes": 14*GIB, "memory_free_percent": 50, "swapout_bytes": 0,
               "peak_rss_bytes": GIB, "mlx_peak_bytes": GIB}
    enforce(initial, initial)
    for change in ({"disk_free_bytes": 11*GIB}, {"memory_free_percent": 14},
                   {"swapout_bytes": 600*1024**2}, {"mlx_peak_bytes": 8*GIB}):
        with pytest.raises(RuntimeError):
            enforce({**initial, **change}, initial)
    assert classify(["a", "b"], ["a", "a"])["correct"] == 1
    assert multivalue([["a", "b"]], [["a"]])["micro_recall"] == .5


def test_v5_static_code_is_bounded_and_gate_rejects_regression():
    fence = chr(96)*3
    assert static_list(fence + "python\na = [1]\na.append(2)\n" + fence) == {"a": [1, 2]}
    assert static_list(fence + "python\na = dangerous()\n" + fence) is None
    def system(correct):
        return {"valid": correct, "intent": {"correct": correct}, "content_method": {"correct": correct},
                "content_visual": {"correct": correct}, "content_capabilities": {"exact": correct}}
    report = {"adapter_sha256": "frozen", "summary": {"base": system(2), "tuned": system(1)}}
    report["summary"]["base"]["outcome_proxy"] = {"fine_intent_correct": 2, "mean_token_jaccard": 1,
        "unsupported_content_claims": 0, "unmarked_suggested_examples": 0}
    report["summary"]["tuned"]["outcome_proxy"] = {"fine_intent_correct": 1, "mean_token_jaccard": .5,
        "unsupported_content_claims": 0, "unmarked_suggested_examples": 0}
    assert not decide(report, report)["eligible_for_one_shot_sealed"]


def test_v5_intent_guard_separates_requests_from_missing_or_unsafe_work():
    assert review_intent("Explain atomic number.") == "knowledge_request"
    assert review_intent("Calculate the area of a triangle.") == "missing_information"
    assert review_intent("Trace this code execution.") == "missing_information"
    assert review_intent("Execute this Python script.") == "unsupported_execution"
    assert review_intent("A resistor obeys V = I R.") == "source_content"


def test_local_speech_rejects_silent_synthesis(monkeypatch, tmp_path):
    from types import SimpleNamespace
    monkeypatch.setattr("backend.app.veim.lesson_video.subprocess.run",
                        lambda *args, **kwargs: SimpleNamespace(stdout=b"\0\0" * 100))
    with pytest.raises(ValueError, match="silent audio"):
        speech("A local narration example.", tmp_path, 0)
