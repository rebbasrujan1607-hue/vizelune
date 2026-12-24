# V4 Phase 2 Luna autonomous agent evaluation

**Gate not passed.** Luna used valid tool calls but never changed the scene. No
educational animation, eligible preview or finalization was produced. Stop at
Phase 2; do not proceed to Phase 3 on this evidence.

## Scope and protocol

Baseline runtime: `e4e32e8846e00762aedb82005c8a9352ee492727`. The Qwen gate
evidence was preserved separately in commit `79fa46c`. The source is the same
synthetic development diagnostic, “Heat causes expansion.” The existing runtime
owns IDs, evidence, state, geometry, validation, revisions and finalization.
No scene plan or educational choreography was supplied.

The experimental runner uses the existing Phase 7 provider, approval digest,
single-use ledger reservations and reconciliation. The provider's optional
function-calling mode exposes the 13 existing runtime tools as strict schemas;
it translates one returned function call to the same runtime envelope. Unlike
Qwen's JSON text envelope, Luna receives provider function schemas and must
return a function call. The schema projection requires all properties, with
nullable fields where applicable; the runtime still checks the full constraints.
The source and state are sent as user data, with the state included in the
approval digest. No new visual capabilities or production route were added.

The fixed limits were 24 model turns, 320 output tokens per turn, 600 seconds,
40 tool attempts, two revisions and five consecutive unchanged scene versions.
The lower turn ceiling than the Qwen runner's 32 is not material to either
observed stop; both stopped on stagnation. Luna used reasoning effort `none`,
standard processing, no built-in tools, `store=False` and zero SDK retries.
Function calls are declarations to the host, not external services. There was
one non-generative model lookup, followed by the authorized experiment only.
The account could retrieve the model and the five successful inference responses
established access for those requests. The [official model page](https://developers.openai.com/api/docs/models/gpt-6-luna)
and [pricing page](https://openai.com/api/) confirmed the model and standard rates.

## Results

| Measure | Qwen corrected gate | Luna |
|---|---:|---:|
| Model invocations | 8 | 5 |
| Accepted operations | 1 | 5 |
| Rejected operations | 7 | 0 |
| Scene mutations | 1 | 0 |
| Revisions / resolved corrections | 0 / 0 | 0 / 0 |
| Preview eligible / finalized | No / No | No / No |
| Generated output tokens | 420 | 85 |
| Prompt/input tokens | 5,627 | 8,600 |
| Run elapsed | 46.669 s | 10.565 s |
| Paid cost | $0 | $0.00076840 estimated from usage |

Elapsed times include different model loading and transport costs and are not
a controlled speed comparison. Luna's host peak RSS was 115,720,192 bytes;
provider memory is not measured. Qwen's local memory measurements are in the
[Qwen report](v4_agent_feasibility_gate.md).

Luna selected `inspect(section=source)` on all five turns. Every operation
succeeded, but inspection is read only; the same passage was returned each
time, and version 0 never changed. The host stopped at the five-turn stagnation
limit. There were no rejected operations to correct and no scene objects,
relationships, actions, objectives or narration to assess. Qwen created one
entity before repeatedly sending invalid nested arguments. Function calling
removed the observed envelope errors in this run, but did not produce creative
or educational decisions. The transcript does not establish why Luna chose
repeated inspection or whether a different protocol would succeed.

No preview was eligible. Conceptual correctness of a rendered explanation,
visual composition, animation, readability, continuity and educational
fulfillment are **unassessed**. A valid call is not a teaching result. No
cross-domain evaluation or additional run was performed.

Evidence: [actual tool calls and host feedback](v4_luna_agent_transcript.json),
[run and ledger summary](v4_luna_agent_summary.json),
[pre-run limits](v4_luna_agent_limits.json), and [Qwen transcript](v4_agent_gate_transcript.json).
Tool calls are recorded in normalized name/argument form; hidden model reasoning
is not available. The synthetic trace contains no credential.

## Financial accounting

Five requests settled. Provider-reported usage totals: 8,600 input tokens,
5,540 cached input tokens, 2,430 cache-write tokens, 630 other input tokens,
85 output tokens and 0 reasoning tokens. The local pricing calculation is
**$0.00076840**; this is not an independently verified invoice. Per-request
usage, reservation and cost are in the summary. The configured conservative
first reservation was $0.00371250. Gross reservation amounts across the five
sequential requests were $0.01869150; this is not simultaneous exposure or
spend, since each reservation was reconciled before the next request.
The largest settled-plus-current-reservation
exposure was $0.00442395, below the $0.017 ceiling. Unused reservations were
settled, and no new uncertain reservation remains.

The cumulative upgrade ledger increased from $0.03371631 to $0.03448471.
Nominal headroom under $0.10 is $0.06551529. The separate historical
$0.00151125 uncertain reservation remains untouched; counting it against
that headroom gives $0.06400404. Shared phase usage is $0.00344962 of $0.02.
The ledger was not frozen. Live service authorization was disabled on exit;
the private runner's exclusive marker and single-use approval IDs prevent a
repeat of this experiment. No public paid route, retries or credit purchases
were introduced.

## Verification and recommendation

Python 3.12: 575 backend tests passed, 3 skipped, with the existing Starlette
HTTPX deprecation warning. The new offline tests cover schema projection,
state-bound approvals and the SDK function-call/ledger boundary. Frontend:
12 passed; ESLint, TypeScript and production build passed. Schema drift,
Python compilation, dependency consistency and Git whitespace checks passed.
An initial npm invocation used the repository root and failed to find
`package.json`; the checks passed when run from `frontend/`. Pip reported
its cache directory was not writable and disabled caching.

The existing V3.3 engines, UI, contracts, local renderer and V5 restrictions
remain in place. The only shared changes are opt-in function calling and a
bounded, digest-bound runtime context. Neither is connected to public requests.
The requested acceptance requires a meaningful animated scene and preview;
neither was reached. Do not advance V4 on the basis of tool validity alone.

Offline quote only:

    .venv312/bin/python -m experiments.v4_feasibility.run_luna_agent --quote

The live command is single-use and requires separate authorization for any
future experiment. It must not be rerun as a verification step.
