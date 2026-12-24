# V4 Phase 2: bounded agent foundation

**Acceptance: not met.** The local Qwen development diagnostic did not construct or finalize a scene. No frozen cross-domain inputs were selected or run. This is an experimental tool runtime, not a deployed autonomous studio. V3.3, E01–E24, the public UI and contracts, V5 disablement and the financial ledger remain intact.

## Runtime and boundaries

The host in `experiments/v4_feasibility/runtime.py` stores each draft version as immutable serialized data. It allocates IDs, resolves exact source passages, validates typed arguments, tracks calls and revisions, invalidates previews on edits, and checks the current preview before accepting a finalization request. The model cannot select file paths, roles, commands, review attestations or external tools. Only host-created artifact directories are used. A cancelled or expired session rejects further calls. This is a trusted in-process dispatcher, not an OS sandbox.

The existing semantic compiler checks source entailment using its narrow explicit grammar. There is no model-authorized alias, paraphrase or relationship review. Narration copies selected exact source passages; objective links are checked for all passages, and a visual relationship, connection and motion are required. The host uses the E07 adapter for E21 coverage and preview checks. E22 correction records remain applied until a subsequent successful validation. These checks do not establish factual truth or teaching effectiveness. Unsupported paraphrases and relationships remain unresolved without separately trusted evidence.

| Tool | Arguments / effect |
|---|---|
| inspect | `section: source, capabilities, scene`; read only |
| entity | `passage, term, kind, role`; exact source term, host assigns ID |
| relation | `source, target, kind, passages`; entity references |
| object | `entity, shape, placement`; choose supported zone or relative placement |
| group | `members`; existing object IDs |
| connection | `relation, source, target, directed`; binds objects to a relationship |
| action | `target, kind, start, end` plus required move/scale/transform parameters |
| objective | `description, passages, objects, requires_motion` |
| narration | `passages`; host copies exact passages in source order |
| place / remove | `object_id, placement` or `id`; bounded edits, no cascading deletion |
| preview / finalize | Empty arguments; host compiles and checks preview before finalization |

The current model-facing protocol returns one JSON `{tool,args}` per turn. The host attaches the version of the snapshot sent for that turn; stale responses fail. Earlier diagnostic used a model-supplied integer version, which proved fragile. Invalid envelopes and tool arguments are rejected, not repaired into educational intent. Errors include bounded hints. Each successful mutation invalidates the previous preview. Tool schemas are defined in code; supported shapes/actions are also exposed by the existing catalog.

The runner allows 32 turns, 320 generated tokens per turn, 600 seconds, 40 tool attempts and two placement/removal revisions. After the diagnostic, a five-turn no-change stop was added. The MLX worker uses the pinned local model with remote code disabled and offline flags; existing memory, swap and 12 GiB disk guards apply. The host owns the deadline and terminates the worker on cancellation. Final preview rendering runs in a separate trusted process with a bounded timeout and cleanup. Offline flags are not an OS network sandbox. No model-generated code, research tool, paid provider or production route is exposed.

## Actual development diagnostic

The pinned Qwen3-4B-Instruct-2507 4-bit revision was loaded through MLX 0.33.0 on the host GPU. The sandbox could not access Metal, so the authorized local diagnostic used host GPU access. No downloads, training or paid requests occurred.

The operator stopped the stalled run while invocation 30 was in flight. The 29 recorded responses contain 852 generated tokens and 19,315 prompt tokens; usage for the interrupted invocation is unknown. Recorded generation time totals 128.168 seconds, excluding loading and the interrupted invocation. Peak sampled MLX allocation was 2,941,538,428 bytes and process peak RSS 1,648,721,920 bytes. Minimum sampled system free-memory percentage was 36%; sampled swapout growth was zero.

- 14 accepted calls were source inspections, with no scene mutations.
- 15 responses failed the version envelope: seven attempted an entity and eight an inspection. The entity proposals used `text` rather than the required `term`.
- No preview, model-selected placement, correction, finalization or model video occurred. The model did not demonstrate educational reasoning or creative composition.

The failure is a combination of tool-interface friction and model stagnation. The transcript establishes neither a general reasoning limitation nor successful creative ability. The post-diagnostic host version binding and stall guard are tested mechanically, but have **not** been evaluated with Qwen. Further inference is stopped at the requested boundary. The full original prompt, raw outputs, feedback and metrics are in the [development transcript](../quality/v4_agent_development_transcript.json).

## Controls and timing

Scripted host tests separately prove overlap rejection, a bounded placement correction, successful preview and finalization, stale version rejection and cancellation. The [host control preview](../../storage/v4_agent/host_control/preview.mp4) is a silent 2-second H.264 1080p/30 engineering control, not a model output. No model-generated video is eligible.

Manim now maps elapsed animation time to the same frame clock as vector rendering (`round(alpha * frames)`, clamped to the final frame). The focused regression checks every frame and gate event, including frame 45. Trusted circuit renders were rerun on both backends; the [decoded frame comparison](../../storage/v4_agent/timing/frame45.png) shows matching displayed states at that boundary. This does not establish pixel equivalence or complete media synchronization. Vector remains the default; the Manim worker still runs trusted host code.

## Quality and next boundary

The V4 rubric cannot be scored for autonomous teaching here: no model composition exists. Geometry and source checks passed only for scripted controls. Narration quality, semantic accuracy, educational effectiveness, continuity and cross-domain generalization are unassessed. The frozen evaluation was not eligible and no fresh concepts were selected. No claim of premium quality is made.

Before any future model run, review the new tool envelope and approve a bounded development diagnostic. Require an actual model-selected scene and supported feedback-driven correction before freezing implementation and choosing two fresh subject families. The runner's freeze command requires a finalized summary, a rendered preview, at least one revision and an operator review. This flag records an operator assertion; it does not itself verify quality.

## Reproduction

Host controls and tests, without model inference:

    .venv312/bin/python -m pytest -q tests/feasibility/test_agent_runtime.py tests/engines/test_frame_clock.py

The opt-in `run_agent` command performs local inference and requires host Metal access. It is intentionally not rerun after the failed diagnostic in this phase. A future successful run can be frozen with `--freeze --eligible-summary PATH --reviewed`; only then may `--input` accept a fresh synthetic case. Do not use private source data. Generated artifacts are ignored under `storage/v4_agent/`.
