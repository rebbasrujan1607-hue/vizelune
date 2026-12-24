"""Offline reconstruction only. All SDK traffic uses an in-memory HTTP transport."""
import asyncio
import json
import tempfile
from pathlib import Path

import httpx
import openai

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService, prepare
from .run_luna_agent import AgentCall, DEV_SOURCE, INSTRUCTIONS, context, request
from .runtime import Runtime

EVIDENCE = Path("docs/quality/v4_luna_reconstructed_payloads.json")
SUMMARY = Path("docs/quality/v4_luna_conversation_audit_results.json")
HISTORY = Path("docs/quality/v4_luna_agent_transcript.json")


async def replay(calls, directory):
    bodies, replies = [], []

    def handle(req):
        assert req.method == "POST" and req.url.path == "/v1/responses"
        body = json.loads(req.content)
        bodies.append(body)  # Body only; never headers or credentials.
        name, args = calls[len(bodies) - 1]
        return httpx.Response(200, json={
            "id": f"resp_audit_{len(bodies)}", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed",
            "output": [{"id": f"fc_audit_{len(bodies)}", "type": "function_call",
                        "call_id": f"call_audit_{len(bodies)}", "name": name,
                        "arguments": json.dumps(args)}],
            "usage": {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 0,
                       "cache_write_tokens": 0}, "output_tokens": 20,
                       "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 120},
        })

    def offline_client(**kwargs):
        return openai.AsyncOpenAI(api_key="offline-test-placeholder", **kwargs,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))

    service = SemanticService(Ledger(Path(directory) / "offline.db"),
                              OpenAIProvider(offline_client, function_tools=True), live_enabled=True)
    runtime, last = Runtime(DEV_SOURCE, "agent_dev"), None
    for turn in range(len(calls)):
        ctx = context(runtime, last)
        quote = prepare(request(), output_type=AgentCall, instructions=INSTRUCTIONS,
                        runtime_context=ctx)[0]
        approval = SpendAuthorization(scope="cinematic_upgrade", approval_id=f"offline_audit_{turn}",
            request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
        captured = []
        await service.execute(request(), approval, output_type=AgentCall, instructions=INSTRUCTIONS,
                              runtime_context=ctx, capture_output=captured.append)
        last = runtime.submit(captured[0], host_version=runtime.version)
        replies.append({"ok": last["ok"], "version": last["version"], "proxy": quote.input_token_estimate})
    service.live_enabled = False
    return bodies, replies, runtime


async def main():
    original = json.loads(HISTORY.read_text())
    calls = [(json.loads(t["model_call"])["tool"], json.loads(t["model_call"])["args"])
             for t in original["turns"]]
    with tempfile.TemporaryDirectory(prefix="vizelune-offline-audit-") as tmp:
        bodies, replies, _ = await replay(calls, Path(tmp) / "historical")
        assert replies == [{"ok": t["reply"]["ok"], "version": t["reply"]["version"],
                            "proxy": t["input_proxy"]} for t in original["turns"]]
        assert all("previous_response_id" not in b and "conversation" not in b for b in bodies)
        assert all("call_audit_" not in json.dumps(b) for b in bodies)
        contexts = [json.loads(json.loads(b["input"])["runtime_context"]) for b in bodies]
        assert all(c["state"]["version"] == 0 for c in contexts)
        assert contexts[1]["previous_result"] == original["turns"][0]["reply"]
        passage = original["turns"][0]["reply"]["passages"][0]["id"]
        diagnostic = [
            ("inspect", {"section": "source"}),
            ("entity", {"passage": passage, "term": "Heat", "kind": "process", "role": "subject"}),
            ("entity", {"passage": passage, "term": "expansion", "kind": "process", "role": "result"}),
            ("relation", {"source": "e1", "target": "e2", "kind": "cause", "passages": [passage]}),
            ("object", {"entity": "e1", "shape": "circle", "placement": {"zone": "left"}}),
            ("object", {"entity": "e2", "shape": "circle", "placement": {"zone": "right"}}),
        ]
        _, progression, runtime = await replay(diagnostic, Path(tmp) / "progression")
        assert all(r["ok"] for r in progression)
        assert [r["version"] for r in progression] == [0, 1, 2, 3, 4, 5]
    EVIDENCE.write_text(json.dumps({"kind": "offline_reconstruction_not_original_wire_capture",
        "body_only": True, "sdk_version": openai.__version__,
        "requests": [{"turn": i+1, "body": body} for i, body in enumerate(bodies)]},
        ensure_ascii=False, indent=2) + "\n")
    result = {"kind": "offline_mock_transport", "sdk_version": openai.__version__,
              "historical_replay": replies, "scripted_progression": progression,
              "scripted_final_counts": {k: len(v) for k,v in runtime.snapshot().items()},
              "previous_response_id": False, "conversation": False, "function_call_output": False,
              "mock_call_ids_returned_in_next_request": False, "network_requests": 0}
    SUMMARY.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    asyncio.run(main())
