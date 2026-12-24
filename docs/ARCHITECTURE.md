# Approved architecture baseline: V3.3

Phase 1, Phase 2 and Phase 3 are complete. Phase 2 is approved for local development and its Checkpoints A–E are approved. Phase 3 contracts are approved for closure. The approved UI reference and Phase 2 input restrictions are locked. This foundation is not production-ready and does not implement video generation.

## Product boundaries

- Mandatory pasted AI-generated explanation; optional PDFs, PPTs, notes, source code, diagrams and user instructions. No document-only generation mode.
- Conditional web research for knowledge gaps and verification, not general chatbot functionality.
- Existing photographic imagery comes exclusively from user-provided material; original programmatic diagrams and animations are permitted.
- Autonomous scene-level decisions, animation only when helpful, accurate supported simulations and code explanations, mind maps, professional narration and subtitles, synchronization, validation and complete video coverage without arbitrary duration restrictions.
- Cross-domain product. Java and Digital Electronics are technical experiments, not subject restrictions.
- No unapproved quizzes, avatars, standalone tools or general-purpose chat.

## Engine registry

| ID | Logical engine/controller | Candidate tools | Direct GPT assistance |
|---|---|---|---|
| E01 | Hybrid Input | React, TypeScript, FastAPI | No |
| E02 | Multimodal Processing | markdown-it-py, pypdf, python-pptx, Pillow, Tesseract | No |
| E03 | Knowledge Management | SQLite, SQLAlchemy | No |
| E04 | Intelligence Core | Python, Pydantic, model adapter | Primary for complex semantics |
| E05 | Knowledge Enrichment | Search API, HTTPX, Trafilatura | Conditional |
| E06 | AI Director | Custom scene planner | Conditional |
| E07 | Tool Orchestrator | Python registry and workflow controller | No |
| E08 | Code Intelligence | Tree-sitter, language-specific parsers | Conditional |
| E09 | Code Execution & Trace | Trusted fixtures initially, isolated runtimes later | No |
| E10 | Functional Simulation | Domain adapters | No |
| E11 | Mathematical Reasoning | SymPy, NumPy, SciPy | No |
| E12 | Advanced Animation | Remotion, SVG, Manim | No |
| E13 | Mind Map Generation | Graphviz, ELK.js | Conditional |
| E14 | Diagram & Graph Generation | SVG, D3.js, Matplotlib | No |
| E15 | Source Asset Processing | Pillow, pypdfium2, OpenCV | No |
| E16 | On-Screen Content | React, Shiki, KaTeX | No |
| E17 | Voiceover | Azure Speech / Kokoro, narration model | Primary for advanced script generation only |
| E18 | Subtitles | Timestamps, WhisperX as needed | No |
| E19 | Composition | Remotion, FFmpeg | No |
| E20 | Synchronization | Custom timeline | No |
| E21 | Quality Validation | Deterministic tests, Pydantic | Conditional |
| E22 | Correction Controller | Bounded Python workflow | Conditional |
| E23 | Rendering | Remotion, Chromium, FFmpeg | No |
| E24 | Delivery | FastAPI, local storage, HTML5 | No |

These are logical modules, not separate services. Dependency distribution: 2 primary language-model-assisted, 6 conditional, 16 without direct GPT dependency. Model IDs and quality must be confirmed at integration; no model is inherently guaranteed accurate.

## Phase 2 application foundation

Phase 2 implements the approved Hybrid Input Option A as a React/TypeScript workspace and modular FastAPI application. The user must paste a structured explanation; instructions and supporting files are optional. The frontend provides immediate validation and sends multipart requests through the Vite development proxy. FastAPI independently validates all request fields and attachments.

The backend is a local-only modular monolith. SQLAlchemy persists `generation_jobs` and their one-to-many `attachments` in SQLite. Job status starts as `accepted`; the API returns actual persisted job details. User files are written in bounded chunks to unique, job-specific directories under local storage. Files are validated by extension and applicable leading signatures; text formats must be UTF-8 without NUL bytes and common binary/archive prefixes are rejected. DOCX/PPTX package internals, document structure, and malware are not inspected. Uploads are never executed, extracted, parsed, served, or processed by an AI system in this phase.

The shared source of truth is `shared/input_limits.json`; the Python backend and React client load this same configuration, including the extension allowlist. The centralized limits and matching validation are:

| Input | Limit |
|---|---:|
| Individual attachment | 100,000,000 bytes |
| Combined attachments | 500,000,000 bytes |
| Attachment count | 20 |
| Explanation | 1,000,000 Unicode code points |
| Instructions | 10,000 Unicode code points |

The request receive limit is calculated separately as the maximum combined attachment bytes, four UTF-8 bytes per permitted text code point, and 1,000,000 bytes of multipart overhead. This leaves the full approved 500,000,000-byte attachment allowance available. A receive-side ASGI middleware counts actual body chunks and also uses `Content-Length` for early rejection when present.

These application operations use conventional programming logic. There is no Intelligence Core, model router, external model call, document extraction engine, code execution, video rendering, or paid service in Phase 2. The 24-engine registry above remains the approved future logical architecture; its other engines are not implemented by this foundation.

Phase 2 verification and accepted follow-up limitations are recorded in `docs/DEVELOPMENT_PROGRESS.md`. Paid API expenditure is zero.

## Phase 3 interchange contracts

The seven specification families are local, versioned Pydantic models under `backend/app/contracts/`. They describe concepts, teaching strategies, scenes, engine messages, assets, timelines, and validation/correction records. A separate bundle validator checks references and lifecycle relationships. JSON Schema exports under `shared/schemas/v1/` describe structure; Python checks enforce relationships and other invariants. See [contract overview](contracts/OVERVIEW.md).

Engine capability bindings describe permitted message types for the existing E01–E24 identities. They do not discover, select, schedule or execute engines. The Universal Scene Specification can describe multiple contributions. No Phase 3 contract is attached to the Phase 2 job API or database.

## Phase 4 experimental engines

Phase 4 is completed and approved at experimental maturity. Its verification and limitations are recorded in [the closure report](engines/verification.md).

The local experiments in `backend/app/engines/` implement selected E02–E23 capabilities using the existing 1.0.0 interchange models. Phase 4 invoked them explicitly from developer code. Supplementary inputs carry manually specified details that the broad Phase 3 payloads do not yet express. Phase 6 adds local orchestration; the public API remains separate. The E01–E24 registry and V3.3 architecture remain unchanged.

The [experiment guide](engines/README.md) records supported capabilities, boundaries and timing rules. Experimental local rendering does not activate video generation for accepted jobs.

## Phase 5 decision planning

Phase 5 is completed and approved. The [Decision Engine](decision/README.md) provides ten internal responsibilities for deterministic classification, scoring, capability matching, coverage, ordering, planning and validation. It consumes structured knowledge and returns a draft Phase 3 bundle with explicit unresolved requirements. Phase 6 allows it to consume a reproducible runtime capability snapshot; the reference snapshot remains available for Phase 5 evaluation. The planner does not execute engines or change the public API.

## Phase 6 tool orchestration

E07 connects the deterministic planner to allowlisted Phase 4 adapters. The [orchestration guide](orchestration/README.md) describes capability resolution, compilation, bounded local execution, asset publication, validation and recovery. The capability catalog is shared with the Phase 5 policy loader. The existing E01–E24 registry and contract version 1.0.0 remain unchanged. Execution requires explicitly supplied operational inputs; semantic interpretation and public generation remain outside this boundary. Phase 6 is completed and approved at experimental maturity. Phase 7 adds the optional provider boundary described below.

## Model routing

Tier 0 (default): own algorithms and specialist tools. Tier 1: optional free models. Tier 2: Luna for semantic assistance. Tier 3: Terra for advanced work. Tier 4: Sol only with explicit authorization. Tiers are alternatives, not mandatory stages. Phase 7 adds an optional backend provider and budget ledger; live calls default off and require a single-use spending authorization. See [AI infrastructure](ai/README.md).

## Phase 8 Intelligence Core

E04 now organizes primary text and selectively linked supporting text into traceable concepts and objectives. E06 plans strategies and typed scenes; E08, E10, E11, E13 and E17 contribute only where supported. E21 and E22 record structural review and bounded source mapping corrections. E07 compilation remains explicit. Conditional semantic tasks use Phase 7 routing and offline fixtures only; live inference is not authorized. See [Intelligence Core](intelligence/README.md) for boundaries and verification. Public API, UI, database schema and the 24-engine registry remain unchanged.

## Phase 10 quality evidence

The existing E07 execution graph now feeds a quality audit before delivery. It compares source ranges with executed render manifests, narration scripts and captions; it checks bounded domain results independently. This evidence is persisted with the job alongside stage timing. It does not verify spoken meaning or factual accuracy.

E17 exposes local model-predicted token timing to E18 when complete and monotonic. E18 falls back to proportional timing otherwise. Static E13/E14 results use a bounded Pillow panel in E23's FFmpeg path, avoiding a browser bundle per scene. The existing Remotion adapter remains available for authored animation experiments. No engine IDs, public contracts, UI design or provider permissions change.

See [quality evaluation](quality/README.md) for evidence boundaries and operational limits.

## Universal visual composition

The existing E04/E06 path can derive a bounded semantic world from explicit
source relationships. E12 compiles versioned declarative objects and actions
into the existing cinematic tracks; E07 and E21 retain their execution and
audit roles. Specialized verified adapters take priority. The optional private
director can choose validated spatial compositions; live use requires the
existing exact-source grant and budget controls. The source extractor does not
establish factual truth, and no new verified knowledge service is provided.
See the [vertical slice and evaluation](quality/universal_visual.md).

The optional local visual planner extends E04/E06 with bounded, source-linked
object and action proposals. E12 compiles them into the existing universal
storyboard; E07 and the existing rendering and validation paths remain in use.
Specialized checked adapters retain priority. Geometry validation is separate
from educational or scientific verification. See the
[activation audit](quality/visual_intelligence.md) for controls and limitations.

## Deployment

Local-first modular monolith with a bounded in-process generation worker. React/TypeScript/Vite, Python/FastAPI, SQLite, local storage and programmatic rendering. Keep provider credentials and user assets out of Git. Do not run arbitrary untrusted code until adequate sandboxing is implemented.

## Production workflow

Input → parse → scope and knowledge checks → conditional retrieval/research → teaching strategy → scene specification → selected engines → technical validation → narration/timing → visuals/subtitles → composition → validation/correction → rendering/delivery. All engines must expose supported capabilities and report unsupported operations instead of fabricating results.

## Phase 9 local execution

The job API queues a single local worker. E01–E04 intake and planning retain source relationships; E06 and the Decision Engine produce a capability-aware plan. E07 schedules only the selected allowlisted adapters, including local voice, visual content, timelines, scene rendering and structural validation. E24 assembles validated scenes into a private MP4. Persisted output records track progress, coverage and diagnostics. See the [pipeline guide](generation/README.md) for supported inputs and operational limits.

E05 enrichment and paid inference are not invoked. The Phase 7 budget ledger and Phase 8 semantic boundary remain separate. Local rendering and structural checks do not establish factual or educational correctness. V3.3, E01–E24 and contract version 1.0.0 remain the architecture baseline.

## Vector scene direction

The local director selects typed motion plans for checked Boolean gates, affine
lines and bounded stack traces. E07 passes these plans to E23; E12 also supports
the same vector renderer. Existing rendering paths remain available. The
[motion guide](motion/README.md) documents tool evaluation, synchronization,
validation boundaries, benchmarks and reproducible examples. No provider calls
are required for these paths.

## Cinematic direction

E04/E06 produce source-bound declarative storyboards for supported motion plans.
E07 passes the same validated geometry and state to E23, and E12 accepts it for
animation tasks. Vector rendering is the default; a trusted, optional Manim
worker consumes data only. Internal creative advice can select emphasis and
framing within local constraints. It cannot change source or logical state.
See the [cinematic guide](cinematic/README.md) for evaluation and limits.

The [creative intelligence experiment](cinematic/creative_intelligence.md)
adds a source-bound, typed scene direction path for the supported Boolean
lesson. It regroups consecutive source concepts and compiles to the existing
E12 storyboard and E07 task graph. Local validation controls topology, signal
values, geometry and timing; the public API and default local path are unchanged.

## Post Test 1 generalization

E04 exposes evidence based learning profiles. E06 can use source bound generic
direction or verified domain adapters; E12 compiles their typed primitives and
E07 retains execution ownership. Optional Luna direction and semantic review
use the existing authorization and ledger boundary. Review suggestions cannot
override deterministic state. See [the audit and verification guide](cinematic/generalization.md)
for the distinction between generalized compositions and the preserved authored
replay, costs and limitations.

The normal job path also groups recognized structured gate source passages into
teaching scenes, preserving source order and checked objective coverage. E06 selects
the gate adapter from the content; E12 evaluates its typed objects and logical
states. An optional operator grant can apply Luna direction to this same path.
See [closure verification](cinematic/generalization_closure.md) for the scope,
financial controls and evidence. Other inputs retain the existing compiler.

## Experimental VEIM foundation

[VEIM V1.0](veim/README.md) proposes evidence-linked educational blueprints and
an offline evaluation framework. It is isolated from production generation;
E04/E06/E21 integration remains a future reviewed boundary. E07 and E01–E24
retain their existing responsibilities.

The [dataset and smoke training experiment](veim/dataset_training_v2.md) adds
an isolated CPU classifier and unreviewed expansion. Its predictions cannot
authorize execution or replace deterministic checks; no application loader exists.

The [V5 local LoRA pilot](veim/training_v5.md) uses a separate research target
and frozen synthetic annotations. Its adapter is not loaded by E04, E06, E07
or E21. Trusted operations still supply all rendered state; the experimental
bridge can refuse a plan. No model output authorizes execution.

The [pretrained benchmark](veim/pretrained_v3.md) adds a local MLX evaluation
and bounded trace evidence adapters at the E08/E09/E12/E20/E21/E22 boundaries.
These are experimental and are not registered with the production executor.
Model drafts require source validation and review; they cannot authorize tasks.

## Product-first teaching composition

The normal E04/E06 plan can select checked gate circuits, bounded array search
traces and source-linked affine graph continuations. E12 renders their typed
objects; E07 owns execution. E21 records source, script, scene and timing evidence
separately from semantic and subjective review. Optional operator direction uses
the existing exact-source grant and ledger; it cannot override verified states.
The implementation remains V3.3 with E01–E24. See the
[evaluation](quality/product_first.md) for limits and live-request outcomes.

The [creative closure evaluation](quality/creative_closure.md) adds an optional
indexed direction contract at the same private authorization boundary. E06
expands only catalog selections; E12 and E21 retain responsibility for trusted
geometry and validation. Source-bound composition and named signal indicators
also work without a model. No public paid route or new engine is introduced.

## V4.0 feasibility

The [V4 feasibility design](architecture/V4_FEASIBILITY.md) documents an isolated
offline tool boundary, research and security proposals, and trusted renderer
comparisons. It does not replace the V3.3 workflow or authorize live research,
untrusted code execution or paid inference.

The [V4 agent foundation](architecture/V4_AGENT_FOUNDATION.md) adds an opt-in
local tool loop. Its development diagnostic stalled; autonomous composition and
frozen cross-domain acceptance remain unverified.
