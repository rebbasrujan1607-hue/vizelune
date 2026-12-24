import asyncio
import json

import httpx
import openai
import pytest

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService, prepare
from experiments.v4_feasibility.run_luna_agent import AgentCall, INSTRUCTIONS, context, request
from experiments.v4_feasibility.runtime import Runtime


def check_strict(schema):
    if isinstance(schema, list):
        for item in schema:
            check_strict(item)
    elif isinstance(schema, dict):
        if schema.get("type") == "object" and "properties" in schema:
            assert schema["additionalProperties"] is False
            assert set(schema["required"]) == set(schema["properties"])
        for item in schema.values():
            check_strict(item)


def test_tools_preserve_runtime_fields_and_bind_state():
    tools = AgentCall.provider_schema()
    check_strict(tools)
    objective = next(t for t in tools if t["name"] == "objective")
    assert "description" in objective["parameters"]["properties"]
    runtime = Runtime("Heat causes expansion.", "agent_dev")
    first = prepare(request(), output_type=AgentCall, instructions=INSTRUCTIONS,
                    runtime_context=context(runtime, None))[0]
    runtime.submit('{"tool":"entity","args":{"passage":"' + next(iter(runtime.passages)) +
                   '","term":"Heat","kind":"process","role":"subject"}}', host_version=0)
    second = prepare(request(), output_type=AgentCall, instructions=INSTRUCTIONS,
                     runtime_context=context(runtime, None))[0]
    assert first.request_digest != second.request_digest


def test_function_call_is_accounted_and_validated_offline(tmp_path, monkeypatch):
    captured = []
    real_client = openai.AsyncOpenAI
    runtime = Runtime("Heat causes expansion.", "agent_dev")
    passage = next(iter(runtime.passages))

    def handle(req):
        captured.append(json.loads(req.content))
        return httpx.Response(200, json={
            "id": "resp_offline", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed",
            "output": [{"id": "fc_offline", "type": "function_call", "call_id": "call_offline",
                        "name": "entity", "arguments": json.dumps({"passage": passage, "term": "Heat",
                        "kind": "process", "role": "subject"})}],
            "usage": {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                      "output_tokens": 20, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 120},
        })

    def offline_client(**kwargs):
        assert kwargs["max_retries"] == 0
        return real_client(api_key="offline-test-placeholder", **kwargs,
                           http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))

    monkeypatch.setattr(openai, "AsyncOpenAI", offline_client)
    ctx = context(runtime, None)
    quote = prepare(request(), output_type=AgentCall, instructions=INSTRUCTIONS, runtime_context=ctx)[0]
    approval = SpendAuthorization(scope="cinematic_upgrade", approval_id="test_agent",
        request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
    service = SemanticService(Ledger(tmp_path / "ledger.db"), OpenAIProvider(function_tools=True), True)
    result = asyncio.run(service.execute(request(), approval, output_type=AgentCall,
                                         instructions=INSTRUCTIONS, runtime_context=ctx))
    assert runtime.submit(result.output.model_dump_json(), host_version=0)["ok"]
    assert len(captured) == 1 and captured[0]["store"] is False
    assert captured[0]["tool_choice"] == "required" and captured[0]["parallel_tool_calls"] is False
    assert captured[0]["reasoning"]["effort"] == "none"
    assert "text" not in captured[0] and result.estimated_cost_nanos > 0


def test_context_rejects_oversized_input():
    with pytest.raises(Exception, match="context_limit"):
        prepare(request(), output_type=AgentCall, instructions=INSTRUCTIONS, runtime_context="x" * 16001)
