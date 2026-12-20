import asyncio
import io
from types import SimpleNamespace

import pytest
from PIL import Image, PngImagePlugin

from backend.app.ai.errors import AIError
from backend.app.ai.image_evidence import IMAGE_INPUT_ALLOWANCE, ImageEvidence
from backend.app.ai.provider import OpenAIProvider, ProviderFailure, _issue_permit
from backend.app.ai.service import prepare
from experiments.luna_visual_review import request


def evidence(color="red", size=(32, 32), metadata=False):
    buf = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    if metadata:
        info.add_text("private", "metadata")
    Image.new("RGB", size, color).save(buf, format="PNG", pnginfo=info)
    return ImageEvidence(buf.getvalue())


def test_image_bound_to_quote_and_permit():
    first, other = evidence(), evidence("blue")
    plain = prepare(request())[0]
    quote, content, schema = prepare(request(), image=first)
    assert quote.input_token_estimate == plain.input_token_estimate + IMAGE_INPUT_ALLOWANCE
    assert quote.request_digest != prepare(request(), image=other)[0].request_digest
    permit = _issue_permit(quote.model, "instructions", content, schema, 1536, first)
    with pytest.raises(ProviderFailure, match="live_not_authorized"):
        asyncio.run(OpenAIProvider().generate(model=quote.model, instructions="instructions", content=content,
                                             schema=schema, max_output_tokens=1536, permit=permit, image=other))


def test_image_rejects_metadata_size_and_non_review_tasks():
    with pytest.raises(ValueError):
        evidence(metadata=True)
    with pytest.raises(ValueError):
        evidence(size=(769, 432))
    req = request().model_copy(update={"task":"scene_strategy"})
    with pytest.raises(AIError, match="image_not_authorized"):
        prepare(req, image=evidence())


def test_provider_sends_only_bound_image_without_storage_or_tools():
    image = evidence()
    calls = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            self.responses = self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def create(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(model="gpt-6-luna", status="completed", usage=None,
                                   output=[], output_text="{}")

    permit = _issue_permit("gpt-6-luna", "instructions", "content", {}, 100, image)
    asyncio.run(OpenAIProvider(Client).generate(model="gpt-6-luna", instructions="instructions",
        content="content", schema={}, max_output_tokens=100, permit=permit, image=image))
    assert len(calls) == 1
    call = calls[0]
    assert call["store"] is False and "tools" not in call
    parts = call["input"][0]["content"]
    assert parts[0] == {"type":"input_text", "text":"content"}
    assert parts[1]["type"] == "input_image" and parts[1]["image_url"].startswith("data:image/png;base64,")
