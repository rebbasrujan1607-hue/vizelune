# Phase 7: external semantic assistance

## Cinematic experiment authorization

The `cinematic_upgrade` ledger scope caps cumulative new reservations and costs
at $0.10 within the existing $3 cumulative ceiling. The experiment permits at
most $0.01 per request, uses Luna only, and requires a validated smoke result
before a separate storyboard request. Approval IDs are single use. Unknown
outcomes retain their reservations. No live request was made during the
cinematic verification: the backend environment lacked a credential and
project permissions could not be checked. The existing $0.00151125 uncertain
reservation remains untouched. Offline comparisons use a synthetic SDK fixture.
See the [cinematic guide](../cinematic/README.md).

Implemented for offline review. V3.3, E01–E24, contract 1.0.0 and the public job API remain unchanged. Phase 8 uses the provider boundary with offline fixtures only; no public generation endpoint is implemented.

## Boundaries

`backend/app/ai/` contains the provider protocol, OpenAI Responses adapter, deterministic router, typed request/output models, pricing, quotes and a separate SQLite budget ledger. The router prefers a caller-confirmed local capability. Otherwise it requires a semantic task and justification, defaults to Luna, and selects Terra for explicitly advanced work. Sol requires a separate `allow_sol` authorization. There is no automatic model escalation.

Tasks map to existing E04, E05, E06, E08, E13, E17, E21 and E22 responsibilities. The caller supplies selected excerpts and required objective IDs; missing objective coverage or oversized context is rejected without truncation. Source material stays local. The output must account for every objective, including explicitly unresolved ones, and reference only supplied sources. This verifies structure and references, not factual accuracy or teaching effectiveness. The caller remains responsible for identifying complete objectives and selecting relevant excerpts.

The adapter uses the official OpenAI Python SDK, the Responses API, strict JSON Schema, `store=False`, a bounded output ceiling, standard service tier, and no tools. It disables SDK retries. Refusals, incomplete responses, invalid output, authentication/permission failures, unavailable models, rate limits and timeouts have separate sanitized errors. No provider request bodies or credentials are stored in the ledger.

`store=False` does not guarantee zero provider retention. Provider abuse monitoring and other applicable data controls still apply; see [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data).

## Financial controls

Standard short-context prices reviewed 2026-12-19 against [OpenAI pricing](https://developers.openai.com/api/docs/pricing?context-length=short&latest-pricing-expanded=true):

| Model | Input / 1M | Cached input / 1M | Output / 1M |
|---|---:|---:|---:|
| gpt-6-luna | $0.10 | $0.01 | $0.50 |
| gpt-6.1-terra | $1.00 | $0.05 | $5.00 |
| gpt-6.2-sol | $2.00 | $0.10 | $10.00 |

Quotes use UTF-8 bytes plus schema and 4,096 framing tokens as a conservative proxy, not an exact tokenizer. Requests are limited to 32,000 estimated input tokens and 8,192 output tokens. Output ceilings include reasoning and other non-visible tokens. Reservations assume the highest cache-write rate (2.5 times input). Reconciliation uses provider-reported input, cache reads, writes and total output; where write lifetimes are unavailable it conservatively prices writes at 2.5 times input. With lifetime details it uses 1.25 times input for 30-minute writes and 2.5 times for 12-hour writes. Costs are estimates from usage, not invoices. See [prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching) and [token counting](https://developers.openai.com/api/docs/guides/token-counting).

Prices must be reviewed again after 2027-01-18 before live use. The application fails closed after that date. Provider prices and billing rules can change sooner; review them before any authorization.

The ledger uses integer nanodollars and SQLite transactions to serialize reservations. It enforces $3 cumulative, $0.25 cumulative for live tests, and local monthly ceilings of $1 per key and $4 per project. These local ceilings cover only calls through this ledger, not other applications or keys. Each approval ID is single use and carries a maximum request cost. The quote digest binds approval to the exact model, instructions, selected content, schema and output ceiling. Reservations survive process crashes. Timeouts, cancellation and unknown usage hold the full reservation; an operator must reconcile against provider usage before settling it. Overruns freeze further reservations. No automatic budget increases or retries occur.

### Live verification incident (2026-12-19)

One separately approved GPT-6 Luna verification request was attempted. The adapter returned the sanitized `provider_error`; no structured response or usage was captured. The original adapter discarded the SDK exception details for this error path, and no execution log preserved them. The underlying cause, HTTP status, provider error type/code, SDK exception category and request ID are unknown. The request may have reached the provider, so its billed usage is also unknown.

The durable ledger holds its **$0.00151125 reservation** as `uncertain`, with no settled cost or token usage. Do not release or settle it without authoritative provider-side usage/request evidence. Reconcile against the provider project’s activity or usage records. Do not repeat the request while its outcome remains unresolved.

The diagnostic correction captures only HTTP status, allowlisted provider error type/code and SDK exception category, plus a request ID matching the provider's `req_…` form. The ledger enforces the allowlist again before persistence. It never persists exception messages, response bodies, headers, credentials or request content. An additive SQLite migration preserves existing reservation rows and adds nullable diagnostic fields; it cannot reconstruct details that the earlier attempt did not record.

The user reported purchasing $5 in credits and configuring a dedicated project and restricted key. The external $1 key limit, $4 project limit and auto-reload OFF settings could not be independently verified without account access; verify them in the provider dashboard before any live authorization. Provider limits may lag. The ledger is not tamper resistant: preserve and back up the same database, and never reset it to reclaim budget.

## Local configuration

The SDK obtains `OPENAI_API_KEY` only when an explicitly authorized live call creates the client. Supply it to the backend process through a trusted local secret manager. Never put it in source, shell history, frontend variables, logs or chat. `.env` is ignored; the application does not automatically load it. The tracked `.env.example` contains placeholders only. Avoid SDK/HTTP debug logging.

Live calls default off. `VIZELUNE_ENABLE_LIVE_AI=1` enables the service gate; a trusted caller must additionally supply a single-use `SpendAuthorization` with scope, approval ID, request ceiling and explicit Sol permission if applicable. No public route invokes this service. Do not enable it or issue a request until the developer approves the specific spend. Store the ledger at `storage/ai_budget.sqlite3` in ignored local storage and preserve it across restarts.

## Verification

All routine tests use synthetic inputs and fake providers, including a fake SDK client. No key, model-list operation or inference is required. Run from the repository root:

```sh
.venv312/bin/python -m pytest tests/ai -q
.venv312/bin/python -m pytest -q
.venv312/bin/python -m backend.app.contracts.export_schemas --check
.venv312/bin/python -m compileall -q backend experiments tests
.venv312/bin/python -m pip check
cd frontend
npm test
npm run lint
npm run build
```

Successful live inference, model discoverability, account limits and actual billed usage remain unverified. The attempted call above produced no response or usage record. A model listing would not establish inference permission. Any further paid test requires separate explicit approval under [the API checkpoint](../API_CHECKPOINT.md), after reconciling the uncertain reservation.

Before the live attempt, offline verification on Python 3.12.16 passed 232 backend tests, including 28 Phase 7 tests, and 10 frontend tests. The official SDK was exercised against an in-memory HTTP transport with a synthetic placeholder credential. ESLint, TypeScript, production build, schema drift, compilation and dependency consistency passed. The existing Starlette TestClient warning remains. The full backend run removed the API key from the child environment and enabled the existing local media tests. A later single live attempt is documented above; its actual billed usage remains unknown until provider-side reconciliation.

The backend dependency is the official `openai==2.54.0` SDK (Apache-2.0), pinned in `requirements.lock`. See the [SDK repository](https://github.com/openai/openai-python). HTTPX is retained.
