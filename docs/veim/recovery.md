# VEIM recovery: local research evaluation

This is a bounded diagnostic, not a replacement for the production planner.
V5 remains rejected. No training, model downloads, paid requests, private
training data or sealed holdout evaluation took place. V3.3, E01–E24, the UI,
public contracts, accepted XOR baseline and financial ledger remain intact.

## What failed

The [raw-output audit](recovery_audit.json) rechecked the saved 108 comparisons.
Base: 108 began and ended with braces; 0 passed the V5 schema. Errors included
84 overlong sequences, 82 non-string outcomes and 58 nonboolean knowledge
flags (overlapping counts). V5: 0 began with a JSON object, 108 failed JSON
parsing, and 11 reached 512 tokens. For example, one began with
`modne:{"capabilities":` and another repeated `capabilities:` without JSON
syntax. Most failures occurred before the token cap.

The local tokenizer matched the training prompt prefix and inference prompt
on 119/119 selected chats. Completion lengths were 109–171 tokens. Full chats
insert `<think>\n\n</think>\n\n` before the compact, alphabetically ordered
JSON; the generation prompt ends before that prefix. Training masks prompt
tokens and supervises the completion, including that prefix and the end token
(`<|im_end|>`, ID 151645). Inference uses the same prompt boundary, but does
not prefill the empty thinking block. The previous single/batch diagnostic
produced different strings on two cases; both failed. Reloaded adapter tensors
and teacher-forced loss matched in the earlier check.

In a separate two-case test, prefilling the empty thinking block yielded 2/2
source/schema-valid V5 outputs, versus 0/2 base outputs. This demonstrates
sensitivity to the prefix, not that it is the sole cause or a general fix.
For example, the torque result requested code and math capabilities without
source evidence. A valid object is not a valid lesson. Small data, rigid target
format and exposure to teacher-forced rather than free-running histories remain
plausible contributors; this experiment cannot isolate their effects.

## Recovery comparison

The [case report](recovery_comparison.json) contains source, actual generated
teaching text, constrained choices, saved V4 plans and current rules for six
previously inspected synthetic validation cases. No sealed cases were read.
The constrained decoder permits only a finite language of compact
`{intent, method}` objects. A deterministic compiler supplies exact source
spans and retains unresolved requirements. It never treats a model choice as
verified knowledge or permission to execute.

| Observation | Base | V5 |
| --- | ---: | ---: |
| Valid constrained objects | 6/6 | 6/6 |
| Coarse intent agrees with source partition | 5/6 | 6/6 |
| Method agrees with synthetic annotation | 2/6 | 2/6 |
| Free teaching responses stopped before 192-token cap | 4/6 | 3/6 |

These are small development diagnostics, not a blind benchmark. The methods
can have multiple defensible choices; synthetic annotations have no independent
expert review. The V4 results are saved hybrid outputs with preflight and up to
one repair, not single-pass model output. All six validated structurally;
the five content plans use definition/text, and the instruction-only preflight
abstains. Rules preserve source spans, but often restate the source and flag
sequence verification. Neither is evidence of complete teaching.

An additional frozen V4 attempt on the two complete synthetic lesson sources
failed schema validation after its single repair in both cases: too many
concepts and out-of-range concept references, with an invalid visual label
also reported for NOR. The videos therefore use the deterministic planner,
not those rejected plans. Final validation diagnostics remain local in
`storage/veim/recovery_v4_lessons.json`.

### Direct reading of the generated plans

* Glycolysis: both free responses propose a sequence, prerequisite and
  misconception. They add biochemical detail not supplied by the source;
  neither establishes that detail independently.
* Torque: both suggest the door comparison and a prerequisite. This is a
  plausible example, not evidence from the original one-sentence input.
* Scope: both suggest a module example. The base overstates global access;
  name shadowing and Python scope rules require care. The V5 response is cut
  off during its visual description.
* Variance: the base computes the supplied values but its misconception text
  is unclear. V5 chooses `none` for a content input and speculates about a
  distribution. Neither provides independently checked teaching evidence.
* Velocity graph: both suggest slope as acceleration; the base's numeric
  example is invented and the V5 response describes an unprovided graph.
* Conditional probability: the source is a request with no operands. Both
  free responses invent a marble problem. Base also labels it content; V5
  correctly selects instruction-only but its compiler still requires verified
  knowledge. Do not promote either plan to a lesson.

Retain the base and V4 only as research comparators. Keep V5 rejected; do not
deploy it or retrain on these cases. A future candidate needs independent
annotation, a predeclared free-generation evaluation and evidence of improved
teaching, not just lower teacher-forced loss or parse success.

## Product-first demonstrations

The two videos use **original synthetic, manually written source lessons**,
the existing deterministic planner and local Kokoro/FFmpeg/vector engines.
They are not V5- or Luna-authored. They cover NOR behavior and an alarm-clear
example, and a negative linear slope with a bounded draining-tank example.
The source names the concrete states so the existing gate adapter can render
them. The graph experiment reuses the last checked affine formula across up to
two adjacent source-linked scenes: points and a rise/run triangle use the same
slope and intercept. New equations, headings and unrelated passages end the
link. This opt-in research path does not change default generation.

| Lesson | Duration | Scenes | Source links | Render time |
| --- | ---: | ---: | ---: | ---: |
| NOR | 64.067 s | 6 | 6/6 | 68.421 s |
| Negative slope | 56.567 s | 5 | 5/5 | 65.025 s |

Both files decode as H.264/AAC, 1920×1080 at 30 fps. The NOR table was
independently checked against NOT(OR) for all four combinations; 43 decoded
signal samples were reported by the existing validator. The graph's sample
points (0,3), (1,1), (2,-1) and zero at 1.5 were checked arithmetically.
The physical tank interpretation stops at 1.5 minutes; the mathematical line
continues beyond that domain. Sampled layout checks found no text overlaps
in the final storyboards and caption intervals were valid. The first graph
attempt failed a layout check due to an axis-label overlap; the label was
moved and rendering succeeded.

See [media evidence](recovery_media.json) for paths, hashes, stream metadata,
stage timings and check details. Contact sheets are in
`storage/veim/recovery_nor_v2/contact.png` and
`storage/veim/recovery_slope_v3/contact.png`. The NOR internal OR/NOT and
alarm hardware are not separately animated; the graph introduction and tank
application still use source text. Visual inspection used sampled frames, not
a full independent teaching review. Source links and planned coverage do not
prove semantic coverage; speech was not transcribed or subjectively reviewed.
Caption timing remains estimated. No graph pixel check or human learning
assessment is claimed.

## Reproduction

Use the existing environments and new output paths. The MLX commands perform
inference only and require the already installed, pinned local model.

```sh
env -u OPENAI_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.recovery_audit --tokenizer --output NEW_AUDIT.json
env -u OPENAI_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.recovery_run --output storage/veim/NEW_RUN
.venv312/bin/python -m backend.app.veim.recovery_compare --run storage/veim/NEW_RUN --output NEW_COMPARE.json
env -u OPENAI_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.recovery_v4_lessons --output storage/veim/NEW_V4.json
env -u OPENAI_API_KEY HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  PYTHONPATH=. .venv312/bin/python -m experiments.veim_recovery_lessons --render --output storage/veim/NEW_LESSONS
```

The comparison requires the previously saved V4 validation replay. The render
command needs the installed local speech and video tools. Output directories
must be new. Raw generations and media stay in ignored local storage.

## Verification

Python 3.12: 481 backend tests passed, 2 skipped; the existing Starlette
TestClient/HTTPX deprecation warning remains. Frontend: 12 tests passed;
ESLint, TypeScript and production build passed. Contract and V5 schema drift
checks, Python compilation, both environment dependency checks and Git
whitespace checks passed. No paid requests were made.
