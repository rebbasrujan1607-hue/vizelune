# Creative direction investigation and experiment

## Baseline root cause

The saved local Luna response in `storage/cinematic_review/luna/direction.json` contains
ten advice records, not authored scenes. The corresponding generation report
records the compiled differences. Its eight changed scenes count any object,
camera or narration difference; that metric does not measure educational impact.

| Boundary | Evidence and effect |
|---|---|
| E04 | `plan_intelligence` extracts and orders source blocks before Luna is called. The original direction request supplied scene summaries, not the full explanation. |
| E06 | `direct_scene` selects `gate_intro/rule/circuit/table/step/compare` from the source first. `validate_advice` requires the same strategy. Luna could not change scene boundaries or author a composition. |
| E07 | `build` compiles one render task per preselected scene. The orchestrator executes the supplied plan; it does not choose a teaching method. |
| E12 | `gate_story` and `circuit_tracks` build fixed objects. Focal advice adjusts zoom/font size; pulse adjusts stroke width; progressive delays selected circuit tracks. Spatial composition only affects comparison scenes. The rationale is stored as evidence and never rendered. |
| E16 | Source display text is prepared before rendering. A cinematic storyboard takes over the visible drawing; the source layout is still used for structural evidence. |
| E17 | `narration_cue` selects a local canned question or causal sentence. Luna did not write the speech. |
| E19/E20 | The compositor encodes scene frames and joins audio/video. Cue warping uses available local speech timing; it cannot verify word alignment or teaching. |
| E21/E22 | Existing checks sample text layout, verify Boolean states and inspect media and source/script presence. They do not evaluate meaning, continuity or subjective quality. Correction can repair structural mappings, not creative teaching. |

The bottleneck was a combination of early fixed planning, a narrow advice schema,
and renderer-specific overrides. The previous live model followed the catalog
it was given. Its rationale for the circuit asked to reveal branches and link
operations to tokens, but only the predefined circuit and two delayed track
groups ran. Its comparison direction could only choose the existing spatial
view. Neither constituted an original storyboard.

## Additive execution

The experimental `CreativeDirection` can regroup consecutive source concepts
into four to eight scenes. It supplies typed nodes, signal connections, positions,
entry paths, camera, narration cues and transitions. The compiler translates
these into existing E12 storyboard objects; the same E07 adapters, E17 Kokoro,
E19 encoder and delivery path run them. Verified XOR values, expression and
table are generated locally. Labels are bounded plain text; no generated code
is executed. Each source concept must appear once in source order.

Source references and structured topic checks establish mapping, not the truth
of arbitrary prose. The new audit checks the executed storyboard, narration
and captions against the authored plan and reports semantic correctness as
unverified. Review narration and actual video independently before acceptance.

## Live XOR experiment

The source is the original five-objective lesson. The local catalog has ten
source blocks. Luna authored five scenes in source order, with a teaching
goal, metaphor, typed objects, connections, framing, narration and cues:

| Scene | Live direction | Executed result and local corrections |
|---|---|---|
| Definition | Two switches and a disagreement lamp | A/B, XOR and Y; staged connections and small camera push. |
| Circuit and expression | Two unlike-input paths meeting at OR | NOT, two ANDs and OR; routed gate ports, topology based signal pulses, matching colored product labels and formula terms. Local correction adds worked circuit states. |
| Table | Construct the input/output table in four beats | Verified rows appear in order with a single highlighted row; digits are spoken as words. |
| Changes | Watch the lamp as the input pair changes | The same verified state drives labels, wires and output at each speech cue. |
| Application | Compare expected and observed bits | Duplicate signals were removed and the gate bound directly to the comparison. A local correction supplies a hypothetical stored-bit/sensor example. |

The original model gave almost identical entry timing across objects and
repeated comparison labels. The local correction stages flat choreography,
fits the table, repairs crowded routing and text placement, and adds a small
camera push. These are local decisions, not claimed as model instructions.
The model chose the scene grouping, initial object identities, topology,
metaphors and much of the narration; the circuit positions and comparison
script were materially corrected. All execution uses trusted primitives.
Cross-scene transitions are cuts or fades; objects do not morph across files.

The ignored local directory `storage/cinematic_review/creative_v2/` holds the
validated direction, original structured response, normalized direction and
correction log, generated reports, video and review sheets. The report includes
the executed object positions and cues. Source ownership, permitted circuit
connections, table values and narration/caption text are checked; neither
mapping nor pixel checks prove factual or educational effectiveness.

## Financial controls and review

Four new GPT-6 Luna requests were made through the existing Phase 7 provider
and ledger, with SDK retries disabled, response storage disabled and no tools.
The first plan failed structured validation; the second was incomplete at its
output ceiling. Each correction was a separately authorized, budgeted attempt.
The third produced the validated direction. The fourth reviewed four decoded
stills from the first rendered draft. It cannot assess motion or narration.
Its claim that the visible table omitted a row was incorrect: the sampled
table contains all four rows. The final render includes subsequent local
corrections and has not received another paid review.

| Request | Input | Output (reasoning included) | Reasoning | Estimated reconciled USD |
|---|---:|---:|---:|---:|
| Plan | 2,926 | 13,642 | 7,664 | 0.00755205 |
| Correction | 3,014 | 16,384 | 7,830 | 0.00894505 |
| Validated plan | 2,832 | 11,671 | 7,642 | 0.00654305 |
| Still review | 767 | 401 | 144 | 0.00027720 |

New expenditure totals $0.02331735, above the preferred $0.01–$0.02 target
because of the two failed plans. Including the previous $0.00180235, the
upgrade total is $0.02511970 and $0.07488030 remains under the $0.10 cap.
The separate $0.00151125 uncertain reservation is unchanged and remains
counted against the global application budget. No live mode was left enabled.
These are usage based estimates, not an invoice.

## Reproduce locally

Use Python 3.12 in `.venv312`. The commands below reuse the saved direction;
they make no provider calls. Replace `SOURCE_JOB` and `RENDER_JOB` with the
local IDs. The live planning and review commands are intentionally separate
and require a new explicit authorization and an unused ledger approval ID.

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 .venv312/bin/python -m experiments.creative_luna_director --source-job SOURCE_JOB --normalize
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 .venv312/bin/python -m experiments.creative_luna_director --source-job SOURCE_JOB --check-saved
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv312/bin/python -m experiments.creative_luna_director --source-job SOURCE_JOB --render-saved
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 .venv312/bin/python -m experiments.verify_creative_transitions --source-job SOURCE_JOB --job RENDER_JOB
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 .venv312/bin/python -m experiments.compare_creative_direction --job RENDER_JOB
```

The final renderer uses the existing vector primitives, resvg background,
FFmpeg and local Kokoro. Manim remains an available trusted adapter; it was
not used for this render. No new graphics framework or public API was added.
The new creative contract is scoped to the supported Boolean lesson; other
domains retain their existing renderers. Generic camera, path, signal stage,
row highlighting and text tracks are shared primitives. Arbitrary scene
instructions cannot execute code. Audio cues are segment estimates, not
verified word alignment. Subjective narration, full motion quality and
educational effectiveness still require independent review.

## Final verification

The final local video is
`storage/cinematic_review/creative_v2/videos/b89d3261-6220-4c36-83c7-548cc5f48276/video.mp4`.
The same directory tree contains `contact_sheet.png`, `comparison.png`,
`final_frames/` and the matching JSON report. These artifacts are ignored by
Git. The contact sheet samples narrated states; the comparison aligns
corresponding teaching moments from the deterministic cinematic, previous
Luna and new Luna versions. The previous scores of 75/90 and 76/90 are
historical independent reviews, not scores for this version.

| Version | Scenes | Duration | Local generation time |
|---|---:|---:|---:|
| Cinematic | 10 | 85.77 s | 107.43 s |
| Previous Luna | 10 | 101.10 s | 116.90 s |
| Creative direction | 5 | 85.70 s | 84.96 s |

These are single local runs, not controlled performance benchmarks. FFprobe
reported H.264, 1920×1080, 30 fps and mono AAC at 24 kHz; both streams last
85.70 seconds. The final run used 0.024 s planning, 77.37 s execution and
7.55 s delivery. Summed narration and render task wall times were 36.80 s
and 35.75 s respectively; they overlap. Peak worker RSS was 124,829,696 bytes,
and the largest separately reported speech worker peak was 2,795,962,368 bytes.
These are not a combined process-tree memory peak or CPU measurements.

The five requested objectives map to definition and changes (scenes 1/4),
gate construction (2), expression (2), truth table (3), and the detector (5).
The source audit links ten extracted blocks to the scenes; the visual checks
sampled 49 frames around state changes and passed 145 signal checks. These
checks cover signal rings, not every pixel, wire crossing or spoken claim.
The circuit remains visually dense, and the visual review did not establish
subjective teaching or narration quality.

Python 3.12 verification: 367 backend tests passed, 2 skipped, with the
existing Starlette TestClient deprecation warning. All 12 frontend tests,
ESLint, TypeScript, the production build, schema drift, compilation,
`pip check` and Git whitespace checks passed. Shared primitive tests cover
AND signals, a mathematical path transformation and a stack visualization.
No live inference was used for regression tests.

## Implementation boundaries

E04 source extraction and E06 planning remain source-bound. The experimental
direction is validated in `backend/app/intelligence/creative_contract.py`;
geometry and bounded correction live in `creative_geometry.py` and
`creative_layout.py`. E07 still schedules the graph in
`backend/app/generation/pipeline.py`. E12/E23 use
`backend/app/intelligence/cinematic.py`, `backend/app/engines/cinematic_state.py`
and `cinematic_render.py`. E21/E22 evidence is in
`backend/app/generation/creative_quality.py`. E17, E19 and E20 retain their
existing speech, composition and timing paths. The Phase 7 service, provider,
pricing ceiling and request contracts add bounded typed planning and reasoning
parameters; all dispatch still requires a single-use ledger authorization.
No UI, public job API or engine registry changes were made.
