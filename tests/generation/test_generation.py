import asyncio
import json
import time
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import Settings
from backend.app.generation.manager import TRANSITIONS
from backend.app.generation.pipeline import GenerationError, build, graph_points, narration_text
from backend.app.main import create_app
from backend.app.models import GenerationJob, GenerationOutput
from backend.app.orchestration.layout import text_scene_layout
from backend.app.orchestration.registry import registry


@pytest.fixture
def settings(tmp_path):
    return Settings(storage_dir=tmp_path, database_url=f"sqlite:///{tmp_path / 'jobs.db'}", generation_enabled=True)


def post(client, text="A square has four equal sides."):
    return client.post("/api/v1/jobs", files=[("explanation", (None, text))])


def wait(client, job):
    for _ in range(200):
        result = client.get(f"/api/v1/jobs/{job}").json()
        if result["status"] in {"completed", "failed", "cancelled"}:
            return result
        time.sleep(.01)
    pytest.fail("Job did not reach a terminal state")


def test_completed_job_delivery_and_persistence(settings, monkeypatch):
    async def fake(job, explanation, instructions, attachments, root, cancel, progress):
        await progress("executing", 40)
        folder = root / "videos" / job
        folder.mkdir(parents=True)
        (folder / "video.mp4").write_bytes(b"synthetic test delivery")
        return {"validation": "passed_structural", "intake_notes": []}
    monkeypatch.setattr("backend.app.generation.manager.generate", fake)
    with TestClient(create_app(settings)) as client:
        response = post(client)
        assert response.status_code == 201 and response.json()["generation_available"]
        job = response.json()["job_id"]
        details = wait(client, job)
        assert details["status"] == "completed" and details["progress"] == 100
        assert client.get(details["video_url"]).content == b"synthetic test delivery"
        assert "storage" not in json.dumps(details)
        with client.app.state.session_factory() as db:
            assert db.get(GenerationOutput, job).video_path == f"videos/{job}/video.mp4"
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/v1/jobs/{job}/video").status_code == 200


def test_failure_and_cancellation_do_not_deliver(settings, monkeypatch):
    async def fail(*args):
        raise GenerationError("Unsupported local operation", report={"objectives": []})
    monkeypatch.setattr("backend.app.generation.manager.generate", fail)
    with TestClient(create_app(settings)) as client:
        job = post(client).json()["job_id"]
        result = wait(client, job)
        assert result["status"] == "failed" and result["error_message"] == "Unsupported local operation"
        assert client.get(f"/api/v1/jobs/{job}/video").status_code == 404
        assert client.post(f"/api/v1/jobs/{job}/cancel").status_code == 409
    async def slow(job, explanation, instructions, attachments, root, cancel, progress):
        await cancel.wait()
        raise asyncio.CancelledError()
    monkeypatch.setattr("backend.app.generation.manager.generate", slow)
    with TestClient(create_app(settings)) as client:
        job = post(client).json()["job_id"]
        assert client.post(f"/api/v1/jobs/{job}/cancel").status_code == 202
        assert wait(client, job)["status"] == "cancelled"
        assert client.get(f"/api/v1/jobs/{job}/video").status_code == 404


def test_interrupted_jobs_are_not_replayed(settings):
    app = create_app(settings)
    with TestClient(app):
        with app.state.session_factory() as db:
            job = GenerationJob(id=str(uuid4()), explanation="Saved source", status="processing")
            db.add(job)
            db.add(GenerationOutput(job_id=job.id, progress=40, stage="executing"))
            db.commit()
            job_id = job.id
    with TestClient(create_app(settings)) as client:
        result = client.get(f"/api/v1/jobs/{job_id}").json()
        assert result["status"] == "failed" and result["stage"] == "interrupted"
        assert client.get(f"/api/v1/jobs/{job_id}/video").status_code == 404


def test_transition_graph_is_terminal():
    assert TRANSITIONS["accepted"] == {"queued", "cancelled", "failed"}
    assert not TRANSITIONS["completed"] and not TRANSITIONS["failed"] and not TRANSITIONS["cancelled"]


@pytest.mark.parametrize("text,cap", [("A square has four equal sides.", "screen_content"),
    ("Simplify: x^2 + 2*x", "math_calculation"),
    ("An AND gate requires two ones.", "simulation_specification"),
    ("Graph: (0, 1), (1, 2), (2, 4)", "graph_specification"),
    ("```java\nclass A { void run() {} }\n```", "code_analysis")])
def test_compilation_uses_required_local_engines(text, cap):
    plan, execution, renders, validations = build(uuid4(), text, None, [], registry())
    assert plan.review_passed and not execution.unresolved
    assert cap in {t.request.capability for t in execution.tasks}
    assert len(renders) == len(validations) == len(plan.decision.bundle.scene_plan.scenes)
    assert {"narration_specification", "subtitle_specification", "composition_specification",
            "timeline_specification", "render_manifest", "validation_report"} <= {t.request.capability for t in execution.tasks}


def test_unsupported_and_unverified_inputs_are_not_rendered():
    with pytest.raises(GenerationError, match="unsupported"):
        build(uuid4(), "Simulate: an unsupported physical system.", None, [], registry())
    with pytest.raises(GenerationError, match="unresolved"):
        build(uuid4(), "The result is unclear. TODO", None, [], registry())


def test_layout_respects_duration_and_caption_bounds():
    args = dict(scene_id="scene_one", plan_id="plan_one", text="A square has four equal sides.",
                duration_us=2_000_000, audio="asset_voice", cues=[{"start_us": 0, "end_us": 2_000_000, "text": "A square"}])
    layers = text_scene_layout(**args)
    assert all(0 <= x["start_us"] < x["end_us"] <= args["duration_us"] for x in layers)
    assert text_scene_layout(**args, field="timeline")["state"] == "resolved"
    with pytest.raises(ValueError):
        text_scene_layout(**{**args, "duration_us": 31_000_000})
    assert narration_text("# Heading\n```java\nclass A {}\n```") == "Heading\nclass A {}"


def test_graph_requires_bounded_numeric_points():
    assert graph_points("Graph: (0, 1), (1, 2)") == [(0.0, 1.0), (1.0, 2.0)]
    for text in ("Graph: __import__('os')", "Graph: (0, 1), (1, 1)", "Graph: " + "1" * 201):
        with pytest.raises(GenerationError):
            graph_points(text)
