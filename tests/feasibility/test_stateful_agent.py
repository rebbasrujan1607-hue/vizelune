import asyncio
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import httpx
import openai
import pytest

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.ledger import Ceilings, Ledger
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService, prepare
from backend.app.engines.cinematic_render import render_cinematic
from backend.app.engines.common import Context
from backend.app.engines.media import probe
from experiments.v4_feasibility.stateful_agent import (
    AgentConfig, CONFIG_A, CONFIG_B, SessionError, StatefulAgent, approval_prefix, experiment_ledger,
)


class MockResponses:
    """Scripted SDK responses, not model-generated decisions."""
    def __init__(self, outputs, *, repeat_id=False):
        self.outputs = outputs
        self.bodies = []
        self.repeat_id = repeat_id

    def handle(self, req):
        body = json.loads(req.content)
        self.bodies.append(body)
        n = len(self.bodies)
        value = self.outputs[n-1]
        reasoning = {"id": f"rs_{n}", "type": "reasoning", "summary": [],
                     "encrypted_content": f"opaque_mock_{n}"}
        if isinstance(value, dict):
            output = {"id": f"msg_{n}", "type": "message", "role": "assistant", "status": "completed",
                      "content": [{"type": "output_text", "text": json.dumps(value), "annotations": []}]}
        else:
            name, args = value
            output = {"id": f"fc_{n}", "type": "function_call",
                      "call_id": "call_repeat" if self.repeat_id else f"call_{n}",
                      "name": name, "arguments": json.dumps(args)}
        return httpx.Response(200, json={
            "id": f"resp_{n}", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed", "output": [reasoning, output],
            "usage": {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 0,
                      "cache_write_tokens": 0}, "output_tokens": 20,
                      "output_tokens_details": {"reasoning_tokens": 5}, "total_tokens": 120},
        })

    def service(self, path, planning=False, ceilings=Ceilings(), config=CONFIG_A):
        def client(**kwargs):
            assert kwargs["max_retries"] == 0
            return openai.AsyncOpenAI(api_key="offline-test-placeholder", **kwargs,
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(self.handle)))
        return SemanticService(experiment_ledger(path, config, ceilings), OpenAIProvider(client, function_tools=not planning),
                               live_enabled=True)


def approval(session, n):
    quote, _ = session.prepare_turn()
    return SpendAuthorization(scope="cinematic_upgrade", approval_id=approval_prefix(session.config) + str(session.turns+1),
                              request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)


def test_history_progress_correction_and_preview(tmp_path):
    async def scenario():
        session = StatefulAgent(CONFIG_A)
        p = next(iter(session.runtime.passages))
        calls = [
            ("inspect", {"section": "source"}),
            ("entity", {"passage": p, "term": "Heat", "kind": "process", "role": "subject"}),
            ("entity", {"passage": p, "term": "expansion", "kind": "state", "role": "result"}),
            ("relation", {"source": "e1", "target": "e2", "kind": "cause", "passages": [p]}),
            ("object", {"entity": "e1", "shape": "circle", "placement": {"zone": "left"}}),
            ("object", {"entity": "e2", "shape": "rectangle", "placement": {"zone": "left"}}),
            ("connection", {"relation": "r1", "source": "v1", "target": "v2"}),
            ("action", {"target": "v2", "kind": "move", "start": .2, "end": .8,
                        "destination": {"zone": "center"}}),
            ("objective", {"description": "Identify the causal relationship", "passages": [p],
                           "objects": ["v1", "v2"]}),
            ("narration", {"passages": [p]}),
            ("preview", {}),
            ("place", {"object_id": "v2", "placement": {"relative_to": "v1", "side": "right", "gap": 90}}),
            ("preview", {}),
            ("finalize", {}),
        ]
        mock = MockResponses(calls)
        service = mock.service(tmp_path / "ledger.db")
        assert not session.progress()["source_inspected"]
        assert session.progress()["validated_objective_ids"] == []
        for n in range(len(calls)):
            await session.step(service, approval(session, n))
        assert session.status == "finalized" and session.runtime.board is not None
        assert session.runtime.correction_records()[0]["result"]["status"] == "resolved"
        assert session.progress()["source_inspected"]
        assert session.progress()["validated_objective_ids"] == ["o1"]
        for n, body in enumerate(mock.bodies, 1):
            assert body["store"] is False and "previous_response_id" not in body
            assert body["include"] == ["reasoning.encrypted_content"]
            items = body["input"]
            assert items[0] == mock.bodies[0]["input"][0]
            for prior in range(1, n):
                call = next(i for i in items if i.get("type") == "function_call"
                            and i["call_id"] == f"call_{prior}")
                output = next(i for i in items if i.get("type") == "function_call_output"
                              and i["call_id"] == call["call_id"])
                assert isinstance(json.loads(output["output"])["ok"], bool)
                assert any(i.get("encrypted_content") == f"opaque_mock_{prior}" for i in items)
        assert any(not t["reply"]["ok"] for t in session.runtime.trace)
        updates = [json.loads(i["output"])["scene_update"] for i in session.history
                   if i.get("type") == "function_call_output"]
        rebuilt = {}
        for update in updates:
            for slot, change in update["changes"].items():
                if isinstance(change, dict) and "set" in change:
                    rebuilt.setdefault(slot, {}).update(change["set"])
                    for key in change["remove"]:
                        rebuilt[slot].pop(key, None)
                else:
                    rebuilt[slot] = change
        for slot, value in rebuilt.items():
            assert session.runtime.snapshot()[slot] == value
        # Trusted renderer control: a real silent preview, not autonomous model output.
        video = tmp_path / "scripted-preview.mp4"
        _, report = render_cinematic(Context(tmp_path), session.runtime.board,
                                     {"frames": 15, "fps": 30, "cues": []}, None, video)
        streams = probe(video)["streams"]
        assert report["layout_issues"] == []
        video_stream = next(s for s in streams if s["codec_type"] == "video")
        assert video_stream["codec_name"] == "h264" and video_stream["r_frame_rate"] == "30/1"
        assert abs(float(video_stream["duration"]) - .5) < .04
    asyncio.run(scenario())


def test_planning_is_bounded_and_carried_into_construction(tmp_path):
    async def scenario():
        session = StatefulAgent(CONFIG_B)
        plan = {"objectives": [{"description": "Explain changes in mean spacing",
                                "source_ids": ["src_agent_dev"], "visual_intention": "Compare two spacings"}],
                "sequence": ["Introduce vibration", "Explain spacing and expansion"], "unresolved": []}
        mock = MockResponses([plan, ("inspect", {"section": "source"})])
        await session.step(mock.service(tmp_path / "ledger.db", planning=True, config=CONFIG_B), approval(session, 0))
        await session.step(mock.service(tmp_path / "ledger.db", config=CONFIG_B), approval(session, 1))
        assert "text" in mock.bodies[0] and "tools" not in mock.bodies[0]
        assert mock.bodies[0]["reasoning"]["effort"] == "medium"
        assert mock.bodies[0]["max_output_tokens"] == 2048
        assert any(i.get("type") == "message" and i.get("role") == "assistant"
                   for i in mock.bodies[1]["input"])
        assert session.progress()["source_inspected"] and session.runtime.version == 0
    asyncio.run(scenario())


def test_duplicate_mutation_and_call_id_are_safe(tmp_path):
    async def scenario():
        session = StatefulAgent(CONFIG_A)
        p = next(iter(session.runtime.passages))
        call = ("entity", {"passage": p, "term": "Heat", "kind": "process", "role": "subject"})
        mock = MockResponses([call, call])
        service = mock.service(tmp_path / "one.db")
        await session.step(service, approval(session, 0))
        await session.step(service, approval(session, 1))
        assert session.runtime.version == 1 and session.errors == ["duplicate_operation"]
        other = StatefulAgent(CONFIG_A)
        assert other.runtime.version == 0 and not other.history and not other.seen_calls
        repeated = MockResponses([call, call], repeat_id=True)
        service = repeated.service(tmp_path / "two.db")
        await other.step(service, approval(other, 0))
        with pytest.raises(SessionError, match="duplicate_or_missing_call_id"):
            await other.step(service, approval(other, 1))
        assert other.runtime.version == 1 and other.status == "failed_unresolved"
    asyncio.run(scenario())


def test_resource_limits_and_cancel_fail_closed(tmp_path):
    async def scenario():
        limited = StatefulAgent(AgentConfig("continuity", "none", 320, False, False, max_input_proxy=4096))
        with pytest.raises(SessionError, match="context_limit"):
            limited.prepare_turn()
        session = StatefulAgent(CONFIG_A)
        mock = MockResponses([("inspect", {"section": "source"})])
        zero = Ceilings(cumulative=0, live_test=0, key_monthly=0, project_monthly=0, cinematic_upgrade=0)
        with pytest.raises(AIError, match="budget_exhausted"):
            await session.step(mock.service(tmp_path / "zero.db", ceilings=zero), approval(session, 0))
        assert not mock.bodies and session.runtime.version == 0
        cancelled = StatefulAgent(CONFIG_A)
        started = asyncio.Event()
        class SlowProvider:
            async def generate(self, **kwargs):
                started.set()
                await asyncio.Event().wait()
        ledger = tmp_path / "cancel.db"
        task = asyncio.create_task(cancelled.step(SemanticService(experiment_ledger(ledger, CONFIG_A), SlowProvider(), True),
                                                   approval(cancelled, 0)))
        await started.wait()
        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert cancelled.status == "cancelled" and cancelled.runtime.version == 0
        with sqlite3.connect(ledger) as db:
            assert db.execute("select status from reservations").fetchone()[0] == "uncertain"
    asyncio.run(scenario())


def test_stagnation_turn_limit_and_local_budget(tmp_path):
    async def scenario():
        calls = [("inspect", {"section": "source"})] * 5
        mock = MockResponses(calls)
        session = StatefulAgent(CONFIG_A)
        service = mock.service(tmp_path / "stalled.db")
        for n in range(5):
            await session.step(service, approval(session, n))
        assert session.status == "stalled_unresolved" and session.runtime.version == 0
        with pytest.raises(SessionError, match="stalled_unresolved"):
            session.prepare_turn()
        short = StatefulAgent(AgentConfig("continuity", "none", 320, False, False, max_turns=1))
        tiny = StatefulAgent(AgentConfig("continuity", "none", 320, False, False,
                                         max_experiment_nanos=1))
        with pytest.raises(SessionError, match="budget_limit_unresolved"):
            tiny.prepare_turn()
        single = MockResponses(calls)
        await short.step(single.service(tmp_path / "short.db"), approval(short, 0))
        assert short.status == "turn_limit_unresolved"
    asyncio.run(scenario())


def test_history_is_bound_and_invalid_pairing_rejected():
    session = StatefulAgent(CONFIG_A)
    _, options = session.prepare_turn()
    call = {"type": "function_call", "call_id": "call_1", "name": "inspect",
            "arguments": '{"section":"source"}'}
    answer = {"type": "function_call_output", "call_id": "call_1", "output": '{"ok":true}'}
    first = prepare(session.request, **{**options, "conversation": [call, answer]})[0]
    second = prepare(session.request, **{**options, "conversation":
                     [call, {**answer, "output": '{"ok":false}'}]})[0]
    assert first.request_digest != second.request_digest
    for history in ([call], [answer], [call, answer, answer], [call, call, answer],
                    [{"role": "system", "content": "untrusted"}]):
        with pytest.raises(AIError, match="invalid_conversation"):
            prepare(session.request, **{**options, "conversation": history})


def test_durable_configuration_and_shared_caps_are_atomic(tmp_path):
    path = tmp_path / "shared.db"
    ledger = experiment_ledger(path, CONFIG_A)

    def reserve(n):
        auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=approval_prefix(CONFIG_A) + str(n),
                                  request_digest="0" * 64, max_request_nanos=2_000_000)
        try:
            token = ledger.reserve(2_000_000, "gpt-6-luna", auth)
            ledger.uncertain(token)
            return True
        except AIError as exc:
            assert exc.code == "budget_exhausted"
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(reserve, range(8))) == 4
    other = experiment_ledger(path, CONFIG_B)
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=approval_prefix(CONFIG_B) + "1",
                              request_digest="0" * 64, max_request_nanos=8_000_000)
    token = other.reserve(8_000_000, "gpt-6-luna", auth)
    other.uncertain(token)
    # The shared guard also counts reservations from both configurations.
    shared = Ledger(path, phase_budget=(("universal_visual_",), 20_000_000))
    def shared_auth(n):
        return SpendAuthorization(scope="cinematic_upgrade", approval_id=f"universal_visual_other_{n}",
                                  request_digest="0" * 64, max_request_nanos=5_000_000)
    with pytest.raises(AIError, match="budget_exhausted"):
        shared.reserve(5_000_000, "gpt-6-luna", shared_auth(1))
    shared.reserve(4_000_000, "gpt-6-luna", shared_auth(2))
    with pytest.raises(AIError, match="budget_exhausted"):
        shared.reserve(1, "gpt-6-luna", shared_auth(3))
