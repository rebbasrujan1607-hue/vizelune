# V4 Phase 2 final model feasibility gate

**Result: corrected protocol did not pass.** One bounded local diagnostic ran on the committed runtime. No additional Qwen attempt, fresh concept evaluation, model video or paid request followed. The production workflow was not changed.

## Frozen configuration and evidence

- Baseline: `e4e32e8846e00762aedb82005c8a9352ee492727`.
- Implementation fingerprint: `64541c5ffb724da1d238c4ed22cd4aeee7bde464574883800706965ae5c93339`. This is SHA-256 of the sorted JSON map of 14 file hashes returned by `fingerprint()`; the map is in the [freeze manifest](v4_agent_gate_freeze.json).
- Prompt SHA-256: `149508453ca7fa5fbd53d3bae8b8c25e55043a85f6742d71ac647e8f014ebc86` for the exact system text plus serialized tool help.
- Input: `Heat causes expansion.`, source ID `agent_dev`, same diagnostic as before. Pinned Qwen revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`, MLX, temperature zero, thinking disabled. The worker verified local weights; no download.
- Limits: 32 turns, 320 generated tokens per turn, 600 seconds, 40 tool attempts, two revisions, five consecutive turns without a scene version change. The runner stopped itself at eight turns.
- [Corrected transcript](v4_agent_gate_transcript.json) and [machine summary](v4_agent_gate_summary.json). The implementation fingerprint and prompt hash matched before and after the run.

## Original failure audit

The [original transcript](v4_agent_development_transcript.json) contains 29 completed responses. All 15 rejected envelopes were syntactically valid JSON but carried a string version instead of the required strict integer: seven `entity` calls with version `"1"`, six `inspect` calls with `"1"`, and two `inspect` calls with `"1.0"`. The entity calls also used `text` instead of `term`. The envelope rejected them before argument validation.

The other 14 calls were accepted `inspect source` operations at version 0. Inspection does not mutate state; source passages were already present in the input, so the model repeated a read-only operation without progressing. There was no stagnation guard in that run. This is observable behavior, not evidence of the model's internal reasoning. The operator sent SIGINT while the host waited for invocation 30. No response or token count was recorded for that invocation; it was not a provider timeout.

The corrected protocol makes the host attach the snapshot version, so the model no longer has to generate it. It adds a five-turn stagnation stop and bounded error hints. It does not guarantee that a model will use the compact tool arguments, preserve identity or choose a meaningful teaching sequence.

## Corrected diagnostic

| Turn | Model action | Host result |
|---:|---|---|
| 1 | Create a text object using a passage ID as its entity ID | Rejected: `unknown_entity` |
| 2 | Create an entity with `text` | Rejected: missing `term`, extra `text` |
| 3 | Create `heat` using the compact entity tool | Accepted as `e1`; version 1 |
| 4–8 | Submit an entity with a nested `term` and extra `label` | Rejected each time: `term` must be a string and `label` is not a tool argument |

All eight outer envelopes were accepted; one tool operation succeeded and seven failed. There were no source inspections, relations, objects, connections, actions, objectives, previews, revisions or finalization. The first rejection was followed by a change toward creating an entity, but no supported correction operation occurred. The five unchanged turns after `e1` triggered the stop.

The repeated nested shape resembles the host's serialized scene representation, whereas the tool expects a compact `term` string. The feedback named invalid fields but did not give their expected shapes. That supports a tool-interface mismatch and observed failure to act on feedback. It does not establish that Qwen cannot reason about heat, nor that an alternative model will succeed. No geometry, evidence entailment or rendering failure was reached in this run.

Recorded usage: 8 model invocations, 5,627 prompt tokens, 420 generated tokens, 46.669 seconds host elapsed including startup, 42.787 seconds summed generation time. Peak sampled MLX allocation was 2,944,356,476 bytes and peak process RSS 1,329,872,896 bytes. Minimum sampled free-memory percentage was 37%; sampled swapout growth was zero. No model preview was eligible. Educational clarity, visual relevance, continuity and subjective quality remain unassessed.

## Proposed Luna comparison — authorization required

Use one private, operator-authorized diagnostic on the same source, source IDs, tool catalog, host-owned state, evidence rules, renderer and acceptance checks. Do not provide a visual plan or change educational guidance. Freeze the runtime and document any transport adapter separately. Keep the same 600-second, 40-call, two-revision and five-unchanged-turn stops. Cap the comparison at eight model turns, matching the observed Qwen run; report if the financial gate stops it earlier.

The existing Responses provider requires a strict output schema. A proposed transport-only wrapper is a strict object with one required string `call_json`, containing the same `{tool,args}` JSON expected by the host. Decode once, validate with the unchanged runtime, and attach the snapshot version on the host. Append only the transport encoding instruction; keep the educational prompt and tool definitions fixed. Reject malformed wrappers or inner calls with normal feedback. This adapter has **not** been implemented or tested against Luna. A full union of tool argument schemas is another option, but its estimated initial input proxy is 12,237 tokens, exceeding the proposed 8,192-token ceiling.

Use the existing private provider, authorization and ledger path. A future adapter must bind the exact input, state, schema, model and output ceiling into each single-use request digest. Do not put scene state into trusted instructions or label it source evidence. Use `gpt-6-luna` only, standard processing, `store=False`, no tools, no retries, no escalation. Keep any model reasoning within the output ceiling. Stop on refusal, incomplete response, timeout, uncertain usage, budget exhaustion, invalid output stagnation, or the normal runtime limits. Retain uncertain reservations; never retry an ambiguous request.

### Financial estimate, not authorization

The local ledger was read without modification: $0.03371631 settled in `cinematic_upgrade`, $0.06628369 nominal headroom under $0.10, and a separate $0.00151125 uncertain `live_test` reservation. The existing shared phase-prefix accounting has $0.00268122 used of $0.02. Include any new approved prefix in that guard; do not bypass it.

The repository's short-context Luna prices are 100 input, 10 cached, 250 maximum cache-write, and 500 output nanodollars per token. The existing conservative reservation uses the maximum input rate. These are configured estimates, not invoices. The proposed input proxy ceiling is 8,192, output ceiling 320, including reasoning. Recompute the exact provider payload and schema estimate before every request; the proxy includes a 4,096-token framing allowance. Stop rather than truncate source or state if it exceeds the ceiling.

- Per request: `8192 × 250 + 320 × 500 = 2,208,000` nanodollars = **$0.002208**.
- Eight at the ceiling would reserve $0.017664. Propose a hard aggregate cap of **$0.017**, including outstanding reservations, so the last request must be refused if it does not fit. Seven ceiling requests total $0.015456.
- The offline initial wrapper example has a 6,881-token proxy and $0.00188025 reservation; eight identical-size turns would be $0.015042. State grows, so this is illustrative, not a forecast or invoice. Requote the actual service payload, including its schema and framing, before authorization.
- Existing phase-prefix usage plus $0.017 is $0.01968122, below $0.02. Settled plus the separate uncertain reservation plus $0.017 is $0.05222756, leaving $0.04777244 against the $0.10 ceiling on that conservative view.

No authorization was created and no provider request was sent. A separate explicit approval must specify the cap and single-use grants. The provider's actual usage and billing could differ from the local proxy; fail closed and freeze on overruns.

## Suitability and regressions

Qwen is not suitable for autonomous composition through this fixed interface on this evidence. A stronger model comparison may distinguish interface friction from model reliability, but cannot be assumed to pass. Require a finalized scene with source-linked objectives, meaningful visual actions, a supported feedback correction and independent visual review before considering fresh cross-domain evaluation.

Backend: 572 passed, 3 skipped, one existing Starlette HTTPX deprecation warning. Frontend: 12 passed. ESLint, TypeScript, production build, schema drift check, dependency consistency and Python compilation passed. No paid expenditure, production changes, push, training or downloads occurred.
