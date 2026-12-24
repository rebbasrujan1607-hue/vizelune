"""Generate synthetic payload evidence with an in-memory SDK transport only."""
import asyncio
import json
import tempfile
from pathlib import Path

import httpx
import openai

from backend.app.ai.contracts import SpendAuthorization
from backend.app.ai.pricing import PRICES
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService
from .run_luna_agent import ledger_state
from .stateful_agent import CONFIG_A, CONFIG_B, StatefulAgent, approval_prefix, experiment_ledger

OUT = Path("docs/quality")


async def sample(config, directory):
    session = StatefulAgent(config)
    passage = next(iter(session.runtime.passages))
    calls = [("inspect", {"section": "source"}),
             ("entity", {"passage": passage, "term": "heating" if config.planning else "Heat",
                         "kind": "process", "role": "subject"})]
    plan = {"objectives": [{"description": "Explain the supplied relationship",
                            "source_ids": ["src_agent_dev"], "visual_intention": "Compare the relevant states"}],
            "sequence": ["Introduce the source concepts", "Explain the relationship"], "unresolved": []}
    outputs = ([plan] if config.planning else []) + calls
    bodies, quotes = [], []

    def handle(req):
        bodies.append(json.loads(req.content))
        n = len(bodies)
        value = outputs[n-1]
        if isinstance(value, dict):
            item = {"id": f"msg_{n}", "type": "message", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": json.dumps(value), "annotations": []}]}
        else:
            name, args = value
            item = {"id": f"fc_{n}", "type": "function_call", "call_id": f"call_mock_{n}",
                    "name": name, "arguments": json.dumps(args)}
        return httpx.Response(200, json={
            "id": f"resp_{n}", "object": "response", "created_at": 1, "model": "gpt-6-luna",
            "status": "completed", "output": [{"id": f"rs_{n}", "type": "reasoning", "summary": [],
                                               "encrypted_content": f"synthetic_opaque_{n}"}, item],
            "usage": {"input_tokens": 100, "input_tokens_details": {"cached_tokens": 0,
                      "cache_write_tokens": 0}, "output_tokens": 20,
                      "output_tokens_details": {"reasoning_tokens": 5}, "total_tokens": 120},
        })

    def client(**kwargs):
        return openai.AsyncOpenAI(api_key="offline-test-placeholder", **kwargs,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))

    for n in range(len(outputs)):
        quote, _ = session.prepare_turn()
        quotes.append({"turn": n+1, "input_proxy": quote.input_token_estimate,
                       "output_ceiling": quote.output_token_ceiling, "reservation_nanos": quote.reserved_nanos})
        auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=approval_prefix(config) + str(n+1),
            request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
        service = SemanticService(experiment_ledger(Path(directory) / f"{config.name}.db", config),
            OpenAIProvider(client, function_tools=not (config.planning and n == 0)), live_enabled=True)
        await session.step(service, auth)
        service.live_enabled = False
    price = PRICES["gpt-6-luna"]
    return {"requests": bodies, "quotes": quotes, "hard_cap_nanos": config.max_experiment_nanos,
            "maximum_per_request_nanos": price.reserve(config.max_input_proxy, config.output_tokens),
            "gross_24_turn_upper_bound_nanos": config.max_turns *
                price.reserve(config.max_input_proxy, config.output_tokens)}


async def main():
    with tempfile.TemporaryDirectory(prefix="vizelune-stateful-evidence-") as temp:
        results = {c.name: await sample(c, temp) for c in (CONFIG_A, CONFIG_B)}
    # Read-only aggregate; no credential access or real provider calls.
    results["ledger_read_only_nanos"] = ledger_state()
    results["kind"] = "synthetic_mock_sdk_requests_not_live"
    (OUT / "v4_stateful_payloads.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: {a: v[a] for a in ("quotes", "hard_cap_nanos", "maximum_per_request_nanos",
                    "gross_24_turn_upper_bound_nanos")} for k,v in results.items() if isinstance(v, dict)
                    and "quotes" in v}))


if __name__ == "__main__":
    asyncio.run(main())
