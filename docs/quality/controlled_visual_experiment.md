# Controlled general intelligence experiment

## Result

The existing universal compositor can express and render useful conceptual
illustrations for both diagnostic inputs. Neither tested model supplied a plan
that passed the existing compiler. This experiment does not establish autonomous
educational video generation. No frozen unseen case was selected: the stated
entry condition was not met.

The input files are `examples/visual_intelligence_frozen/{opportunity-cost,surface-tension}.txt`.
These are now development diagnostics. The implementation, UI, engine registry,
contracts, and accepted XOR path were not changed. The new code is experimental.

## Boundary findings

The previous report in [visual_intelligence_results.json](visual_intelligence_results.json)
recorded four deterministic scenes using `legacy_text_unverified` with
`no_supported_composition`. The videos rendered, but the recorded visual
fulfillment review found no adequate demonstration in either lesson. The
source-bound planner in `universal_planner.py` requires a small recognized
relationship world before it can propose a layout. It did not construct one for
these scenes. A rendered text fallback is not evidence of educational fulfillment.

The earlier Qwen run recorded eight rejected attempts across four scenes, with
only broad reasons in the saved report. Its raw proposals were not retained.
The [reproduced proposals](controlled_visual_qwen_proposals.json) are new local
captures, not recovered originals. The reproduction used the existing Qwen
revision, offline MLX, temperature zero, and the existing two attempts per
scene. In this reproduction five attempts failed the same-sentence source span
check and three failed word-index bounds. The old diagnostic labels some span
failures `schema_or_geometry`, obscuring the cause. None reached rendering.

A second local Qwen comparison used the two complete excerpts supplied to
Luna. All four attempts failed in word expansion: one crossed source sentences
and three had invalid word spans. See the per-attempt findings in
[controlled_visual_evidence.json](controlled_visual_evidence.json). Qwen's
word-index interface differs from Luna's direct labels, and the previous
deterministic run used four segmented scenes. These differences limit a
strict model-only comparison.

## Positive controls and actual Luna output

The authored controls use `UniversalScene` and `compile_visual`, then the
existing vector preview, Kokoro and FFmpeg renderer. They are engineering
controls, not model outputs. The opportunity-cost control shows the two
alternatives and the forgone pay; the surface-tension control shows attraction,
resistance to expansion, a depressed surface and the forces on the needle.
These are conceptual diagrams, not physical simulations. The narration uses the
source paragraphs. Manual frame inspection sampled the rendered diagrams;
there was no independent teaching or listening review.

| Path | Planning and compilation | Media |
| --- | --- | --- |
| Deterministic, existing run | 0/4 visual scenes; text fallback | Two playable videos, 25.0 s and 24.47 s |
| Qwen, same full excerpts | 0/2 accepted; four attempts failed in expansion | No model video |
| Luna, one live request | 2/2 structurally valid scene records; 0/2 compiled | No model video |
| Authored controls | 2/2 compiled and previewed | Two playable videos, 22.93 s and 22.73 s |

The control files are in
`storage/controlled_visual/controls/opportunity-cost.mp4` and
`storage/controlled_visual/controls/surface-tension.mp4`. Both are native
1920×1080, 30 fps, H.264/AAC. The renderer sampled 41 layout positions per
video without reporting layout issues. Caption timing is estimated; the
controls do not prove semantic correctness or subjective teaching quality.
Videos and raw local artifacts remain outside Git.

The real Luna plan and its narration are preserved in the evidence JSON. For
opportunity cost it identified the alternative and forgone pay, but all three
links failed the exact endpoint-in-evidence rule. For example, the label
`working for pay` is not in `If paid work is the best alternative to studying`.
The compiler canonicalizes labels to their first case-insensitive source match;
the heading `Opportunity cost` also conflicts with lowercase evidence. The
first failure was `Link lacks source evidence`. Its proposed visual used
labeled rectangles without animation.

For surface tension, the first failure was `Path coordinates must be normalized`:
the proposed path used canvas-like coordinates instead of values in [-1, 1].
Independent preflight also found an attempted transform of a linked object and
an unsupported path transform. The three identically labeled molecules do not
establish distinct relationships. The model's narration is not proof that these
relationships would have been visualized. Neither plan was rendered or repaired.

The direct proposal schema exposes fewer capabilities than `UniversalScene`.
The compiler also requires exact shared source evidence for linked labels,
forbids moving linked objects and limits transformations. Its structural schema
does not express all the later geometry constraints. The manual controls show
that the underlying renderer can express the illustrative relationships, while
the model-facing representation and grounding checks can reject plausible
paraphrases or geometry. They do not establish that every proposed relationship
is true. The evidence supports a combination of planning, representation and
compilation friction; it does not isolate model reasoning as the sole cause.
The next bounded investigation should test a richer typed proposal with
distinct entity identities and separately verified relation evidence, without
relaxing source or state checks.

## Financial controls

One authorized Responses API inference was dispatched to `gpt-6-luna` with
storage disabled and retries disabled. The existing provider, router and ledger
were used. The request reserved $0.004132 under the $0.005 experiment cap.
Provider usage: 1,206 input tokens (1,203 cache-write tokens, zero cached
tokens), 1,272 output tokens including 350 reasoning tokens. The ledger settled
at an estimated $0.00093705; this is not an independently checked invoice.
The upgrade ledger moved from $0.03277926 to $0.03371631, leaving $0.06628369
under its $0.10 cap. The separate $0.00151125 historical uncertain reservation
remains unchanged. The experiment authorization has been consumed; live mode
was disabled after the request. No further calls or purchases were made.

## Reproduction and checks

Run the controls with `.venv312/bin/python -m experiments.controlled_visual_controls`.
The local Qwen trace commands are
`.venv312/bin/python -m experiments.controlled_qwen_trace` and the same
command with `--whole-inputs`; they require the existing local MLX environment
and pinned model. The evidence exporter accepts the saved result, trace and
control paths; it makes no model requests. The live command is intentionally
single-use and refuses the consumed authorization ID. Do not reset the ledger
or reuse the approval to repeat it.

Python 3.12 backend suite: 537 passed, 3 skipped, one existing Starlette HTTPX
deprecation warning. Frontend: 12 passed. ESLint, TypeScript, production
build, Python compilation, dependency consistency, contract schema and visual
catalog drift checks passed. The normal application XOR regression completed
with 5/5 matched source/script/caption rows and the checked gate table passing;
the 61.63 s H.264/AAC result is in
`storage/universal_visual/xor-regression-04d7328a-a2f1-4f29-84d9-c0e9183c01c7/`.
Those checks do not establish subjective quality. No new unseen concept was
generated.
