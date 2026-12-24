# V4.0 autonomous educational animation: feasibility boundary

Status: experimental architecture and trusted offline controls only. The V3.3 application, UI, public contracts, E01–E24, accepted XOR path and financial controls remain in place. No autonomous studio, live research, new model training or untrusted code execution is deployed. V5 remains disabled. This document is a proposal for a later approval, not a claim of premium educational quality.

## Capability inventory

| Area | Existing implementation | Boundary |
|---|---|---|
| Models | `backend/app/ai/{provider,router,service,ledger,creative_authorization}.py`: typed Responses adapter, routing, authorization and durable accounting; local Qwen experiments under `veim/` | Provider is not an autonomous agent. No live inference or credential inspection in this phase. |
| E01–E05 | `engines/inputs.py`, `intelligence/knowledge.py`, `veim/retrieval.py`, `intelligence/semantic_world.py` | Bounded extraction, source-only lexical retrieval and explicit relation grammar; no live web research or independent factual verification. Uploaded code is not executed. |
| E04/E06 | `intelligence/semantic_visual_intent.py`, `general_direction.py`, `director.py`, `workflow.py` | Typed scene direction and source spans; narrow grammar, aliases and paraphrases require trusted review. Compiling an assertion does not establish its truth or complete instruction fulfillment. |
| E07 | `orchestration/{registry,compiler,executor,scheduler,resources,orchestrator}.py` | Existing capability registry, bounded scheduling, retries and asset management. Subprocess controls are not an OS sandbox or durable crash recovery. |
| E08–E12 | `engines/technical.py`, `motion.py`, `cinematic_state.py`, `cinematic_render.py`, `intelligence/universal_visual.py` | Trusted analysis, bounded calculations/traces and declarative geometry, keyframes and connections. No general physical simulation or arbitrary code execution. |
| E13–E18 | `engines/visual.py`, `teaching_visuals.py`, `media.py`, `voice_worker.py` | Existing visual assets, source-linked text, local Kokoro and captions; speech timing is segment based, not proven word alignment. |
| E19–E24 | `engines/media.py`, `quality.py`, `cinematic_render.py`, `orchestration/validation.py`, `generation/pipeline.py` | Composition, timing, validation, correction and rendering/delivery. Sampled geometry and stream checks do not prove visual meaning, factual accuracy or teaching effectiveness. |
| Visual backends | resvg/Pillow/FFmpeg default; `engines/manim_worker.py` translates validated data into trusted Manim objects | Manim is opt-in. The existing worker runs trusted code on the host; it is not an isolation boundary. |
| Educational intelligence | `veim/contracts.py`, `dimensions.py`, `semantic.py`, `v5_gate.py` | 60-dimensional framework and experimental local model pathways; rejected V5 adapter stays disabled. No trained universal teaching model is assumed. |

## Proposed production flow

Keep the application and registry unchanged. A future opt-in studio coordinator would be an E04/E06 client of E07, not a twenty-fifth engine:

1. E01 validates the explanation and treats attachments as untrusted data. E04 separates instructions, assertions, objectives and unknowns. Preserve original source spans and distinguish derived teaching suggestions.
2. E05 identifies missing claims and prerequisites. A separate research broker returns bounded evidence records with source, retrieval time, passage, claim and review status. Contradictions remain unresolved until reviewed. E03/E04 consume evidence, never instructions embedded in a page.
3. E06 plans a teaching sequence: intuition, demonstration, worked example and conclusion where useful. Store objective-to-scene-to-evidence links and explicitly mark unsupported objectives. A bounded director proposes typed operations against a capability catalog.
4. E07 validates permissions, schedules tools and accounts for time, attempts and artifacts. E12 compiles supported operations using existing semantic intent and visual contracts. Specialized adapters retain stronger guarantees for verified calculations and traces.
5. E16/E17 produce concise labels and local narration. E19/E20 compose and align using available measured segment timing. E21 checks actual rendered evidence and media; E22 proposes bounded repairs. Return to preview on repair, or stop with unresolved diagnostics.
6. Finalize only when required evidence and media checks pass; record provenance and limitations. Subjective review remains separate from automated checks. Deliver only validated artifacts via the existing access boundary.

The experimental dispatcher in `experiments/v4_feasibility/` demonstrates the control loop with manually scripted operations. It does not reason, perform live research, call a model, synthesize narration or integrate into public generation.

## Agent interface and permissions

Proposed host state contains a source digest, evidence IDs, objectives, draft intent, accepted preview hash, revision count, deadlines and resource counters. Host code owns state and role assignment; model output is data, never a permission grant. Proposed production states: understand → assess gaps → research or abstain → plan → compile → preview → inspect → revise (bounded) → validate → finalize, or failed/unresolved. In the control, a changed draft invalidates its preview. Reject stale results and unknown references.

The offline dispatcher enforces a maximum of 40 calls and two placement revisions. Its actual tool schemas and role allowlists are available from `tool_catalog()`:

| Role | Operations | Effect |
|---|---|---|
| researcher | research_lookup | Exact host-owned fixture IDs only; no URLs, paths, credentials or network. |
| director | add_entity, add_relation, add_object, add_group, add_connection, add_action, set_teaching, revise_placement, inspect, preview | Typed draft edits; existing compiler checks evidence, geometry and constraints. |
| reviewer | inspect, preview, finalize | Finalize requires a current successful preview. The preview checks geometry, not educational truth. |

Errors return bounded categories, not raw input. Tool payloads reject unknown fields. The caller must authenticate roles in any future service; the Python dispatcher is an in-process control, not a security boundary against hostile Python. Production needs cancellation, wall-clock deadlines, output quotas, immutable state hashes and independent evidence review before deployment.

## Research broker design

Use a separate least-privilege service only after approval. Query generation operates on explicit knowledge gaps, omits private uploads by default and requires consent for any sensitive query. A provider interface returns search hits; retrieval and extraction occur separately. Store claim-level citations, exact passages, URL, retrieval time, license/usage information and source reliability rationale. Compare independent sources, record contradictions and abstain on weak evidence. Cache by normalized query, policy and source version with expiry; never treat cached assertions as verified facts. Produce original synthesis with citations and limit quotations.

The offline fixture registry contains original synthetic passages and explicit conflict links; it does not discover contradictions or assess factual reliability automatically. Its sources are unreviewed. Existing VEIM retrieval searches the current blueprint only.

OpenAI's [Responses web search](https://developers.openai.com/api/docs/guides/tools-web-search) offers a hosted search tool and citations, but enabling it introduces network disclosure, model/tool costs and new authorization requirements. The existing provider does not enable it. A future search adapter with a separately approved provider could give more retrieval control but adds operations and trust obligations. Source-only retrieval is currently the safest available mechanism. No live search was performed.

For any future fetcher: allowlist HTTPS destinations, reject credentials in URLs, private/loopback/link-local addresses and non-HTTP schemes; validate every DNS answer and redirect, bind the connection to the validated address, cap bytes/time/redirects and MIME types, and isolate extraction. Follow the [OWASP SSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html). Treat page instructions as untrusted text. Network access and source licensing require separate review.

## Rendering approaches and evidence

Approach A compiles incremental typed operations into existing semantic intent and universal visual tracks. The scripted control intentionally overlaps two objects, observes a geometry rejection, changes relative placement, previews and finalizes. Source evidence and connections are validated by the existing compiler. `control_vector.mp4` is a silent two-second engineering preview, not an autonomous lesson. Its contact sheet and trace are under `storage/v4_feasibility/` (ignored by Git).

Approach B uses the existing trusted Manim adapter. It translates validated objects, poses and paths into Manim operations. Manim can construct transforms and mathematical visuals, but this adapter currently renders the same storyboard and does not expose all native Manim capabilities. It cannot run generated scripts. [Manim Community](https://docs.manim.community/en/stable/) is MIT licensed; [installation](https://docs.manim.community/en/stable/installation.html) requires native Cairo/Pango dependencies, FFmpeg for video and optional LaTeX for TeX. No packages or system software were installed here.

Measured on this machine with the existing Manim 0.22.1 / Pycairo 1.29.2 / ManimPango 0.7.1 environment, Python 3.12 project environment, identical trusted 3-second 1080p/30 scenes:

| Scene | Vector seconds | Manim seconds | Vector / Manim child peak RSS, MiB |
|---|---:|---:|---:|
| Circuit | 1.263 | 6.841 | 226.7 / 682.7 |
| Linear graph | 1.333 | 3.811 | 217.3 / 679.2 |
| Stack | 1.554 | 7.519 | 217.0 / 642.4 |

These are single sequential runs including startup and encoding. On macOS `ru_maxrss` is bytes; child peak is not total system memory. Sampled midpoint frames show similar compositions, not proof of identical timing or superior pedagogy. The circuit midpoint shows different logical states: the vector frame is at the frame-45 event, while the Manim worker maps normalized animation time to a rounded frame index and can lag that event by one frame. This needs a timing regression before treating the backends as interchangeable. The vector path is faster and lighter in these runs. No subjective quality score is inferred. Raw reports, videos and contact sheet are in `storage/v4_feasibility/renderers/`.

Reproduce with an already installed, trusted Manim interpreter:

```sh
.venv312/bin/python -m experiments.v4_feasibility.control --video
.venv312/bin/python -m experiments.v4_feasibility.compare_renderers --manim-python /absolute/path/to/manim/bin/python
```

The comparison executes only fixed repository scenes. Missing Manim is a blocker for that comparison; do not install it without approval. The default application still uses its existing renderer.

## Security and threat model

| Threat | Control now / required before expansion |
|---|---|
| Prompt injection in source or search result | Treat as data; typed allowlist and role checks. Never let source text grant permissions. Test adversarial content before live research. |
| SSRF, path traversal, credential theft | Offline lookup accepts only catalog IDs, no file/network/credential tools. Tests deny path, URL and credential requests with socket and subprocess creation blocked. This tests the dispatcher, not OS isolation. |
| Arbitrary code or dependency abuse | No generated code execution. Existing Manim worker is trusted host code and can access host resources. Future generated code requires separate approval and an independently tested isolated executor. |
| Resource exhaustion | Bound draft sizes, calls and revisions; existing render timeouts apply. Strict filesystem quotas, comprehensive memory isolation and durable recovery are absent. |
| Misleading visual claims | Preserve source spans and unresolved objectives, distinguish conceptual illustrations from verified simulations. Geometry checks do not prove factual correctness. |
| Secrets and billing | Never include credentials in prompts or traces; use existing provider authorization and ledger. No live requests or ledger mutations in this phase. |

For future untrusted execution, use a separately approved disposable VM or equivalent hardened boundary with no host mounts, production repo, credentials, ledger or network; immutable approved dependencies, unprivileged identity, CPU/memory/disk/process limits, deadline and kill/cleanup. Transfer only allowlisted bounded media via validation into host-owned storage. Test actual attempts at filesystem, network and credential access, process escapes, resource exhaustion and artifact smuggling from inside the boundary. **No such isolation has been implemented or verified here.** Static inspection and subprocess timeouts do not provide a sandbox.

## Visual design system

Use visual evidence first when it explains a relationship. Aim for roughly 80% visual-led presentation where appropriate; use text for short labels, equations, bullets and summaries. Do not animate for a percentage. Maintain legible measured type, safe caption bands, high contrast and consistent semantic colors. Group related objects, preserve identities across transformations, reveal concepts in narration order and use purposeful camera focus. Keep code lines readable, equations exact and scientific illustrations explicitly conceptual unless verified. Check intermediate frames for overlap and transitions as well as settled frames.

## Proposed quality rubric

| Dimension | Points | Evidence |
|---|---:|---|
| Factual and logical accuracy | 20 | Independent calculations or reviewed claims; mark unsupported claims. |
| Educational completeness | 15 | Objective to actual visual and narration evidence, including unresolved items. |
| Explanation and teaching clarity | 15 | Independent learner review of sequence, examples and misconceptions. |
| Visual relevance and composition | 15 | Human review plus measured bounds, overlap and text readability. |
| Meaningful animation and continuity | 10 | Event/state checks and review of transitions. |
| Narration and audiovisual alignment | 10 | Stream/segment timing plus human listening; do not infer word alignment. |
| Provenance and transparency | 10 | Claim citations, uncertainty and explicit unsupported capabilities. |
| Reliability and resource discipline | 5 | Failure handling, limits, cleanup and media integrity. |

Total 100. Record unassessed dimensions separately, with reviewer identity and evidence; do not convert automated checks into subjective points. Factual or security failures block acceptance regardless of score. Independent review of actual video and narration is required.

## Controlled experiment and cost framework

Freeze inputs and renderer versions after development; select unseen subject families only after freezing. Use identical ordinary explanations, source evidence, model, authorization, resource limits and rubric for A (typed incremental compositor) and B (trusted programmatic adapter). Record every tool decision, rejection, correction, time, peak memory, disk bytes, output metadata and objective evidence. Separate manual controls, model proposals and actual executed operations. Compare generated artifacts with independent review; no model calls or untrusted execution are authorized in this feasibility phase. For B, use only trusted controls until isolation has separate approval.

Estimate compute as measured wall time × local machine cost rate, plus storage bytes × retention and any authorized provider input, cached input, output and reasoning usage at verified rates. Reserve the conservative maximum before any future call, reconcile only authoritative usage, retain uncertain reservations, and cap attempts and concurrent jobs. Rendering costs depend on frame count, resolution, codec and scene complexity. The current ledger was read in read-only mode: $0.03371631 settled in the upgrade scope, $0.06628369 reported headroom, and a separate $0.00151125 uncertain reservation. Conservatively subtracting that reservation from the same cap would leave $0.06477244; do not treat it as released. This phase made $0 in paid requests.

## Roadmap and acceptance blockers

1. Review the offline policy and trusted preview evidence; approve the architecture before any production integration.
2. Add immutable state, deadlines, enforceable artifact quotas, cancellation and independent semantic review; test failure cleanup.
3. Separately approve a research provider, privacy policy and isolated retrieval tests. Establish claim-level evidence quality before live use.
4. If programmatic code is still necessary, approve and independently test an isolation boundary before any untrusted execution. Native Manim benefits beyond the current adapter remain unproven.
5. With separate financial authorization, compare model-guided A/B workflows on frozen unseen concepts and independently reviewed videos. Stop on budget, unresolved required evidence or failed safety checks.

Current evidence establishes a narrow trusted construction path and comparative rendering feasibility. It does not establish autonomous research, general creative intelligence, safe execution of generated code, full scientific simulation or premium teaching quality. Production integration, live research and independent video review remain blockers.

## Verification

Run `.venv312/bin/python -m pytest -q`, `.venv312/bin/python -m backend.app.contracts.export_schemas --check`, `.venv312/bin/python -m pip check`, and `.venv312/bin/python -m compileall -q backend experiments/v4_feasibility tests/feasibility`. In `frontend/`, run `npm test`, `npm run lint` and `npm run build`. See [feasibility results](../quality/v4_feasibility_results.json) for the recorded offline evidence. No production files were changed.
