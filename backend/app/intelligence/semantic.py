"""Offline semantic fixture validation through the Phase 7 routing and schemas.

There is deliberately no provider invocation here. Fixtures are never evidence of
real model quality or authorization to transmit source material.
"""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from ..ai.contracts import SemanticRequest
from ..ai.errors import AIError
from ..ai.contracts import SpendAuthorization
from ..ai.ledger import Ledger
from ..ai.provider import OpenAIProvider
from ..ai.service import SemanticService, prepare
from .knowledge import key
from .models import SemanticObservation


class FixtureSDK:
    """In-memory SDK stand-in. It has no HTTP client, credentials or network path."""
    def __init__(self, fixture, **options):
        if options.get("max_retries") != 0:
            raise ValueError("Fixture requires retries disabled")
        self.fixture, self.responses = fixture, self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def create(self, **request):
        if request.get("store") is not False or "tools" in request or request["model"] != "gpt-6-luna":
            raise ValueError("Unexpected fixture request")
        if self.fixture.state == "model_unavailable":
            import httpx
            import openai
            response = httpx.Response(404, request=httpx.Request("POST", "https://offline.invalid"))
            raise openai.NotFoundError("Offline fixture", response=response, body={})
        refused = self.fixture.state == "refusal"
        usage = SimpleNamespace(input_tokens=100, output_tokens=40,
            input_tokens_details=SimpleNamespace(cached_tokens=0, cache_write_tokens=0),
            output_tokens_details=SimpleNamespace(reasoning_tokens=0))
        return SimpleNamespace(model=request["model"], status="completed", usage=usage,
            output=[SimpleNamespace(type="message", content=[SimpleNamespace(type="refusal")])] if refused else [],
            output_text=self.fixture.output.model_dump_json() if self.fixture.output else "{}")


async def run_fixture(request, fixture, quote, path):
    factory = lambda **options: FixtureSDK(fixture, **options)
    service = SemanticService(Ledger(path), OpenAIProvider(client_factory=factory), live_enabled=True)
    approval = SpendAuthorization(scope="live_test", approval_id="offline_fixture", request_digest=quote.request_digest,
                                 max_request_nanos=quote.reserved_nanos)
    return await service.execute(request, approval)


def semantic_request(task, b, selected, oids):
    return SemanticRequest(task=task, required_objective_ids=oids,
        excerpts=[{"source_id": x.source_id, "objective_ids": oids, "text": x.text}
                  for x in [b, *selected.get(b.start, [])]],
        local_supported=False, justification="Local structural checks identified unresolved context",
        max_output_tokens=512)


def recommend(blocks, selected, findings, decision_input, observations):
    """Route only locally unresolved cases. A route is not permission to transmit."""
    by_id = {key("con", b): b for b in blocks}
    objectives = {c.concept_id: [o.objective_id for o in c.learning_objectives] for c in decision_input.concepts}
    seen = {(r.concept_id, r.task) for r in observations}
    tasks = {"ambiguity": "concept_extraction", "missing_context": "knowledge_synthesis",
             "possible_contradiction": "quality_review", "syntax": "code_explanation",
             "dependency": "mind_map_structure", "coverage": "quality_review"}
    result = list(observations)
    for f in findings:
        if f.concept_id not in by_id:
            continue
        task = tasks[f.category]
        if (f.concept_id, task) in seen:
            continue
        seen.add((f.concept_id, task))
        try:
            quote, _, _ = prepare(semantic_request(task, by_id[f.concept_id], selected, objectives[f.concept_id]))
            result.append(SemanticObservation(concept_id=f.concept_id, task=task, model=quote.model,
                                              state="assistance_required"))
        except (ValueError, AIError):
            result.append(SemanticObservation(concept_id=f.concept_id, task=task, state="context_unavailable"))
    return result


def evaluate_fixtures(fixtures, blocks, selected, findings, decision_input):
    by_start = {b.start: b for b in blocks}
    needs = {f.concept_id for f in findings if f.status == "unresolved"}
    seen, results = set(), []
    objectives = {c.concept_id: [o.objective_id for o in c.learning_objectives] for c in decision_input.concepts}
    for fixture in fixtures:
        b = by_start.get(fixture.primary_start)
        if not b:
            raise ValueError("Semantic fixture refers to an unknown primary block")
        cid = key("con", b)
        oids = objectives[cid]
        identity = (cid, fixture.task)
        if identity in seen:
            raise ValueError("Duplicate semantic fixture")
        seen.add(identity)
        if cid not in needs and fixture.task != "quality_review":
            results.append(SemanticObservation(concept_id=cid, task=fixture.task, state="not_needed"))
            continue
        quote = None
        try:
            request = semantic_request(fixture.task, b, selected, oids)
            quote, _, _ = prepare(request)
            with TemporaryDirectory(prefix="vizelune-fixture-") as temp:
                response = asyncio.run(run_fixture(request, fixture, quote, Path(temp) / "ledger.db"))
            if any(item.concept_id != cid for item in response.output.items):
                raise ValueError("Foreign concept")
            results.append(SemanticObservation(concept_id=cid, task=fixture.task, model=quote.model,
                                             state="fixture_validated", output=response.output))
        except AIError as exc:
            state = {"refusal": "refusal", "model_unavailable": "model_unavailable"}.get(exc.code, "invalid_output")
            results.append(SemanticObservation(concept_id=cid, task=fixture.task,
                                               model=quote.model if quote else None, state=state))
        except ValueError:
            results.append(SemanticObservation(concept_id=cid, task=fixture.task,
                                               model=quote.model if quote else None, state="invalid_output"))
    return results
