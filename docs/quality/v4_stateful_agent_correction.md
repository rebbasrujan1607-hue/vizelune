# V4 stateful agent correction

**Offline verification only.** No model was contacted, no live authorization
was issued, and no production route was connected. The previous Luna run
remains a failed feasibility gate. This change does not establish autonomous
educational quality.

## Implementation

- [StatefulAgent](../../experiments/v4_feasibility/stateful_agent.py) owns one
  job's runtime, original input, history, call IDs, mutations, progress, limits
  and status. It preserves response items and returns each tool result with its
  originating call ID. The initial user input and stage instructions stay fixed
  within a configuration.
- [Provider](../../backend/app/ai/provider.py) supports opt-in client-managed
  history with `store=False` and `reasoning.encrypted_content`. Returned
  reasoning items remain opaque. [Service](../../backend/app/ai/service.py)
  validates call/output pairing, rejects privileged input messages, binds the
  entire input to the approval digest, and includes history and schemas in the
  input estimate. Image plus conversation is rejected.
- Tool results carry a versioned scene delta, not repeated full snapshots.
  Applying the deltas reconstructs the scene; `inspect(scene)` returns a full
  snapshot. Configuration B also reports inspected source, recorded and
  structurally validated objective IDs, linked/narrated passages, outstanding
  requirements, recent errors and remaining resources. Validation here means
  the existing source/geometry checks, not independent educational correctness.
- Duplicate call IDs stop the session. Repeating an identical successful
  mutation under a new ID returns an error without mutating again. This can
  also reject an intentional identical instance; use distinct placement or
  properties where supported. Five unchanged turns stop as unresolved.
- [Ledger](../../backend/app/ai/ledger.py) retains the existing shared phase
  guard and adds atomic per-configuration guards. The session requires both,
  an exact turn-specific single-use approval ID, and a matching request digest.
  Timeouts and cancellation retain uncertain reservations through the existing
  service. History is in memory; interrupted sessions cannot resume.

## Payload evidence

The [before audit](v4_luna_conversation_state_audit.md) and
[reconstructed before bodies](v4_luna_reconstructed_payloads.json) show a
fresh string input with no call/output pairing. The
[after bodies](v4_stateful_payloads.json) are complete synthetic SDK request
bodies captured by an in-memory HTTP mock, without headers or credentials.
They are not live provider captures.

For example, the second construction request now has input items in this order:

    user(original source and initial state)
    reasoning(encrypted mock content, when returned)
    function_call(call_id=call_mock_1, name=inspect)
    function_call_output(call_id=call_mock_1, output=host result and scene delta)

The planning configuration first receives a structured plan, then includes its
response items and host progress before construction. Model plans remain
suggestions; the host validates all tool actions independently.

## Offline results

The [focused tests](../../tests/feasibility/test_stateful_agent.py) use the
official SDK with an in-memory transport and temporary ledgers. Scripted
responses verified matched IDs, opaque reasoning retention, source inspection
to construction, a rejected preview followed by placement correction, valid
preview and finalization. The trusted renderer also encoded a silent H.264
preview in a temporary directory. Separate tests covered independent jobs,
duplicate calls, cancellation with an uncertain reservation, budget exhaustion,
stagnation, input limits, invalid history and concurrent ledger guards.
These are host controls, not autonomous model decisions.

Python 3.12: **582 passed, 3 skipped**, one existing Starlette HTTPX warning.
Frontend: **12 passed**; ESLint, TypeScript, production build, schema check,
Python compilation, dependency consistency and Git whitespace checks passed.
Pip disabled its unwritable cache. Recreate the synthetic payloads with:

    .venv312/bin/python -m experiments.v4_feasibility.stateful_evidence

## Proposed evaluations (not authorized for live use)

| Setting | A: continuity only | B: educational planning |
|---|---|---|
| Input | Original “Heat causes expansion.” | Four-sentence explanation of thermal expansion in solids |
| Effort / output ceiling | `none` / 320 | `medium` / 2,048 |
| Planning | None | One structured, source-linked plan before tool construction |
| Progress | Original state via deltas | Deltas plus explicit outstanding requirements |
| Limits | 24 turns, 600 s, 40 calls, 2 revisions, 5 stalled turns | Same, including planning turn |

A preserves the previous educational instructions and settings, adding only
the state protocol. B tests a different, more complete task; it cannot isolate
the effect of reasoning effort. A later effort-only comparison would need a
separate controlled design and authorization. Neither setting guarantees
successful composition. The source entailment and visual capabilities remain
the existing restricted ones.

The project contract also permits `low`, `high`, `xhigh` and `max`. A retains
`none` for comparison; B proposes `medium` to allow planning without using
the higher latency settings. These choices are not measured quality rankings.
The medium path allows a 120-second provider timeout within the 600-second
job deadline; the output ceiling includes both reasoning and visible tokens.

## Conservative financial bounds

All figures are local estimates, not invoices or authorization. The Luna price
configuration reserves 250 nanodollars per input token and 500 per output token.
The input proxy includes the full serialized history, encrypted reasoning,
instructions, tool or plan schema and framing allowance. Output ceilings
include reasoning tokens. No history is silently truncated; a request over
24,000 proxy tokens or the budget is refused.

| Estimate | A | B |
|---|---:|---:|
| Maximum reservation for one request | $0.006160 | $0.007024 |
| Gross 24-request upper bound without a budget gate | $0.147840 | $0.168576 |
| Proposed durable cap on settled + outstanding | $0.008 | $0.008 |
| First mock request reservation | $0.00381050 | $0.00363300 |

The sampled A second request reserves $0.00394225; B's second and third
reserve $0.00571450 and $0.00611150. These include growing mock history, not
predictions of live token counts. The two proposed caps total $0.016. Each
request must fit alongside settled and uncertain amounts; the durable ledger
guards each prefix and the shared phase in one transaction. The 24-turn gross
bounds are **not** affordable under those caps, so either run may stop early.
The existing ledger was read only: upgrade $0.03448471, shared phase
$0.00344962 of $0.02, separate historical uncertain $0.00151125 unchanged.
Shared headroom is $0.01655038; nominal upgrade headroom is $0.06551529
($0.06400404 counting that uncertainty). The proposal fits those observed
limits but requires fresh authorization and a new ledger check before use.

## Remaining limitations

The proxy is conservative, not a provider billing guarantee. The existing
ledger freezes on an overrun and holds uncertain usage. Live acceptance of
encrypted reasoning and the model's ability to use the history remain untested.
The synthetic preview demonstrates the host path only. No independent teaching
review or autonomous model video exists. No Phase 3 work was started.
