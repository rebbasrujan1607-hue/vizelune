# Contract specifications

The Python models in `backend/app/contracts/` are authoritative. Each independently serialized contract requires `contract_version: "1.0.0"`; optional collections default to empty and optional values to null unless stated otherwise. Unknown fields are rejected. The generated schemas describe the exact fields and structural constraints.

## 1. Concept

`ConceptSpec` requires a concept ID, title, description and coverage policy. Optional domain metadata, definitions, content blocks and examples describe the knowledge. Related concepts may be reciprocal; prerequisites and dependencies form an acyclic graph. Objectives have IDs and descriptions, with optional target concepts. Importance is core, supporting or contextual.

Mathematics records notation, expression and symbol definitions as text. Programming records language, text or a source reference, purpose and optional symbol/lines. Structured tables declare typed columns and rows; Python checks each cell and row width. None of these fields are evaluated or executed.

The source catalog distinguishes primary explanation, documents, images, code, enrichment and instructions. References may locate Unicode code points in a half-open range, one-based pages/slides/lines, or an image asset. Provenance distinguishes user-provided, derived, external, generated and synthetic data; verified provenance requires evidence references. A reference is not independent proof of truth. Attachment UUIDs refer to Phase 2 metadata; checking them against a live database is a future integration responsibility.

## 2. Explanation strategy

`ExplanationStrategy` identifies concepts and objectives, methods, rationale, requirements, ordered teaching steps and coverage. Optional capability requirements, prerequisites, instructions, constraints and fallback strategy IDs describe alternatives. Steps may depend on other steps; the bundle checks IDs and cycles. Multiple methods can be combined. Animation is optional. The contract does not select a teaching strategy.

## 3. Universal scene

`SceneSpec` connects concepts, strategies and objectives to a purpose, content requirements, visual/narration/subtitle requirements, validation criteria and optional source assets. Contributions independently specify engine, capability, input references, output kind, requirement flag and dependencies. Several contributions may coexist. A contribution describes work; it does not execute it.

`SceneTiming` is content-driven: estimate, minimum, maximum and measured duration are optional integer microseconds. A measured value requires an asset reference with matching measured duration. A planned scene can leave duration unresolved. A resolved scene need not have a measured duration.

`ScenePlan` groups scenes for a job, optional ordering and constraints. Dependencies form a DAG; independent scenes and contributions need not run sequentially. Draft references must be explicitly declared with kind, ID and reason. Resolved scenes and resolved bundles cannot rely on unresolved declarations.

## 4. Engine communication

`EngineRequest` carries request/job/engine IDs, capability, trace ID, typed payload, output kind, execution constraints and optional scene, concept, asset and dependency references. Discriminated payloads cover references, mathematics, code, simulation, visuals, narration, subtitles, timelines, validation and correction. Static compatibility bindings check the engine, payload and output combination; visual capabilities also check the representation. These bindings are not a new engine registry or a routing system.

`EngineCapability` describes supported types and versions, prerequisites, limitations and resources. `EngineResponse` matches a request and engine. Pending/running responses have no completed output; success requires a typed output; failures require a matching structured error and cannot carry successful output. Error categories distinguish invalid input, unsupported capability, missing dependency, execution failure and validation failure. Retryability, attempt and limits are recorded without scheduling retries. Asset-producing and controller/reporting engines can use different output kinds.

## 5. Multimedia asset

`AssetSpec` records job and optional scene, category, provenance, format, MIME type, optional safe storage key, size, dimensions, duration, timing, validation status and dependencies. Generated assets require producer engine and request; user-provided assets require a matching source and cannot claim an engine producer. Synthetic fixtures are explicitly marked. A local storage key is an asset ID, never an absolute path or URL. Contracts do not open or serve it.

## 6. Timeline and synchronization

`TimelineSpec` references a scene plan and contains typed tracks, events, anchors, scene bounds and transitions. Event content matches the track kind. Positions are absolute microseconds or an anchor plus signed offset. Planned anchors and positions may be unresolved; resolved/measured timelines require resolvable positions. Anchor and event dependency cycles, negative positions, reversed intervals and events outside known scene bounds are rejected. Independent tracks may overlap. Measured timelines require measurement asset references.

Canonical intervals are half-open `[start_us, end_us)`; duration is their difference. Positions and durations use integers within the JavaScript safe range. For frame rates such as 30000/1001, use the exact rational rate; for audio use the integer sample rate. The helpers `units_to_us` and `us_to_units` use rational arithmetic. For a point, nearest rounds ties to even. When converting an interval that must cover the original, floor the start and ceil the end. Convert absolute boundaries rather than repeatedly rounding durations, which would accumulate drift. Quantization can make a very short interval empty; callers must handle that explicitly. No synchronization algorithm is implemented.

## 7. Validation and correction

`ValidationRequest` identifies a target, category, matching criteria, trace and optional supporting evidence or constraints. Categories cover factual, mathematical, programming, simulation, coverage, source, narration, subtitle, visual, timing and composition checks.

`ValidationResult` records passed, failed, not evaluated, inconclusive or not applicable, evidence, issues and limitations. A pass requires evidence and no issues; a failure requires issues; not evaluated and not applicable require a reason. Issues carry severity, affected targets and optional recommendations.

`CorrectionRequest` targets actual issues, records a requested change, bounded attempt and previous request where applicable. `CorrectionResult` may be requested, applied, rejected, failed, unresolved or resolved. Resolved requires a passing follow-up validation for the same target and issue category, linked to the correction. An applied change alone does not resolve an issue. No evaluator or correction algorithm runs.

## Bundle checks

`validate_bundle` returns deterministic diagnostics for missing or duplicate references, ownership mismatches, prohibited cycles, invalid capabilities, mismatched engine outputs, invalid asset producers, timing references and correction history. It does not mutate the bundle. Source authenticity, actual media contents, external attachment ownership and factual or educational correctness require future verification. JSON Schema cannot express all these cross-record checks; use Python validation as well.
