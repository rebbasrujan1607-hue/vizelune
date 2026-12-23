# VEIM reliability experiment

This is a local, experimental workflow. V3.3, the approved interface, E01–E24,
contract 1.0.0, the XOR acceptance baseline and the financial ledger are unchanged.
Test 2 remains paused. No model training, external inference, paid services or
production integration are part of this experiment.

See the [verification report](verification_v4.md) for measured results and
limitations, including the distinction between model generation and preflight.

## Architecture and boundaries

* **Understanding** selects intent, concept and misconception evidence from
  locally indexed source fragments. The pinned Qwen model generates a typed
  plan; the compiler resolves indices to actual source spans. An optional
  conservative preflight returns `needs_content` for instruction-only sources,
  preserving the request without inventing evidence. This is an abstention,
  not a generated lesson.
* **Pedagogy** selects observable outcomes, methods, visual forms, prerequisites
  and capability requirements. The model's choices are proposals, not facts.
* **Compiler** assigns IDs, checks source membership and prerequisite order,
  maps capabilities and preserves unresolved requirements. A single optional
  retry supplies the validation error to the model. An optional final retry on
  rejected benchmark cases is bounded to three total attempts. It never edits a bad source
  reference into a valid one. Instruction-only inputs need content, not invented
  evidence. A valid blueprint can still require review or preparation.

MLX LM exposes logits processors but the installed version has no native JSON
Schema generation interface used here. This experiment therefore uses bounded
JSON generation (512 tokens per attempt, greedy decoding), strict Pydantic
validation and bounded repair attempts. This is not grammar-constrained
decoding. Raw model text is never executed.

## Evidence and failure audit

[failure_audit_v4.json](failure_audit_v4.json) replays the saved synthetic
generations, with paths and failure stages per case. The 68 main cases contain
40 validated, 16 draft-schema and 12 source/relationship failures. The seven
extra capability cases add two validated, two schema and three relationship
failures. All eight separate semantic probes failed draft validation. The saved
outputs parse as JSON: no truncation was established from this evidence.
Invalid enums and scalar `depends_on` values account for schema failures;
non-exact quotes, quotes spanning instructions/content, and invalid prerequisite
indices account for relationship failures. Details can overlap within a case.
The original model selected the required capability on one of seven probes;
the six misses are listed in `benchmark_v3.json`. The rules identify explicit
requests but do not establish that the required inputs are prepared.

`semantic.checks` distinguishes source linkage and ordered references from
factual truth, visualization correctness and educational effectiveness.
Exact text checks for repetition, missing examples and simple contradictions
are limited. Independent factual and learner review are still needed.

## Review and holdout

`data/veim/review_v4/review_queue.jsonl` contains the 99 training and 40
validation candidates, their original source and reference blueprint, claims
and verification status, teaching rationale, visualization and capability
requirements. Mechanical checks, author checks, AI assistance and independent
expert decisions are separate fields. All independent decisions are pending.
Review in family order or use the recorded priority; record evidence and
corrections before approving any row. XOR and Binary Search remain excluded.

The 24-case, 12-family holdout in `data/veim/sealed_v4/` is encrypted and has
hashes in its manifest. The key is stored separately in the owner's ignored
`storage/veim/sealed_v4/` directory, never in Git. Do not evaluate it during
development. The author of the synthetic cases has seen the labels, so this
is a sealed development holdout, not an independently blind expert test.
Transfer key custody to an independent reviewer before final model selection.

## Experimental lessons and limitations

`operations.py` compiles explicitly supplied, bounded data into typed state
events for search, ordering, queue consumption and numeric progressions.
No user code, model code or source text is executed. The semantic plan must
request a sequence and its visualization; the model selects teaching emphasis
and exact source concepts used in narration. Free-form model outcomes are not
narrated as facts. The trusted operation supplies the
actual state transitions, not the model. Missing capabilities prevent rendering.
The renderer displays the external target separately, reveals a found position
only after comparison, and distinguishes active, sorted, consumed and inactive
regions. Local speech and event reasons determine hold lengths. Decoding checks
identity, active-range and source-highlight markers at event boundaries.
It does not verify spoken accuracy, every intermediate frame, or learning.
In the synthetic ordering plan, the model claimed the second pass swapped 3
with 7; replay shows it swaps with 6. The free-form outcome is retained for
review but excluded from narration and display. Narration uses source-linked
concepts and checked state transitions instead.

## Training readiness

The [pilot configuration](qlora_pilot.yaml) has `train: false` and intentionally
points to a nonexistent reviewed dataset. Mask prompt tokens; only assistant
completion tokens contribute to loss. Use the pinned 4-bit base, rank 8 on
Q/V projections in the last four layers, batch size one and gradient
checkpointing. The in-memory probe attaches untrained adapters only; it never
creates an optimizer or saves weights. Activation/optimizer memory during
training remains unmeasured. Before any separately authorized pilot, review
the data, pin environment and seed, check storage, record checkpoints and
validation metrics, and retain the untouched base for rollback. Never select
models on the sealed holdout. No training was started.

## Reproduce locally

Use new output paths; the model must already exist and pass its hash check.
These commands do not download models or contact a provider:

```sh
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.semantic_run \
  --model storage/veim/models/qwen3-4b-2507-4bit \
  --mode benchmark --indexed --repair --preflight --output /tmp/veim-new-benchmark.jsonl
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.semantic_run \
  --model storage/veim/models/qwen3-4b-2507-4bit \
  --mode lessons --indexed --repair --output /tmp/veim-new-lessons.jsonl
.venv312/bin/python -m backend.app.veim.lesson_video \
  --run /tmp/veim-new-lessons.jsonl --output-dir storage/veim/new_lessons
.venv312/bin/python -m backend.app.veim.lesson_audit \
  --directory storage/veim/new_lessons --report /tmp/veim-lesson-audit.json
.venv312/bin/python -m backend.app.veim.training_readiness \
  --model storage/veim/models/qwen3-4b-2507-4bit --report /tmp/veim-readiness.json
```

The video step requires local macOS `say`, FFmpeg and Pillow. MLX GPU access
requires a host context with Metal. Keep at least 12 GiB free. The optional
`--probe-lora` attaches adapters in memory without training. Existing local
model and runtime setup is documented in [pretrained_v3.md](pretrained_v3.md).

The [review package](../../data/veim/review_v4/manifest.json) is not a training
authorization. `semantic_preview.jsonl` is a mechanical conversion for review,
not an approved training split. Its mapping checks do not verify truth.
