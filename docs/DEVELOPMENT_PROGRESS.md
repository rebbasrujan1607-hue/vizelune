# Development progress

## Project status

- Phase 1 — completed.
- Phase 2 — completed and approved for local development.
- Checkpoints A, B, C, D, and E — approved.
- Architecture baseline — Vizelune V3.3, Engine-First, LLM-on-Demand.
- Approved UI reference — locked at `docs/design/vizelune_explanation_video_workspace.png`.
- Approved input restrictions and file extension allowlist — locked in `shared/input_limits.json`.
- Phase 3 — completed and approved for closure.
- Phase 4 — completed and approved for closure at experimental maturity; 17 experiments executed, 15 verified and 2 partially verified. See [verification](engines/verification.md).
- Phase 5 — completed and approved for closure. See [decision guide](decision/README.md) and [evaluation](decision/evaluation.md).
- Phase 6 — completed and approved at experimental maturity. See [orchestration guide](orchestration/README.md).
- Phase 7 — offline provider infrastructure implemented for review. See [AI infrastructure](ai/README.md). Live inference requires separate authorization.
- One separately approved live Luna verification was attempted; it returned `provider_error` without usage details. Its $0.00151125 reservation remains uncertain and actual billing is unknown. No further live calls are authorized until reconciliation and separate approval.
- Phase 8 — Intelligence Core integration implemented for offline review. See [the workflow and limitations](intelligence/README.md).
- Phase 9 — local multimedia pipeline implemented and verified for supported examples. See [pipeline guide](generation/README.md) and [verification report](generation/verification.md).
- Phase 10 — quality evaluation and local optimizations implemented for review. See the [methodology](quality/README.md) and [verification report](quality/verification.md). Broader use remains limited by the risks recorded there.
- Cinematic direction upgrade — local storyboard and renderer experiments implemented for review. The XOR benchmark and cross-domain probes are reproducible in the [cinematic guide](cinematic/README.md). The subsequent [live Luna experiment](cinematic/luna.md) used three authorized requests; independent video review remains pending.
- Creative intelligence upgrade — [live authored XOR direction](cinematic/creative_intelligence.md)
  and bounded still review completed. Local corrections and decoded transition
  checks are documented there. Independent review of the final video and
  narration remains pending; no premium acceptance is claimed.

This project is approved for local development, not described as production-ready.

## Checkpoint implementation

- Checkpoint A: requirements and implementation plan approved.
- Checkpoint B: approved React interface implemented and developer-approved.
- Checkpoint C: modular FastAPI backend, SQLite persistence, local secure file storage, request management, and frontend integration implemented and reviewed.
- Checkpoint D: comprehensive verification completed; Python 3.12 restored and verified.
- Checkpoint E: final developer approval granted; Phase 2 closed.

The V3.3 24-engine registry and mandatory future paid API checkpoint are preserved. Phase 2 implements only the approved input and request-acceptance foundation: it does not generate videos or process documents.

## Phase 5 implementation

The deterministic Decision Engine is completed and approved for closure. It produces draft Phase 3 strategies and scene plans, with capability limits, planned coverage, fallback decisions and unresolved requirements. Phase 6 connects these drafts to E07; the public API remains separate.

Verification on Python 3.12.16 passed 185 backend tests (127 existing, 58 decision) and 10 frontend tests. Lint, TypeScript production build, schema drift, compilation and dependency checks passed. The existing Starlette HTTPX warning remains. The 28 reference cases and benchmark results are recorded in [Phase 5 verification](decision/evaluation.md). No paid API was used.

## Phase 6 implementation

E07 resolves a shared capability catalog, compiles prepared operational inputs, schedules real local adapters and records validated assets and execution reports. The narrated counter demonstration runs through the scheduler; additional examples exercise programming, mathematics and source assets. The public API still returns accepted jobs with generation unavailable. The developer approved Phase 6 for closure at experimental maturity: 17 engines, 18 capabilities, 204/204 backend and 10/10 frontend tests. See [orchestration verification](orchestration/README.md) for results, measured timings and limitations. No paid API was used.

## Phase 7 implementation

The optional OpenAI Responses adapter, deterministic router, typed semantic interface, conservative pricing and local transactional budget ledger are implemented. Live calls default off and require a single-use approval. The public API and UI remain unchanged. Offline verification passed 232 backend tests (28 new), 10 frontend tests, lint, build, schema, compilation and dependency checks. See [AI infrastructure and verification](ai/README.md) for limits and outstanding live checks.

The 2026-12-19 live verification attempt produced only a sanitized `provider_error`; provider status, error type/code, SDK exception category, request ID and usage were not preserved. The diagnostic correction now records bounded error metadata without messages, bodies, headers, credentials or request content. An additive ledger migration preserves the existing uncertain reservation. Provider-side evidence is still required to reconcile it.

## Phase 8 implementation

E04 now organizes source-linked concepts, explicit objectives and dependencies, with conditional local code, logic, math, relationship and narration planning. E06 produces existing typed scenes; E21 and E22 record structural review and bounded mapping corrections. E07 compilation is explicit. Offline semantic fixtures exercise the Phase 7 adapter and budget service against an in-memory SDK stand-in and temporary ledger. No real provider call or change to the uncertain reservation occurred.

Five synthetic examples produced 14 objectives and 14 scenes with all objectives structurally planned. Java syntax, bounded polynomial and explicit mind-map tasks also ran through E07 locally. The parser cannot establish factual truth, infer all implicit objectives or process arbitrary files. The public API remains unchanged; full multimedia integration is deferred. The final suite passed 271 backend tests (35 new) and 10 frontend tests; lint, TypeScript, build, schema, compilation and dependency checks passed. See [Intelligence Core](intelligence/README.md) for limitations and the existing warning.

## Phase 3 implementation

The seven contract families, bundle consistency checks, deterministic JSON Schema exports, and five synthetic cross-domain examples are implemented. The models describe future engine messages and timing without running engines, processing documents, rendering media, or changing the Phase 2 API or database. Contract version 1.0.0 is independent of architecture V3.3.

The developer approved Phase 3 closure, including all seven families, contract version 1.0.0, 14 schemas, five synthetic examples and regression results. See [contract overview](contracts/OVERVIEW.md) and [specifications](contracts/SPECIFICATIONS.md). Paid API expenditure remains zero.

Phase 3 verification on Python 3.12.16: **91 backend tests passed**, including **66 contract tests** and the existing 25 Phase 2 tests. All five synthetic bundles passed independent Draft 2020-12 validation, Pydantic round trips and bundle checks. All 14 exported schemas passed metaschema and drift checks. The frontend suite passed 10/10; ESLint, TypeScript, production build, Python compilation, dependency consistency and Git whitespace checks passed.

The existing Starlette TestClient deprecation warning remains; HTTPX is retained. The approved test-only jsonschema 4.26.0 validator and its dependencies are pinned in the development lock. No engine execution or factual validation was performed.

## Official development environment

- Official Python: 3.12.16 in `.venv312`; interpreter used for backend verification was `/opt/homebrew/bin/python3.12`.
- The existing `.venv` on Python 3.14.3 is preserved as a comparison environment and is not the official project environment.
- Python packages installed in `.venv312`: FastAPI 0.168.0, Uvicorn 0.57.0, Pydantic 2.14.4, SQLAlchemy 2.1.10, python-multipart 0.0.34, Pytest 9.2.0, HTTPX 0.29.0, Starlette 1.10.0. The full resolved environment is pinned in `requirements.lock`; `pip check` reported no broken requirements.
- Frontend verification: Node.js 26.13.1, npm 11.20.0, React/ReactDOM 19.3.1, Vite 8.4.3, TypeScript 6.0.3, Vitest 5.1.2, ESLint 10.17.0, React Testing Library 16.3.3, and jsdom 31.3.0. `frontend/package-lock.json` pins the dependency tree.

Recreate the official backend environment from the repository root with Python 3.12:

```sh
python3.12 --version
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements.lock
```

Install the frontend dependencies reproducibly with `cd frontend && npm ci`.

## Final verification results

| Check | Result |
|---|---|
| Backend Pytest, Python 3.12.16 | 25 passed, 0 failed, 0 skipped |
| Backend comparison, Python 3.14.3 | 25 passed, 0 failed, 0 skipped |
| Frontend Vitest | 10 passed, 0 failed, 0 skipped |
| ESLint | Passed |
| TypeScript validation and frontend production build | Passed |
| Python compilation (`compileall`) | Passed |
| Python dependency consistency (`pip check`) | Passed |
| Git whitespace check (`git diff --check`) | Passed |

The backend suite covers health, accepted submissions, validation boundaries, supported extension categories, attachment metadata and relationships, failure cleanup, request-body limits with and without `Content-Length`, concurrent requests, and job retrieval. Frontend tests cover rendering, counters, limits, attachment selection/removal, multipart submission, backend errors, input retention, and status retrieval.

Live verification confirmed explanation-only browser submission through Vite to FastAPI, display of the actual accepted job ID, backend-unavailable handling without losing form values, API retrieval, and retrieval after backend restart. Multi-attachment API and frontend multipart behavior were tested separately.

## Accepted verification limitations and backlog

These limits were accepted for Phase 2 closure; they are not reported as completed tests:

- Live browser-based multi-file selection and submission remain unverified; API integration and frontend multipart behavior passed separately.
- Dedicated mobile, tablet, and 1,448-pixel browser viewport verification remains pending. Available browser inspection was at approximately 895 and 1,070 pixels; responsive CSS was reviewed.
- Actual 100,000,000-byte individual and 500,000,000-byte combined uploads were not tested. A 10,000,000-byte upload passed with 256 KiB file chunks and a Python-allocation peak below 10 MB; reduced-limit boundary tests were used.
- Maximum-explanation-length performance was microbenchmarked in Node, not measured in a full browser. For one million code points, counter spot checks measured 5.73 ms for character count and 8.73 ms for word count.
- The Starlette TestClient deprecation warning recommending `httpx2` remains. HTTPX 0.29.0 is retained as approved; `httpx2` was not installed.
- File signature checks reject known mismatches and recognizable executable/archive signatures but are not malware scanning.

Live local API timing over five warm small-payload requests measured POST median 1.29 ms (maximum 20.59 ms) and GET median 1.19 ms (maximum 4.82 ms). These are local spot checks, not production performance guarantees.

## Input restrictions and files

The explanation is mandatory; attachments and instructions are optional. Text limits count Unicode code points; byte limits use decimal MB. Frontend and backend share `shared/input_limits.json`.

| Input | Limit |
|---|---:|
| Explanation | 1,000,000 code points |
| Additional instructions | 10,000 code points |
| Individual attachment | 100,000,000 bytes |
| Combined attachments | 500,000,000 bytes |
| Attachments | 0–20 |

The case-insensitive allowlist is `.pdf`, `.ppt`, `.pptx`, `.doc`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.txt`, `.md`, `.rtf`, `.csv`, `.json`, `.py`, `.java`, `.c`, `.cpp`, `.h`, `.hpp`, `.js`, `.jsx`, `.ts`, `.tsx`, `.html`, `.css`, `.sql`, `.go`, `.rs`, `.cs`, `.kt`, `.r`, `.m`, `.ipynb`, `.xml`, `.yaml`, and `.yml`. Executables, SVGs, and standalone archives are excluded. Files are accepted and stored only; extraction, OCR, rendering, execution, and AI interpretation are out of scope.

## Startup and test commands

From the repository root, start the backend:

```sh
.venv312/bin/python -m uvicorn backend.app.main:app --reload
```

In a second terminal, start the frontend:

```sh
cd frontend
npm run dev
```

Run verification:

```sh
.venv312/bin/python -m pytest -q
cd frontend
npm test
npm run lint
npm run build
```

## Approval and next phase

Phase 2 is closed for local development with developer approval. Phase 3 — Universal Scene Specifications and Engine Communication Contracts — is closed with developer approval. Phase 4 — Individual Engine Development and Experimentation — is closed with developer approval at experimental maturity. Phase 5 — Decision Engine — is closed with developer approval. Phase 6 — Tool Registry and Orchestrator — is closed at experimental maturity with developer approval. Phase 7 is closed for offline infrastructure with live inference unresolved. Phase 8 is implemented for offline review; Phase 9 awaits separate authorization. `docs/API_CHECKPOINT.md` remains mandatory before any future paid API use.

## Development process for future phases

1. Architecture approval.
2. Continuous implementation and comprehensive verification.
3. Final review and closure.

Avoid intermediate approval checkpoints for routine work within an approved scope.

## Vector motion and scene direction upgrade

Implemented for review: native 1080p/30 fps vector scenes for supported gates,
linear relationships and bounded stack traces. The original XOR and a comparable
AND lesson rendered locally; decoded marker checks passed. The formula and stack
visual probes were rendered and inspected. See the [motion verification guide](motion/README.md)
for timings, tool evaluation, test results and limits. No paid inference occurred.
Independent viewing and listening remain necessary for final quality acceptance.

## Post Test 1 generalization

Implemented source bound teaching profiles, generic scene direction, grouped
planning for independent concepts, reusable logic compositions, optional budgeted
semantic review and a cross subject quality rubric. The original XOR lesson was
rendered with Luna guidance through both the general compiler and the preserved
authored adapter. The latter is recommended for review. Local AND, linear,
stack and sequence renders passed structural checks. No Test 2 was started.

See [the audit](cinematic/generalization.md) for financial reconciliation,
reproduction and remaining limitations. Visual and spoken quality require
independent developer acceptance.

## Generalization closure verification

The normal submission path now derives grouped teaching scenes for recognized
structured gate lessons. A fresh original and a paraphrase were submitted through
the job API; the closure report records media, direction, budget and remaining
quality limits. No Test 2 workflow was started. See the
[closure report](cinematic/generalization_closure.md).

## VEIM V1.0 foundation

An isolated, untrained prototype now provides a 60-dimension catalog, typed
blueprints, a synthetic seed and reproducible structural benchmarks. The
[VEIM report](veim/README.md) records the Binary Search diagnosis, capability
gaps, hardware and training prerequisites. No paid inference or production
integration occurred; Test 2 remains paused.

## VEIM dataset and baseline experiment

Added 168 unreviewed synthetic examples, a separate challenge set, an audit of
the 49 original examples and an isolated TF-IDF/logistic regression smoke model.
The model underperforms the rules on these small holdouts and misses unsupported
capabilities. No production integration, expert review or paid inference occurred.
See [training and evaluation](veim/dataset_training_v2.md). Test 2 remains paused.

## VEIM V5 local pilot

The corrected synthetic dataset and a bounded local LoRA pilot are complete.
The adapter failed the educational generation gate: lower teacher forced loss
did not yield valid free generation. The adapter was rejected for deployment;
the sealed holdout remains unopened. See the [pilot report](veim/training_v5.md)
for comparisons, reference videos and limitations. No paid inference or
production integration occurred. Test 2 remains paused.

## VEIM pretrained benchmark and execution traces

The local Qwen benchmark validated 40/68 main blueprint drafts; its results do
not establish educational generalization. Three bounded trace demonstrations
passed decoded marker checks. Candidate training data is prepared but untrained
and lacks independent expert review. No paid requests or production integration
occurred. See [the benchmark report](veim/pretrained_v3.md). Test 2 remains paused.

## VEIM V5 recovery

The local recovery audit isolated schema and prefix sensitivity, compared
constrained choices and teaching text, and rendered two synthetic lessons.
V5 remains rejected; the opt-in graph continuity experiment is not enabled in
the application. See the [recovery report](veim/recovery.md) for evidence and
limitations. No further training or paid inference occurred. Test 2 remains paused.

## Product-first educational composition evaluation

The local job workflow now supports checked complemented-gate circuits, bounded
linear search scenes and linked affine graph demonstrations. Five synthetic jobs
were evaluated, including two transfer cases. Two capped Luna requests settled,
but neither produced a verified AI-directed final video. Educational and voice
quality still require independent review; Test 2 remains paused. See the
[product-first report](quality/product_first.md) for evidence, costs and limits.

## Creative direction reliability and quality closure

The private indexed direction path now retains sanitized rejection diagnostics
and enforces the product-first spending ceiling. One Luna-directed NOR job
completed; local development and frozen transfer results are recorded in the
[creative closure report](quality/creative_closure.md). V5 remains disabled.
Independent teaching and narration acceptance is still outstanding. Formal
Binary Search Test 2 remains paused.

## Universal visual composition

### General intelligence activation

Added a source bound local Qwen proposal path and a private, budgeted generative
direction contract for the existing universal compositor. The local path is
opt-in and uses the pinned model without training or downloads. The eight scene
boundary audit, frozen evaluation and remaining semantic limitations are recorded
in the [activation report](quality/visual_intelligence.md).

Added a bounded declarative visual language, source-linked relationship
planning, reusable component constructors and a private typed director path.
The normal job workflow uses the local planner without a grant. The
[evaluation report](quality/universal_visual.md) records the frozen tests,
scope and unresolved limitations. V5 remains disabled; no new model training
or paid inference is part of this work.
