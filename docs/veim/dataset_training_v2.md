# VEIM dataset engineering and smoke training

VEIM remains an isolated experiment. No model is loaded by the application,
no private jobs are used, and no live inference or model weights were fetched.
The accepted XOR path, UI, V3.3 and E01–E24 are unchanged.

## Audit and data

[audit_v2.json](audit_v2.json) records the 49 original rows individually,
including source evidence, labels and author observations. Claims were inspected
for plausibility in context, not independently fact checked. Examples such as
`fraction_addition_3` drift from addition to numerator identification;
`energy_3` omits the energy formula; `distance_plot_2` lacks plot context.
Source links and capability names are structural labels, not proof of correct
teaching or executable support. All 49 are author checked, none expert reviewed.

The [168 expansion rows](../../data/veim/expansion_v2.jsonl) cover mathematics,
computing, digital electronics, physics, chemistry, biology, statistics and
general education. Together with the original economics examples there are
217 rows, 73 named families, 9 subjects and no exact normalized duplicates.
The expansion is **unreviewed**, including its proposed train split; none of it
was fitted. The [challenge set](../../data/veim/challenges_v2.jsonl) separately
contains original synthetic instruction, missing example, contradiction,
incorrect-claim and unsupported capability cases. It is never fitted.
All three sets are original synthetic CC0-1.0; no user submissions or model
outputs were used. The builder is `scripts/veim_build_seed_v2.py`.

There is one remaining legacy related-group split conflict: stack and queue.
Queue is excluded from scored validation because stack is in training.
Related gate examples are reserved with XOR; related fraction, probability and
motion-graph examples are grouped. Grouping is an explicit conservative map,
not a semantic duplicate detector. Review related concepts before any future
training. Do not fit acceptance cases or use test scores to tune the model.

### Annotation guide

1. Preserve the original wording, author/provenance, license, family and split.
   Group paraphrases and directly compared concepts before assigning splits.
2. Label intent as content, instruction-only, mixed or unknown. A request to
   explain is not itself an explanation. Quote exact source spans for objectives.
3. Choose the primary teaching method and visual form that the source supports.
   List required capabilities separately; check prepared inputs against the
   engine inventory before claiming execution is possible. A static explanation
   need not animate. Record missing examples and contradictions explicitly.
4. Category uses the V1 `concept_category` vocabulary: definition, process,
   comparison, formula, example, other. `unknown` means insufficient evidence;
   `none` is used for a missing method or visual, and an empty capability list
   means none labeled. Unknown is distinct from not applicable. Keep review
   status and reviewer evidence; do not promote an author check to expert review.
5. Independently check claims and worked examples with domain evidence. Mark
   uncertainty rather than learning factual correctness from surface text.

### Label roles

| Role | Dimensions / treatment |
|---|---|
| Inputs | Source text only in the smoke model; stated education level and prior knowledge may be explicit inputs, never inferred as facts. |
| Targets | Intent (additional contract field), concept category, teaching methodology proxy, visualization form proxy; capabilities are multi-label. |
| Derived | Concept complexity, density and duration are derived from evidence or measured audio; do not predict them here. |
| Deterministic | Source links, logical state, bounded math and code trace checks require independent inputs and adapters. |
| Human | Factual correctness, clarity, learner outcomes and aesthetic quality need review; all other V1 dimensions remain unannotated here. |

These labels are not a complete 60-dimensional annotation. The method and visual
labels are correlated proxies. The original seed's category was added by the
author at family level; an independent reviewer should adjudicate row-level
exceptions. Expand with licensed, independently reviewed families before
claiming generalization. Aim for balanced coverage of dynamic and static
lessons, incorrect sources, missing examples and unsupported tasks; adjudicate
disagreements and freeze a genuinely unseen test set before tuning.

## Training and evaluation

The model uses TF-IDF word unigrams/bigrams with sublinear term frequency and
logistic regression; capabilities use one-vs-rest logistic regression. It fits
only the 21 author-checked original training rows from seven groups. The five
outputs are independent and may disagree; they are not executable instructions.
The original `train.py` still requires expert-reviewed data. `baseline.py` is a
separate, explicitly smoke-only path. No production loader is provided.

```sh
# Optional dependencies in a separate target, outside the application packages.
.venv312/bin/python -m pip install --target .venv312/veim-deps -r requirements-veim.txt
env PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  PYTHONPATH=.venv312/veim-deps:. VIZELUNE_ENABLE_LIVE_AI=0 \
  HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv312/bin/python \
  -m backend.app.veim.baseline --output storage/veim/NEW_NAME.joblib --report /tmp/veim-report.json
.venv312/bin/python -m backend.app.veim.audit_v2 --report /tmp/veim-audit.json
```

Output is exclusive: choose a new filename. Joblib files are executable pickle
formats; load only trusted artifacts. The trained local artifact is
`storage/veim/smoke_v2_verified.joblib`, excluded from Git. The tracked
[smoke_v2.json](smoke_v2.json) records its SHA-256, parameter fingerprint,
versions, timings, per-class precision/recall/F1 and support, confusion matrices,
multilabel exact match and micro/macro scores. `--compare-report` refits and
compares the parameter fingerprint without loading a pickle. Pickle byte hashes
can differ between equivalent refits; use the parameter comparison instead.

| Held-out set | Rows | Model intent / method | Rules intent / method | Mapped E04 method |
|---|---:|---:|---:|---:|
| Original test | 12 | 58% / 25% | 100% / 100% | 8/9 content |
| Expansion test | 36 | 67% / 33% | 100% / 64% | 8/24 content |
| Expansion validation | 33 | 67% / 33% | 97% / 70% | 9/22 content |

The rules are the isolated VEIM proposer; mapped E04 is the existing planner,
scored only on content. These metrics use different denominators. The rules and
labels share lexical conventions, so their high scores are not independent
educational validation. The model missed all instruction-only abstentions on
these holdouts and all seven explicit capability probes. It cannot predict
capabilities absent from its training labels. No model output may authorize an
engine or bypass source, capability or correctness checks. Challenge probes
leave false factual claims unverified; they do not reliably detect falsehoods.
Small, synthetic, author-labeled samples give high uncertainty; these are not
cross-subject accuracy or learning-outcome estimates. Timing and RSS are local
process observations, not deployment benchmarks.

The expanded test has model macro F1 of 0.400 for intent, 0.211 for category,
0.071 for method and 0.126 for visual form. Capability micro F1 is 0.604;
exact match is 21/36. The measured fit took about 0.088 seconds, prediction
for 36 rows about 2 ms, and peak process RSS about 132 MiB. These include no
video generation. The independent refit matched the fitted parameter hash.
All 21 challenge expectations were met as minimum flags; this does not mean
false claims were identified. Cross-split token overlap found no flags at the
configured threshold, which cannot rule out semantic paraphrases.

Verification: 444 backend tests passed, 2 skipped with the existing Starlette
warning; 12 frontend tests, lint, TypeScript/build, schema checks and dependency
consistency passed. No paid API requests were made.

## Hardware and model options

Observed: Apple arm64, 8 logical CPUs, 16 GiB unified memory, about 20 GiB free.
Python 3.12.16; PyTorch 2.15.0, Transformers 4.57.6, MPS unavailable in this
process. Scikit-learn 1.8.0 and SciPy 1.17.1 were installed in the ignored
experiment target. MLX and PEFT were not installed. No large weights downloaded.

| Candidate | License and size | Suitability |
|---|---|---|
| [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B/tree/main) | Apache-2.0; repository lists 8.06 GB | General generator. LoRA is a possible later experiment; training needs activations and optimizer memory beyond weights. |
| [BGE small en v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/main) | MIT; 133 MB safetensors | English embedding encoder, useful for retrieval or classifier features, not a teacher or factual verifier. |
| [Eduardo-4b](https://huggingface.co/eth-nlped/Eduardo-4b) | CC BY 4.0; 4B bf16 roughly 8 GB weights, card also reports 5B tensors | Research tutor trained on English math dialogue; not a validated video director. |
| [TutorRL-7B](https://huggingface.co/eth-nlped/TutorRL-7B) | Apache-2.0; roughly 14–16 GB bf16 weights | Math tutoring dialogue; raw weights alone strain this machine. |
| [Pedagogical reward model](https://huggingface.co/eth-nlped/Qwen2.5-1.5B-pedagogical-rewardmodel) | CC BY 4.0; repository lists 6.19 GB | Sequence classifier for pedagogical moves; not a general correctness oracle. |

Sizes marked roughly are parameter-count estimates, excluding runtime, cache,
activations and optimizer state. Check base model and dataset terms before
reuse. Prefer CPU scikit-learn now. If reviewed data demonstrates a need for a
generative model, evaluate Qwen3-4B with a small LoRA on a suitable backend
under separate approval. PyTorch is installed but MPS is unavailable here;
evaluate MLX compatibility separately before choosing it. No fine-tuning was run.

## Capability gaps and next milestones

E08 syntax analysis does not execute code; E09 handles only trusted bounded
traces. E12 cannot generally animate array indices or search state. Build a
typed array with stable element IDs, bounded pointer/index events, validated
state transitions, source line anchors and measured active ranges. E21 should
compare trace invariants and displayed states; E22 should revalidate corrections.
Represent complexity as an explicitly scoped count versus input size, and keep
unsupported operations unresolved. These are reusable capabilities, not a
Binary Search renderer. No arbitrary user code execution is authorized.

Next: independently review and expand families, freeze a clean holdout, improve
abstention and compare calibrated models against rules. Then validate actual
rendered coverage with human review. Keep production integration and Test 2
paused until the evidence supports them.
