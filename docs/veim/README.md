# VEIM V1.0 foundation (experimental)

The latest [reliability experiment](reliability_v4.md) adds bounded semantic
planning, deterministic compilation, review and holdout packages, narrated
trace lessons and an untrained adapter compatibility probe.

For the subsequent isolated smoke model and expanded dataset, see
[dataset engineering and baseline training](dataset_training_v2.md). The
subsequent [pretrained benchmark and trace work](pretrained_v3.md) evaluates
local Qwen without fine-tuning or production integration. The
foundation results below describe the earlier untrained stage.

VEIM is an offline proposal and evaluation subsystem. It is **not trained**,
connected to production generation, or an additional logical engine. V3.3,
E01–E24, contract 1.0.0, the UI and the accepted XOR baseline remain unchanged.
Test 2 remains paused. No live provider or model download was used.

## Investigation

The local database contains a completed Binary Search attempt and later failed
attempts with different source lengths. The completed report has ten scenes:
nine use the generic `concept` motion and one has no motion. The local pipeline
uses source passages for narration and generic visual content when no checked
motion adapter matches. This explains the fragmented teaching presentation; it
does not demonstrate a search trace. The source contains directive-like text
inside the primary field; separate instructions were empty. The existing parser
does not classify instructional intent, and E04 makes an objective per block.
E06 recognizes only bounded gates, affine formulas and a small static stack
subset. It has no general search/array/pointer trace capability. E07 cannot
schedule a capability merely from prose. E21 checks source mappings and typed
state evidence, not whether a viewer learned the algorithm.

The later failed report has 36 planned scenes and 12 unresolved entries. With
the production 240-character block size, its single Python fence becomes two
incomplete code fragments. Replanning finds three ambiguity findings, one syntax
finding and three coverage findings; the Decision Engine has five unresolved
requirements and is partially feasible. E08 syntax parsing is not execution;
E09 only supports a trusted fixture. The pipeline correctly refuses that plan.
These are distinct from the earlier completed but weak presentation.

Neither stored report has a live creative-direction record. The default ledger
has no new reservation after the prior XOR experiment; the normal route requires
an explicit private grant. A failed job does not persist a provider request ID, so
the records cannot conclusively prove whether a different ledger or external
process was used. `assistance_required` is a routing recommendation, **not** an
API call. No provider was called for this investigation.

Read-only, source-free diagnostic output can be reproduced locally:

```sh
.venv312/bin/python -m backend.app.veim.diagnose --database storage/vizelune.sqlite3 --job JOB_UUID
```

## Engine audit

| Boundary | Existing evidence and limitation |
|---|---|
| E04 | `intelligence/workflow.py`, `knowledge.py`, `learning_profile.py`: structural blocks, lexical profiles and source links; no reliable intent or prerequisite inference. |
| E06 | `intelligence/director.py`, `decision/strategy.py`: bounded typed motion plus weighted capability selection; generic text is not a worked demonstration. |
| E07 | `orchestration/compiler.py`, `executor.py`: schedules prepared, allowlisted tasks; cannot invent missing operational input. |
| E08 | Tree-sitter syntax for supported languages; no runtime semantics. |
| E09 | Partial trusted built-in trace only; no arbitrary user code execution. |
| E10 | Ideal gates/counters with explicit state; not general simulations. |
| E11 | Bounded canonical mathematical trees; not free-form mathematical truth. |
| E12 | Typed visual states and timing; no generic algorithm animation compiler. |
| E21 | Structural and bounded domain checks, source and layout evidence; no universal semantic validation. |
| E22 | Bounded mapping correction followed by revalidation; cannot repair missing knowledge. |

## Architecture and boundaries

```text
source + separate instructions
  -> source spans / intent proposal
  -> source-only retrieval + educational blueprint
  -> capability evidence and deterministic checks
  -> E04/E06 review boundary -> E07 (future integration only)
  -> E21 evidence review -> E22 bounded correction + recheck
```

`backend/app/veim/` is isolated. `propose.py` supplies conservative rules;
`retrieval.py` retrieves only spans from the current blueprint; `capabilities.py`
maps requirements to the existing registry and distinguishes installation from
prepared inputs. `verification.py` checks bounded gate tables and static stack
traces without executing code. `quality.py` distinguishes evidence from
unverified semantics. `contracts.py` validates source partitions, objective
references and prerequisite cycles. A `proposed` blueprint is a draft, never
permission to render. Learner assumptions and misconceptions are not invented.

E04 can later consume evidence-linked concepts; E06 can propose teaching
requirements; E21 can compare actual rendered evidence against them. E07 remains
the sole executor, and E22 must revalidate corrections. Any future model output
must pass typed contracts and independent checks. The current Phase 7 provider
and budget ledger remain separate; this stage makes no AI requests.

## Dimensions and annotation

[contracts_v1.json](contracts_v1.json) contains the versioned schemas and all 60
dimension definitions, including type, allowed categories, role, subject scope,
evidence, dependencies and annotation instructions. The source is
`backend/app/veim/dimensions.py`. Text values are nonempty strings, category
lists contain nonempty allowed labels when an allowlist exists, integers are
nonnegative, and booleans are strict. Unknown and not applicable are explicit
states with no value. Known values require evidence. Record a reviewer and
source evidence; never infer learner traits. Independent verification is needed
for measured correctness and effectiveness.

Some dimensions overlap: use source-linked objectives as the primary label,
derive expected outcomes from them when possible, and separate factual checks
from structural logical checks. Do not train subjective quality, learner traits,
or measured outcomes from source text alone. Scene duration and density are
derived measurements, not independent prediction targets.

## Dataset and annotation guide

[seed_v1.jsonl](../../data/veim/seed_v1.jsonl) contains 49 original synthetic,
author-checked examples across 17 families and six subjects. No human expert
review is claimed. The material is dedicated under CC0-1.0. No private jobs or
provider outputs are training examples. Splits are 21 train, 12 validation,
12 test and 4 reserved acceptance examples. XOR and binary search remain
reserved. Families stay in one split; exact cross-split duplicates are rejected
and high token overlap is flagged. This cannot detect all paraphrases: reviewers
must group related concepts before assigning splits.

For each row, retain the exact source and license, label content versus
instructions, quote source evidence for each intended objective, choose the
primary teaching method and visual form, and list required capabilities.
Mark missing examples and failure categories. Record independent reviewer
identity or review record before setting `expert_reviewed`. Unknown learner
information stays unknown. Negative examples should include contradictions,
missing traces, unsupported requests and plausible but incorrect outputs.
Expand with licensed, independently reviewed examples before training.

## Baseline and limitations

[baseline_v1.json](baseline_v1.json) records per-example predictions and split
counts. The prototype gets intent 49/49, method and visual form 48/49, reference
span coverage 35/35, and instruction abstention 14/14. The missed method is a
mixed stack/comparison request. Capability labels match 35/35 content examples;
this measures requested capability names, **not execution readiness**. On the
held-out test the prototype gets 12/12 intent and method; the mapped legacy E04
profile gets 8/9 content methods. Legacy has no explicit intent classifier.
Across content examples the mapped legacy result is 24/35. The comparison maps
profile methods to seed labels; it is not a rendered-quality score. Span
coverage is structural and can overcount semantic coverage. Visual-form labels
are closely tied to the authored method labels, so these scores are not
independent measures of teaching quality.

The saved Luna-assisted XOR baseline had five scenes, ten source-bound choices
and 43 sampled signal checks. It was not rerun or scored on this seed; it is not
a comparable cross-subject classifier. Independent listening, factual review
and learning outcomes remain unmeasured.

```sh
.venv312/bin/python -m backend.app.veim.evaluate --check
.venv312/bin/python -m backend.app.veim.evaluate --write
.venv312/bin/python -m pytest -q tests/veim
```

Full verification: 438 backend tests passed, 2 skipped, with the existing
Starlette/HTTPX deprecation warning; 12 frontend tests passed. ESLint,
TypeScript and production build, schema drift checks, compilation and
`pip check` passed. The VEIM tests also validate seed and blueprint JSON against
the exported JSON Schemas. Python validators additionally enforce references
and dependency cycles that JSON Schema alone does not establish.

The check uses the installed local engine inventory; the recorded legacy results
may differ if dependencies change. The write command regenerates the two tracked
JSON artifacts. No provider is invoked.

## Hardware and model recommendation

Observed: Apple arm64, 16 GiB unified memory, about 21 GiB free, Python 3.12.16.
PyTorch 2.15.0 and Transformers 4.57.6 are installed; the current PyTorch
process reports MPS unavailable. Scikit-learn, PEFT and MLX are absent. No
weights were downloaded. Estimates below are planning estimates, not measured
training benchmarks:

* Keep deterministic rules and typed verification for hard constraints.
* First evaluate TF-IDF plus logistic regression for intent and method, then
  multi-label targets once independently reviewed labels exist. A small sparse
  corpus should fit in hundreds of MB and CPU minutes, depending on vocabulary.
* A 100M–1B parameter encoder needs roughly 0.2–2 GB for FP16 weights alone;
  activations, optimizer and runtime add substantially. Consider only after
  the classifier baseline and a separate weight/license review.
* LoRA reduces trainable parameters but still needs base weights and activation
  memory. On this machine, CPU training may be slow; do not assume GPU support.
  No large-model or paid training is authorized.

`train.py` is a local scaffold using scikit-learn and joblib. It refuses the
current seed because it lacks independent expert review. After review and an
approved local dependency installation, run:

```sh
.venv312/bin/python -m backend.app.veim.train --dataset REVIEWED.jsonl --output NEW_MODEL.joblib
```

The script fits only training families, reports separate validation/test counts,
and refuses to overwrite an artifact. Do not load untrusted joblib files. No
trained artifact or production model loader is included.

## V5 recovery

The [local recovery evaluation](recovery.md) records the failure diagnosis,
constrained decoding comparison and two synthetic narrated lessons. V5 remains
rejected; the sealed holdout and production planner are unchanged.

## Milestones

1. Commission independent review and expand family coverage toward 200–500
   examples; adjudicate disagreements and freeze held-out families.
2. Train the CPU baseline locally; measure per-class precision/recall, abstention,
   calibration and source/requirement coverage against rules.
3. Add verified domain adapters for stateful algorithms and explicit trace
   evidence, with safe bounded inputs. Revalidate before any production change.
4. Evaluate unseen topics, rendered coverage and independent learner review.
   Consider a small pretrained model only if the baseline demonstrates need.
5. Seek separate approval for production integration or weight downloads.
