# Luna conversation state audit

## Finding

The five successful tool calls were **five independent Responses requests**,
not a continued function-calling conversation. The host supplied the latest
scene and last result as user data, but did not return the prior function call,
its `call_id`, a matching `function_call_output`, or prior response items.
This is a confirmed integration gap. It does not prove that the gap caused
Luna's repeated inspection or that correcting it will produce a good lesson.

The original run saved normalized calls and host replies, not wire bodies or
provider call IDs. [Reconstructed bodies](v4_luna_reconstructed_payloads.json)
are the SDK's serialized JSON from an offline replay, **not** original network
captures. Headers and credentials are excluded. [Offline results](v4_luna_conversation_audit_results.json)
and the [original transcript](v4_luna_agent_transcript.json) are separate.

## Payload comparison

All five reconstructed requests have the same model, instructions, 13 strict
function definitions, `tool_choice="required"`, `parallel_tool_calls=false`,
`reasoning.effort="none"`, `max_output_tokens=320`, `store=false`, and
standard service tier. None has `previous_response_id`, `conversation` or a
`function_call_output` input item. The `input` field is one JSON string
containing source excerpts and a second JSON string, `runtime_context`.

| Turn | Previous result | Scene version | Calls remaining | Input bytes | Proxy | Reported input tokens |
|---|---|---:|---:|---:|---:|---:|
| 1 | null | 0 | 40 | 716 | 14,210 | 1,688 |
| 2 | inspect result | 0 | 39 | 845 | 14,339 | 1,728 |
| 3 | same inspect result | 0 | 38 | 845 | 14,339 | 1,728 |
| 4 | same inspect result | 0 | 37 | 845 | 14,339 | 1,728 |
| 5 | same inspect result | 0 | 36 | 845 | 14,339 | 1,728 |

Bytes refer to the serialized `input` string, not the whole HTTP body.
Between turns 2–5 only `state.calls_remaining` changes in the body; the source,
previous result, scene, instructions and tools are identical. The byte-based
proxy therefore stays constant. The provider reported equal token counts;
the exact provider tokenization cannot be recovered from the ledger. Cached
tokens still count in reported input usage. The actual first turn returned
`inspect(source)`; each later request included only its latest successful
result, not a record of the preceding inspections.

The decoded `runtime_context` starts with `previous_result: null` on turn 1.
On turns 2–5 it contains the same `{ok: true, passages: [...], version: 0}`
result. The source was already present in both the request excerpts and
`runtime_context.passages` before inspection. There is no matching
`function_call_output` item or originating call ID in any request.

## Code path

- [Runner](../../experiments/v4_feasibility/run_luna_agent.py#L96): constructs
  `context(runtime, last)`; [loop](../../experiments/v4_feasibility/run_luna_agent.py#L139)
  overwrites `last` and keeps no provider response history.
- [Provider request](../../backend/app/ai/provider.py#L98): calls
  `responses.create` with a fresh string input. [Response handling](../../backend/app/ai/provider.py#L144)
  retains name and arguments only; it drops the function `call_id`, response
  ID and other output items. Host sequencing associates the immediate result
  with the current turn, but there is no API-level call/result association.
- [Service](../../backend/app/ai/service.py#L69) binds the context into the
  approval digest; [pricing](../../backend/app/ai/pricing.py#L57) estimates
  input from UTF-8 byte lengths plus a framing allowance.
- [Runtime inspection](../../experiments/v4_feasibility/runtime.py#L282)
  returns source without changing the scene; [view](../../experiments/v4_feasibility/runtime.py#L418)
  exposes current state and remaining limits, not completed inspections or
  pending teaching milestones. [Submit](../../experiments/v4_feasibility/runtime.py#L365)
  records history locally, but that trace is not in model input.

The model could see the last `ok` source result, the empty scene and the
decreasing call allowance. It could distinguish a successful inspection from
an unbuilt scene from that data. There was no explicit inspection-complete
flag, repeated-read count, or pending-objective list. Why it chose inspection
again is not observable.

## Configuration and hypotheses

Mandatory function calling forced one tool choice each turn; it did not force
the source-inspection choice. Reasoning effort was `none`; the run reported
zero reasoning tokens. The 320-token ceiling includes generated tokens, but
each completed response used only 17 output tokens, so the observed calls
were not truncated by that ceiling. There was no separate educational planning
stage or persisted teaching plan: the model was asked to build directly using
tools. These settings and the missing conversation history may affect planning
and loop avoidance; their causal effects were not tested.

OpenAI's [function-calling guide](https://developers.openai.com/api/docs/guides/function-calling)
shows returning function outputs with the originating `call_id` and retaining
response output items. Its [conversation-state guide](https://developers.openai.com/api/docs/guides/conversation-state?api-mode=responses)
describes manually passing prior items or using stateful continuation.
The [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning)
also requires preserving reasoning items with tool calls where applicable.
The current snapshot strategy is valid as independent requests, but does not
implement that tool conversation protocol.

## Offline verification

Run `.venv312/bin/python -m experiments.v4_feasibility.audit_luna_conversation`.
It uses the real SDK with an in-memory HTTP mock and a temporary ledger. No
live requests or real credentials are used. Replaying the five saved calls
matched all host versions, success results and input proxies. A separate
scripted mock sequence (inspect, two entities, relation, two objects) advanced
versions 0, 1, 2, 3, 4, 5. Mock call IDs did not appear in subsequent requests.
This proves the host can progress when given suitable calls, not that Luna can
plan or complete the lesson.

## Recommended next evaluation

After separate authorization, freeze a complete educational explanation and
the acceptance rubric. Preserve call IDs and output items, return each tool
result with its matching ID, and carry the conversation using a documented
state strategy compatible with the retention policy. For a stateless path,
retain required reasoning items where applicable. Keep the host state as an
independent authority. Consider a bounded planning stage and an appropriate
reasoning effort with a larger, budgeted output allowance; change one factor
at a time to distinguish state handling from reasoning and task difficulty.
Measure construction, correction, finalization and actual visual teaching
quality. Do not treat tool validity as success. No live evaluation was run
during this audit.
