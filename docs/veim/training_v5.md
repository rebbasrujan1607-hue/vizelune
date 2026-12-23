# VEIM V5: first local educational LoRA pilot

Research only. The approved UI, V3.3, E01–E24, production contracts, accepted
XOR baseline and financial ledger are unchanged. Test 2 remains paused.
No paid inference, cloud training, model download, base-weight merge or
production deployment was performed.

## Data and review

The V4 queue is unchanged. Its 139 rows cover 44 families; 91 of 93 objectives
copied their original input. V5 uses a separate research target with an
observable outcome, suggested prerequisite, misconception, example, teaching
sequence, visual and required capabilities. Source context is an exact excerpt;
the suggested pedagogy is **not** claimed to be source text or verified fact.
Knowledge requests require verified enrichment; missing operands or code stay
unresolved. This does not change the explanation-first production API.

The author-written catalog and [audit](v5_audit.json) identify 91 source
records, 2 mixed inputs, 37 knowledge requests and 9 missing-information
requests. No original candidate covers unsupported execution, so that class is
not demonstrated by the training set. Forty-three proposed examples are
suggestions; the arithmetic checks cover selected examples only. Static parsing
checks two literal code examples without executing source. Misconceptions are
hypotheses, not observations about actual learners.

The local Qwen model reviewed all 139 candidates in batches of four.
119 returned aligned advisory decisions; 20 had invalid review outputs and
were excluded. The reviewer did not flag substantive disagreements in the
accepted batches, which is a limitation, not evidence of correctness. The
reviewer is the same model family as the student; there is no independent
human expert sign-off. The frozen files in
[`educational_v5`](../../data/veim/educational_v5/manifest.json) contain 87
training and 32 validation rows. All 40 validation candidates are included in
the comparison report, including excluded rows, to expose selection effects.
The split checks existing related-family groups against reserved test,
acceptance and sealed families; paraphrase overlap may still exist. XOR and
Binary Search acceptance cases remain outside training. The manifest hashes
the files. Do not edit validation labels to improve scores.

## Training

The pinned local 4-bit Qwen base stays frozen. MLX LM LoRA adapts Q/V in the
last four layers (rank 8, scale 20, dropout 0), batch 1, seed 42, Adam at
1e-5, prompt masking, gradient checkpointing and a 768-token ceiling.
Sequences with mismatched prompt boundaries or excess length are rejected
before training. An eight-step probe checked finite loss, nonzero gradients
and changed weights. The single pilot ran one pass of 87 optimizer steps
from the base, not from the probe. The separate adapter is in
`storage/veim/v5_pilot/`, ignored by Git.

The [training record](training_v5.json) includes actual losses, resource
observations, configuration, hashes and the probe result. Validation loss
was 3.594 before and 1.205 after on the 32 selected rows. Mean step time was
4.12 s; the full pilot including validation took 566.3 s. Peak MLX allocation
was 3,136,442,018 bytes, peak process RSS 2,644,164,608 bytes. Minimum sampled
system free memory was 34%; system-wide swapouts grew by 33,751,040 bytes
at most during sampled steps. The guard stopped on less than 12 GiB free disk,
less than 15% system free memory, more than 512 MiB additional swapouts, or
excess process/MLX allocation. System-wide swap is not attributable solely
to this process. The adapter is 1,312,448 bytes; its SHA-256 is in the record.

## Reproduction

Use the pinned MLX environment and model documented in
[pretrained_v3.md](pretrained_v3.md). No network is needed. Output directories
must be new. These commands start a new training experiment; do not rerun
training for routine verification.

```sh
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.v5_train \
  --mode probe --output storage/veim/new_probe
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.v5_train --mode train \
  --probe-report storage/veim/new_probe/report.json --output storage/veim/new_pilot
```

The candidate builder is `python -m backend.app.veim.v5_data --output NEW_DIR`.
The advisory reviewer is `python -m backend.app.veim.v5_review` with
`--input NEW_DIR/candidates.jsonl --output NEW_DIR/ai_reviews.jsonl
--report NEW_DIR/review_resources.json` in the MLX environment. The
`freeze` function in `v5_data` writes a new versioned directory only after
checking candidate and review IDs. `python -m backend.app.veim.v5_audit`
reproduces the deterministic audit. The source, annotations and review outcomes
are synthetic; raw inference and weights stay in ignored local storage.

## Evaluation boundaries

Both models use the same prompt, greedy decoding, a 512-token cap, batch size
two and no V5 retries. An earlier batch-four attempt stopped at the system
swapout guard; its partial outputs are not scored. V4 uses its existing preflight and one repair; its
development results are the previously saved V4 replay. Rules and V4 use
the older coarse intent labels, so their scores cannot distinguish knowledge
requests from missing information. V5 is also scored on the finer labels.
The optional lexical intent guard is advisory and was not applied to the
model scores; it can flag explicit execution requests but is not a general
intent classifier.
The inspected 68 cases are development regressions, not a blind test.
Exact label agreement, token overlap and exact source linkage do not establish
factual correctness or educational effectiveness. A source quote can be
insufficient even when it matches exactly.

The predeclared research gate in `v5_gate.py` requires no regression in
validity, intent, method, visual or capability agreement on either cohort,
no increase in false content or unmarked suggested examples, nondecreasing
outcome overlap and some improvement in fine intent or method. It cannot
authorize deployment. A failing candidate leaves the 24-case holdout sealed.
The [gate](evaluation_v5_gate.json) rejected the adapter: no pedagogical gain
on the validation set, despite lower teacher forced loss. The 24-case sealed
holdout was not opened. The adapter is not eligible for deployment or further
selection on the holdout. The [validation](evaluation_v5_validation.json) and
[development](evaluation_v5_development.json) reports contain per-class
precision, recall and F1, capability micro scores, and per-case decisions;
confusion matrices are in `v5_validation_confusions.json` and
`v5_development_confusions.json`.

| Cohort | System | Valid V5 | Intent | Method | Visual | Exact capabilities |
|---|---|---:|---:|---:|---:|---:|
| Validation | Base | 0/40 | 0/40 | 0/26 | 0/26 | 0/26 |
| Validation | V5 | 0/40 | 0/40 | 0/26 | 0/26 | 0/26 |
| Validation | Rules | n/a | 39/40 | 10/26 | 8/26 | 4/26 |
| Validation | V4 hybrid | 40/40 | 39/40 | 0/26 | 0/26 | 4/26 |
| Development | Base | 0/68 | 0/68 | 0/49 | 0/49 | 0/49 |
| Development | V5 | 0/68 | 0/68 | 0/49 | 0/49 | 0/49 |
| Development | Rules | n/a | 68/68 | 34/49 | 35/49 | 42/49 |
| Development | V4 hybrid | 65/68 | 64/68 | 10/49 | 12/49 | 36/49 |

Base and V5 are scored strictly on complete, source-linked targets; invalid
outputs are wrong on all fields. Method, visual and capability denominators
include content cases only. Rules and V4 use older labels. On development,
the base had 67 schema mismatches and one source or lifecycle mismatch; all
68 V5 outputs were invalid JSON. This does not establish why the adapter's
free generation failed. No labels, prompts, or weights were tuned after these
results. The 68 cases are not a blind test.

Validation generation took 513 s for base and 334 s for V5; development took
836 s and 444 s respectively. These are sums of batch generation time divided
among cases, excluding model load and the separate V4 work. Sampled peak MLX
allocation was at most 3,000,340,544 bytes and peak RSS 2,644,148,224 bytes in
the instrumented evaluation passes. Base validation did not record resources.
Shorter invalid output is not an efficiency gain.

The saved adapter reloaded with all 16 tensors identical and reproduced the
32-row validation loss exactly. On two inspected development cases, single and
batched greedy generation differed in text, but both failed schema validation.
This small diagnostic does not establish equivalence for all inputs. See
[reload evidence](v5_reload_check.json). The trained model returned invalid JSON
on all 108 validation and development cases; the untrained base returned JSON
with schema or source errors. No improvement in objective, prerequisite,
misconception, or source fidelity quality can be inferred from these outputs.

Both models also failed all four prepared lesson plans. The [video report](
v5_video_evidence.json) records the refusal to render rather than substituting
plans. The separately labeled V4 reference renders are 28.87 s (search),
58.13 s (ordering) and 18.80 s (queue), 1280×720 at 15 fps, H.264/AAC. The
decoded checks covered 55 states and 629 markers; these are not semantic or
subjective teaching assessments. The arithmetic reference was unresolved.

## Verification and next steps

Python 3.12 backend: 478 passed, 2 skipped, one existing Starlette/HTTPX warning.
Frontend: 12 passed; ESLint, TypeScript and production build passed. Contract
and V5 schema drift checks, compilation, both Python dependency checks and
Git whitespace checks passed. No paid API calls, cloud training, model downloads
or production changes occurred; the financial ledger was not modified.

The pilot proves parameter updates and reproducible loading, not educational
generalization. Reject this adapter. Future work should independently review
annotations, investigate structured generation and training targets on a new
development set, and predeclare a new evaluation before using any holdout.
The small synthetic split and same-model review cannot establish teaching
effectiveness or factual accuracy. Unsupported execution is absent from the
training examples. Test 2 remains paused.

To reproduce the frozen comparison (use a new output directory):

```sh
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.v5_evaluate_pair \
  --adapter storage/veim/v5_pilot --output storage/veim/new_v5_evaluation
.venv312/bin/python -m backend.app.veim.v5_gate \
  --validation storage/veim/new_v5_evaluation/validation_report.json \
  --development storage/veim/new_v5_evaluation/development_report.json \
  --output storage/veim/new_v5_evaluation/gate.json
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.v5_reload_check \
  --adapter storage/veim/v5_pilot --output storage/veim/new_reload_check.json
env PYTHONPATH=.venv312/veim-deps:. VIZELUNE_ENABLE_LIVE_AI=0 \
  HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv312/bin/python -m pytest -q
.venv312/bin/python -m backend.app.contracts.export_schemas --check
.venv312/bin/python -m backend.app.veim.v5_schema --check
```

## Validation findings

On the 40 candidate validation inputs, the base produced 40 JSON objects with
schema mismatches; the adapter produced 40 invalid JSON responses. Common base
errors included an array instead of the required outcome string (31), a sequence
longer than four steps (34), and a nonboolean knowledge flag (21). These counts
overlap. The adapter's lower teacher forced loss did not translate into usable
generation. Invalid outputs count as wrong, not as abstentions or correct
teaching decisions. No claim of educational improvement follows from the loss.

The rules and V4 hybrid each matched 39/40 coarse intents. On the 26 content
cases, rules matched 10 methods and 8 visual forms; V4 matched 0 of each.
Both matched 4/26 capability sets exactly (micro F1 0.703). The V4 hybrid's
40/40 valid plans include preflight decisions, so this is not comparable to
raw V5 schema validity. Fine intent and semantic fields are not emitted by
the rules or V4. Failure counts can be reproduced with
`python -m backend.app.veim.v5_diagnose --input RUN/validation_base.jsonl
--output NEW.json` (and the equivalent tuned file).

## Reference video experiment

The validated V4 reference plans, not V5 predictions, were rendered with the
optional concise narration and conclusion display. The search, ordering and
queue MP4s are in `storage/veim/v5_reference_lessons_audio/`; their actual
media metadata, audio levels, hashes and decoded marker checks are in
[v5_reference_media.json](v5_reference_media.json). The arithmetic reference
had no validated V4 plan and was not rendered. These videos do not demonstrate
V5 educational performance. The local speech synthesizer must run in a host
context with speech services available; silent synthesis is rejected. Audio
levels and pixel checks do not establish intelligibility or teaching quality.

```sh
.venv312/bin/python -m backend.app.veim.v5_reference_lessons \
  --output storage/veim/new_reference_lessons
```
