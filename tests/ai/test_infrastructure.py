import asyncio
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from backend.app.ai.contracts import SemanticRequest, SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.ledger import Ceilings, Ledger
from backend.app.ai.pricing import NANOS_PER_USD, PRICES, estimate_input
from backend.app.ai.provider import OpenAIProvider, ProviderFailure, Reply, Usage, _issue_permit
from backend.app.ai.router import route
from backend.app.ai.service import SemanticService, prepare


@pytest.fixture(autouse=True)
def current_pricing(monkeypatch):
    monkeypatch.setattr("backend.app.ai.pricing.pricing_current", lambda: True)


def request(**updates):
    return SemanticRequest.model_validate({
        "task": "concept_extraction", "required_objective_ids": ["obj_one"],
        "excerpts": [{"source_id": "src_one", "objective_ids": ["obj_one"], "text": "A gate has inputs."}],
        "local_supported": False, "justification": "Resolve ambiguous concepts", **updates,
    })


def auth(name="approval_one", **updates):
    return SpendAuthorization.model_validate({"scope": "live_test", "approval_id": name,
        "request_digest": prepare(request())[0].request_digest, "max_request_nanos": 100_000_000, **updates})


def rows(path):
    with sqlite3.connect(path) as db:
        return db.execute("SELECT status,reserved,cost FROM reservations ORDER BY rowid").fetchall()


class Fake:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, []

    async def generate(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.reply


def good_reply(**updates):
    body = {"items": [{"concept_id": "con_gate", "objective_ids": ["obj_one"],
                       "source_ids": ["src_one"], "text": "A gate has inputs."}],
            "unresolved_objective_ids": []}
    return Reply(**{"model": "gpt-6-luna", "status": "completed", "refused": False,
                    "text": json.dumps(body), "usage": Usage(100, 20, 30, 50, 10), **updates})


def sdk_args(content):
    args = dict(model="gpt-6-luna", instructions="synthetic", content=content,
                schema={"type": "object"}, max_output_tokens=100)
    return {**args, "permit": _issue_permit(args["model"], args["instructions"], args["content"],
                                           args["schema"], args["max_output_tokens"])}


def test_routes_prefer_local_and_require_justification():
    assert route(request(local_supported=True, justification="")).model is None
    with pytest.raises(AIError, match="semantic_justification_required"):
        route(request(justification=" "))
    assert route(request()).model == "gpt-6-luna"
    assert route(request(advanced=True)).model == "gpt-6.1-terra"
    with pytest.raises(AIError, match="sol_not_authorized"):
        route(request(model="gpt-6.2-sol"), auth())
    assert route(request(model="gpt-6.2-sol"), auth(allow_sol=True)).model == "gpt-6.2-sol"


def test_reasoning_and_extended_ceiling_are_bound_to_the_approval():
    base = request(task="scene_strategy", model="gpt-6-luna", max_output_tokens=24576)
    high = SemanticRequest.model_validate({**base.model_dump(), "reasoning_effort":"high"})
    assert prepare(base)[0].request_digest != prepare(high)[0].request_digest
    permit = _issue_permit("gpt-6-luna","instructions","content",{},24576,reasoning_effort="high")
    with pytest.raises(ProviderFailure,match="live_not_authorized"):
        permit.consume("gpt-6-luna","instructions","content",{},24576,reasoning_effort="low")
    with pytest.raises(ValidationError):
        request(task="quality_review",max_output_tokens=24576)


def test_selected_context_requires_all_objectives_and_never_truncates():
    with pytest.raises(ValidationError):
        request(required_objective_ids=["obj_one", "obj_two"])
    with pytest.raises(ValidationError):
        request(excerpts=[{"source_id": "src_one", "objective_ids": ["obj_one"], "text": "é" * 9000}])
    q, content, _ = prepare(request())
    assert "A gate has inputs." in content
    assert q.input_token_estimate > len(content.encode()) and q.reserved_nanos > 0
    assert estimate_input("😀", "") == 4100


def test_prices_include_reasoning_in_output_and_cache_writes():
    p = PRICES["gpt-6-luna"]
    assert p.usage_cost(Usage(100, 20, 30, 50, 10)) == 50*100 + 20*10 + 30*250 + 50*500
    assert p.reserve(100, 50) == 100*250 + 50*500
    assert p.usage_cost(Usage(100, 20, 30, 50, 10, 20, 10)) == 50*100 + 20*10 + 20*125 + 10*250 + 50*500
    with pytest.raises(ValueError):
        p.usage_cost(Usage(100, 20, 30, 50, 10, 20, 20))
    with pytest.raises(ValueError):
        p.usage_cost(Usage(10, 9, 2, 1, 2))
    assert PRICES["gpt-6.1-terra"].output == 5000
    assert PRICES["gpt-6.2-sol"].output == 10000


def test_no_credentials_or_provider_needed_when_disabled(tmp_path, monkeypatch):
    import openai
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **_: pytest.fail("SDK must not be initialized"))
    monkeypatch.delenv("VIZELUNE_ENABLE_LIVE_AI", raising=False)
    service = SemanticService(Ledger(tmp_path / "ledger.db"))
    with pytest.raises(AIError, match="live_not_authorized"):
        asyncio.run(service.execute(request(), auth()))
    with pytest.raises(AIError, match="use_local_engine"):
        asyncio.run(service.execute(request(local_supported=True)))


def test_settlement_and_unique_approval(tmp_path):
    path = tmp_path / "ledger.db"
    ledger = Ledger(path)
    fake = Fake(good_reply())
    service = SemanticService(ledger, fake, live_enabled=True)
    result = asyncio.run(service.execute(request(), auth()))
    assert result.verification == "not_independently_verified"
    assert result.estimated_cost_nanos == PRICES["gpt-6-luna"].usage_cost(good_reply().usage)
    assert rows(path)[0][0] == "settled"
    assert len(fake.calls) == 1
    with pytest.raises(AIError, match="approval_already_used"):
        asyncio.run(service.execute(request(), auth()))
    assert len(fake.calls) == 1


@pytest.mark.parametrize("error,status,code", [
    (ProviderFailure("authentication_failed", rejected=True), "released", "authentication_failed"),
    (ProviderFailure("permission_denied", rejected=True), "released", "permission_denied"),
    (ProviderFailure("model_unavailable", rejected=True), "released", "model_unavailable"),
    (ProviderFailure("rate_limited", rejected=True), "released", "rate_limited"),
    (ProviderFailure("provider_timeout"), "uncertain", "provider_timeout"),
    (TimeoutError(), "uncertain", "provider_timeout"),
    (RuntimeError("private message"), "uncertain", "provider_error"),
])
def test_failures_never_retry_and_uncertainty_is_held(tmp_path, error, status, code):
    path = tmp_path / "ledger.db"
    fake = Fake(error=error)
    with pytest.raises(AIError, match=code) as exc:
        asyncio.run(SemanticService(Ledger(path), fake, True).execute(request(), auth()))
    assert "private message" not in str(exc.value)
    assert len(fake.calls) == 1 and rows(path)[0][0] == status


@pytest.mark.parametrize("reply,code,status", [
    (good_reply(refused=True), "refusal", "settled"),
    (good_reply(status="incomplete"), "incomplete", "settled"),
    (good_reply(text='{"bad":true}'), "invalid_structured_output", "settled"),
    (good_reply(text='{"items":[],"unresolved_objective_ids":[]}'), "invalid_structured_output", "settled"),
    (good_reply(usage=None), "usage_unknown", "uncertain"),
    (good_reply(model="other-model"), "unexpected_model", "uncertain"),
])
def test_response_handling(tmp_path, reply, code, status):
    path = tmp_path / "ledger.db"
    with pytest.raises(AIError, match=code):
        asyncio.run(SemanticService(Ledger(path), Fake(reply), True).execute(request(), auth()))
    assert rows(path)[0][0] == status


def test_concurrent_reservations_and_live_cap(tmp_path):
    path = tmp_path / "ledger.db"
    caps = Ceilings(cumulative=100, live_test=50, key_monthly=100, project_monthly=100)
    ledger = Ledger(path, caps)
    def reserve(i):
        try:
            ledger.reserve(10, "gpt-6-luna", auth(f"approval_{i}"))
            return True
        except AIError as e:
            assert e.code == "budget_exhausted"
            return False
    with ThreadPoolExecutor(max_workers=12) as pool:
        assert sum(pool.map(reserve, range(20))) == 5
    assert sum(r[1] for r in rows(path)) == 50


def test_monthly_and_cumulative_caps_survive_restart(tmp_path):
    date = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    caps = Ceilings(cumulative=100, live_test=50, key_monthly=60, project_monthly=100)
    path = tmp_path / "ledger.db"
    ledger = Ledger(path, caps, lambda: date[0])
    token = ledger.reserve(60, "gpt-6-luna", auth("a", scope="application"))
    ledger.uncertain(token)
    with pytest.raises(AIError, match="budget_exhausted"):
        Ledger(path, caps, lambda: date[0]).reserve(1, "gpt-6-luna", auth("b", scope="application"))
    date[0] = datetime(2026, 2, 1, tzinfo=timezone.utc)
    ledger.reserve(40, "gpt-6-luna", auth("c", scope="application"))
    with pytest.raises(AIError, match="budget_exhausted"):
        ledger.reserve(1, "gpt-6-luna", auth("d", scope="application"))
    assert rows(path)[0][0] == "uncertain"


def test_overrun_freezes_ledger(tmp_path):
    path = tmp_path / "ledger.db"
    ledger = Ledger(path)
    fake = Fake(good_reply(usage=Usage(100_000, 0, 0, 50, 0)))
    with pytest.raises(AIError, match="usage_exceeded_reservation"):
        asyncio.run(SemanticService(ledger, fake, True).execute(request(), auth()))
    with pytest.raises(AIError, match="ledger_frozen"):
        ledger.reserve(1, "gpt-6-luna", auth("next"))


def test_cancellation_keeps_reservation(tmp_path):
    async def scenario():
        started = asyncio.Event()
        class Slow:
            async def generate(self, **kwargs):
                started.set()
                await asyncio.Event().wait()
        path = tmp_path / "ledger.db"
        service = SemanticService(Ledger(path), Slow(), True)
        task = asyncio.create_task(service.execute(request(), auth()))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert rows(path)[0][0] == "uncertain"
    asyncio.run(scenario())


def test_approval_limit_and_hard_ceiling(tmp_path):
    with pytest.raises(ValueError):
        Ceilings(cumulative=4*NANOS_PER_USD)
    with pytest.raises(AIError, match="approval_limit_exceeded"):
        Ledger(tmp_path / "ledger.db").reserve(2, "gpt-6-luna", auth(max_request_nanos=1))


def test_approval_bound_to_exact_request(tmp_path):
    fake = Fake(good_reply())
    with pytest.raises(AIError, match="approval_mismatch"):
        asyncio.run(SemanticService(Ledger(tmp_path / "ledger.db"), fake, True)
                    .execute(request(justification="A different task"), auth()))
    assert not fake.calls


def test_stale_prices_block_provider(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.app.ai.pricing.pricing_current", lambda: False)
    fake = Fake(good_reply())
    with pytest.raises(AIError, match="pricing_review_required"):
        asyncio.run(SemanticService(Ledger(tmp_path / "ledger.db"), fake, True).execute(request(), auth()))
    assert not fake.calls


def test_sdk_request_is_structured_and_has_no_tools(monkeypatch):
    import openai
    captured = {}
    class Client:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.responses = self
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def create(self, **kwargs):
            captured["request"] = kwargs
            class Response:
                model, status, output, output_text, usage = "gpt-6-luna", "completed", [], "{}", None
            return Response()
    monkeypatch.setattr(openai, "AsyncOpenAI", Client)
    args = sdk_args("synthetic")
    reply = asyncio.run(OpenAIProvider().generate(**args))
    with pytest.raises(ProviderFailure, match="live_not_authorized"):
        asyncio.run(OpenAIProvider().generate(**args))
    assert reply.status == "completed"
    assert captured["client"]["max_retries"] == 0
    assert captured["request"]["store"] is False
    assert captured["request"]["text"]["format"]["strict"] is True
    assert "tools" not in captured["request"]


def test_sdk_server_error_keeps_only_safe_diagnostics(monkeypatch):
    import httpx
    import openai
    real_client = openai.AsyncOpenAI

    def handle(_request):
        return httpx.Response(502, headers={"x-request-id": "req_offline_123"}, json={
            "error": {"message": "private response text", "type": "server_error", "code": "upstream_failure"}
        })

    def offline_client(**kwargs):
        return real_client(api_key="offline-placeholder", **kwargs,
                           http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))

    monkeypatch.setattr(openai, "AsyncOpenAI", offline_client)
    with pytest.raises(ProviderFailure, match="provider_error") as exc:
        asyncio.run(OpenAIProvider().generate(**sdk_args("synthetic")))
    assert exc.value.diagnostics == {
        "sdk_exception_category": "InternalServerError", "provider_status": 502,
        "provider_request_id": "req_offline_123", "provider_error_type": "server_error",
        "provider_error_code": "upstream_failure",
    }
    assert "private response text" not in str(exc.value)


def test_failure_diagnostics_are_safely_persisted(tmp_path):
    path = tmp_path / "ledger.db"
    diagnostics = {"sdk_exception_category": "InternalServerError", "provider_status": 502,
                   "provider_request_id": "req_offline_123", "provider_error_type": "server_error",
                   "provider_error_code": "upstream_failure", "ignored": "private body"}
    fake = Fake(error=ProviderFailure("provider_error", diagnostics=diagnostics))
    with pytest.raises(AIError, match="provider_error"):
        asyncio.run(SemanticService(Ledger(path), fake, True).execute(request(), auth()))
    with sqlite3.connect(path) as db:
        row = db.execute("""SELECT status,provider_status,provider_error_type,provider_error_code,
                            sdk_exception_category,provider_request_id FROM reservations""").fetchone()
    assert row == ("uncertain", 502, "server_error", "upstream_failure", "InternalServerError", "req_offline_123")


def test_ledger_drops_unrecognized_or_secret_like_diagnostics(tmp_path):
    path = tmp_path / "ledger.db"
    diagnostics = {"provider_status": 502, "provider_error_type": "private response body",
                   "provider_error_code": "sk_fake_secret_value", "sdk_exception_category": "BearerSecret",
                   "provider_request_id": "Authorization_header_value", "response_body": "private",
                   "request_content": "private", "authorization_header": "private"}
    fake = Fake(error=ProviderFailure("provider_error", diagnostics=diagnostics))
    with pytest.raises(AIError, match="provider_error"):
        asyncio.run(SemanticService(Ledger(path), fake, True).execute(request(), auth()))
    with sqlite3.connect(path) as db:
        row = db.execute("""SELECT provider_status,provider_error_type,provider_error_code,
                            sdk_exception_category,provider_request_id FROM reservations""").fetchone()
    assert row == (502, None, None, None, None)


def test_ledger_diagnostic_migration_preserves_uncertain_reservation(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE reservations (
            id TEXT PRIMARY KEY, month TEXT NOT NULL, scope TEXT NOT NULL, model TEXT NOT NULL,
            approval_id TEXT NOT NULL, status TEXT NOT NULL, reserved INTEGER NOT NULL, cost INTEGER,
            input_tokens INTEGER, cached_tokens INTEGER, write_tokens INTEGER, output_tokens INTEGER,
            reasoning_tokens INTEGER)""")
        db.execute("""INSERT INTO reservations
            (id,month,scope,model,approval_id,status,reserved) VALUES
            ('kept','2026-12','live_test','gpt-6-luna','old_approval','uncertain',1511250)""")
    Ledger(path)
    with sqlite3.connect(path) as db:
        row = db.execute("SELECT status,reserved,cost FROM reservations WHERE id='kept'").fetchone()
        columns = {item[1] for item in db.execute("PRAGMA table_info(reservations)")}
    assert row == ("uncertain", 1511250, None)
    assert {"provider_status", "provider_error_type", "provider_error_code",
            "sdk_exception_category", "provider_request_id"} <= columns


def test_official_sdk_serialization_with_offline_transport(monkeypatch):
    import httpx
    import openai
    real_client = openai.AsyncOpenAI
    captured = []
    def handle(req):
        captured.append(json.loads(req.content))
        return httpx.Response(200, json={
            "id": "resp_offline", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed",
            "output": [{"id": "msg_offline", "type": "message", "role": "assistant",
                        "status": "completed", "content": [{"type": "output_text",
                        "text": '{"items":[],"unresolved_objective_ids":["obj_one"]}', "annotations": []}]}],
            "usage": {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                      "output_tokens": 20, "output_tokens_details": {"reasoning_tokens": 5}, "total_tokens": 120},
        })
    def offline_client(**kwargs):
        return real_client(api_key="offline-test-placeholder", **kwargs,
                           http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))
    monkeypatch.setattr(openai, "AsyncOpenAI", offline_client)
    reply = asyncio.run(OpenAIProvider().generate(**sdk_args("synthetic")))
    assert reply.usage == Usage(100, 0, 0, 20, 5)
    assert json.loads(reply.text)["unresolved_objective_ids"] == ["obj_one"]
    assert len(captured) == 1 and captured[0]["store"] is False
    assert captured[0]["text"]["format"]["strict"] is True and "tools" not in captured[0]


def test_provider_requires_permit_before_sdk_initialization(monkeypatch):
    import openai
    monkeypatch.setattr(openai, "AsyncOpenAI", lambda **_: pytest.fail("SDK must not start"))
    args = sdk_args("synthetic")
    args.pop("permit")
    with pytest.raises(ProviderFailure, match="live_not_authorized"):
        asyncio.run(OpenAIProvider().generate(**args))
