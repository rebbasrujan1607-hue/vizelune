"""Provider boundary. The SDK is instantiated only on an authorized live call."""
from dataclasses import dataclass, field
import hashlib
import json
import base64
from typing import Protocol

from .diagnostics import from_sdk_exception
from .errors import AIError
from .pricing import ModelId


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    cached_tokens: int
    cache_write_tokens: int
    output_tokens: int
    reasoning_tokens: int
    write_30m_tokens: int | None = None
    write_12h_tokens: int | None = None


@dataclass(frozen=True)
class Reply:
    model: str
    status: str
    refused: bool
    text: str = field(repr=False)
    usage: Usage | None = None
    output_items: tuple[dict, ...] = field(default=(), repr=False)


class ProviderFailure(AIError):
    def __init__(self, code, rejected=False, diagnostics=None):
        super().__init__(code)
        self.rejected = rejected
        self.diagnostics = diagnostics or {}


def _fingerprint(model, instructions, content, schema, max_output_tokens, image=None, reasoning_effort=None):
    values = [model, instructions, content, schema, max_output_tokens]
    if image is not None:
        values.append(image.digest)
    if reasoning_effort is not None:
        values.append({"reasoning_effort": reasoning_effort})
    raw = json.dumps(values,
                     sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).digest()


@dataclass
class _LivePermit:
    fingerprint: bytes = field(repr=False)
    used: bool = False

    def consume(self, model, instructions, content, schema, max_output_tokens, image=None, reasoning_effort=None):
        if self.used or self.fingerprint != _fingerprint(model, instructions, content, schema, max_output_tokens, image, reasoning_effort):
            raise ProviderFailure("live_not_authorized", rejected=True)
        self.used = True


def _issue_permit(model, instructions, content, schema, max_output_tokens, image=None, reasoning_effort=None):
    # Called only after the service has checked approval and reserved the budget.
    return _LivePermit(_fingerprint(model, instructions, content, schema, max_output_tokens, image, reasoning_effort))


class Provider(Protocol):
    async def generate(self, *, model: ModelId, instructions: str, content: str,
                       schema: dict, max_output_tokens: int, permit: _LivePermit, image=None, reasoning_effort=None) -> Reply: ...


class OpenAIProvider:
    def __init__(self, client_factory=None, *, function_tools=False):
        # Dependency injection permits offline SDK boundary tests with no network client.
        self._client_factory = client_factory
        self._function_tools = function_tools

    async def generate(self, *, model, instructions, content, schema, max_output_tokens, permit=None, image=None, reasoning_effort=None):
        if not isinstance(permit, _LivePermit):
            raise ProviderFailure("live_not_authorized", rejected=True)
        permit.consume(model, instructions, content, schema, max_output_tokens, image, reasoning_effort)
        if isinstance(content, list) and image is not None:
            raise ProviderFailure("conversation_image_not_supported", rejected=True)
        input_data = content
        if image is not None:
            url = "data:image/png;base64," + base64.b64encode(image.png).decode("ascii")
            input_data = [{"role": "user", "content": [{"type": "input_text", "text": content},
                           {"type": "input_image", "image_url": url, "detail": "high"}]}]
        import openai

        try:
            factory = self._client_factory or openai.AsyncOpenAI
            timeout = (165.0 if max_output_tokens > 8192 else
                       120.0 if reasoning_effort in ("high", "xhigh", "max")
                       or (isinstance(content, list) and reasoning_effort == "medium") else 30.0)
            client = factory(base_url="https://api.openai.com/v1", max_retries=0, timeout=timeout)
        except openai.OpenAIError as exc:
            raise ProviderFailure("credentials_unavailable", rejected=True,
                                  diagnostics=from_sdk_exception(exc)) from None
        try:
            # No SDK retries: an ambiguous retry could incur a second charge.
            async with client:
                reasoning = {"reasoning": {"effort": reasoning_effort}} if reasoning_effort else {}
                continuity = {"include": ["reasoning.encrypted_content"]} if isinstance(content, list) else {}
                output_format = ({"tools": schema, "tool_choice": "required", "parallel_tool_calls": False}
                    if self._function_tools else {"text": {"format": {"type": "json_schema",
                        "name": "semantic_output", "strict": True, "schema": schema}}})
                response = await client.responses.create(
                    model=model, instructions=instructions, input=input_data,
                    max_output_tokens=max_output_tokens, store=False, service_tier="default", **reasoning,
                    **output_format, **continuity,
                )
        except openai.APITimeoutError as exc:
            raise ProviderFailure("provider_timeout", diagnostics=from_sdk_exception(exc)) from None
        except openai.AuthenticationError as exc:
            raise ProviderFailure("authentication_failed", rejected=True,
                                  diagnostics=from_sdk_exception(exc)) from None
        except openai.PermissionDeniedError as exc:
            raise ProviderFailure("permission_denied", rejected=True,
                                  diagnostics=from_sdk_exception(exc)) from None
        except openai.NotFoundError as exc:
            raise ProviderFailure("model_unavailable", rejected=True,
                                  diagnostics=from_sdk_exception(exc)) from None
        except openai.RateLimitError as exc:
            raise ProviderFailure("rate_limited", rejected=True,
                                  diagnostics=from_sdk_exception(exc)) from None
        except openai.BadRequestError as exc:
            raise ProviderFailure("request_rejected", rejected=True,
                                  diagnostics=from_sdk_exception(exc)) from None
        except openai.APIStatusError as exc:
            raise ProviderFailure("provider_error", diagnostics=from_sdk_exception(exc)) from None
        except openai.OpenAIError as exc:
            raise ProviderFailure("provider_error", diagnostics=from_sdk_exception(exc)) from None

        usage = None
        if response.usage is not None:
            u = response.usage
            try:
                writes = getattr(u.input_tokens_details, "cache_write_tokens_details", None)
                usage = Usage(u.input_tokens, u.input_tokens_details.cached_tokens,
                              u.input_tokens_details.cache_write_tokens, u.output_tokens,
                              u.output_tokens_details.reasoning_tokens,
                              getattr(writes, "ttl_30m_tokens", None), getattr(writes, "ttl_12h_tokens", None))
            except AttributeError:
                pass  # Unknown usage keeps the reservation held.
        refused = any(getattr(c, "type", None) == "refusal"
                      for item in response.output if getattr(item, "type", None) == "message"
                      for c in item.content)
        if self._function_tools:
            calls = [item for item in response.output if getattr(item, "type", None) == "function_call"]
            try:
                if len(calls) != 1 or calls[0].name not in {t["name"] for t in schema}:
                    raise ValueError("invalid_function_call")
                arguments = json.loads(calls[0].arguments)
                if not isinstance(arguments, dict):
                    raise ValueError("invalid_function_arguments")
                text = json.dumps({"tool": calls[0].name, "args": arguments}, ensure_ascii=False)
            except (ValueError, TypeError, KeyError, AttributeError):
                text = ""  # The service still accounts for usage before rejecting the output.
        else:
            text = response.output_text or ""
        items = ()
        if isinstance(content, list):
            # Keep every output item, including encrypted reasoning and function call IDs.
            # The caller owns the in-memory history; never include it in logs or repr.
            items = tuple(item.model_dump(mode="json", exclude_none=True) for item in response.output)
        return Reply(response.model, response.status, refused, text, usage, items)
