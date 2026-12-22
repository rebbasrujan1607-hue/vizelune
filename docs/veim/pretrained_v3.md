# VEIM pretrained benchmark and trace capabilities

Experimental, local only. V3.3, E01–E24, contract 1.0.0, the approved UI and
the accepted XOR baseline remain unchanged. No model is loaded by the
application. Test 2 remains paused. No paid requests, training, or deployment
occurred; the financial ledger was not changed.

## Model and machine

On this Apple arm64 Mac: macOS 27.2.1, 8 logical CPUs, 16 GiB unified memory,
Python 3.12.16. MLX Metal was available in the host execution context; a
sandboxed process may not have GPU access. About 17 GiB remained free at
verification. The isolated runtime is pinned in
[requirements-veim-mlx.lock](../../requirements-veim-mlx.lock): MLX 0.33.0,
MLX LM 0.32.2, Transformers 5.27.1. Both environment dependency checks passed.

The authorized [MLX community model](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit)
is pinned to `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b`, Apache-2.0.
Its model card identifies the [Qwen upstream](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)
and MLX LM conversion; the config specifies 4-bit, group size 64. The exact
upstream conversion revision was not independently established. The repository
metadata listed 2,278,972,236 bytes; the selected files total 2,278,969,697
bytes. The safetensors SHA-256 is
`2a73c6c248601ab904e035548abd8e6abb65ea27dcb5f342fb0a8910eb44173f`.
The fetcher pins file hashes and rejects linked files or an unexpected
revision/license. The environment occupied about 507 MiB and the model about
2.13 GiB on disk, within the 5 GiB allocation and above the 12 GiB free floor.
No alternative model was downloaded. Inference checks local hashes and disables
remote model code.

## Results

Fixed prompt, greedy decoding, maximum 640 generated tokens, no concept-specific
prompt tuning. The Pydantic draft compiler requires exact source quotes,
in-range dependencies and a valid blueprint; successful compilation still
means **needs review**, not factual correctness. Invalid drafts count as wrong.
The frozen fresh set is separate from training and tuning; family grouping
reduces known leakage but cannot exclude all semantic overlap.

| Cohort | Valid blueprints | Qwen intent / method | TF-IDF intent / method | Rules intent / method | Mapped E04 method |
|---|---:|---:|---:|---:|---:|
| Original test | 7/12 | 50.0% / 58.3% | 58.3% / 25.0% | 100% / 100% | 8/9 |
| Expanded test | 24/36 | 66.7% / 30.6% | 66.7% / 33.3% | 100% / 63.9% | 8/24 |
| Fresh holdout | 7/16 | 37.5% / 37.5% | 81.2% / 12.5% | 100% / 87.5% | 7/14 |
| Acceptance | 2/4 | 50.0% / 50.0% | 50.0% / 50.0% | 100% / 100% | 2/2 |

Classifier denominators include all rows; E04 is mapped only on content rows.
Rules and synthetic labels share conventions, giving rules an advantage. E04
mapping is not a rendered-quality score. The prior Luna experiment addressed
different creative scenes and cannot be scored as a comparable classifier.
Full per-example predictions, precision/recall/F1, failures and capability
evidence are in [benchmark_v3.json](benchmark_v3.json); example compiled
blueprints and a rejected example are in [qwen_samples_v3.json](qwen_samples_v3.json).

Across the 68 main rows, 40 blueprints validated. Rejections included 16 draft
schema failures and 12 source/relationship failures. Source quote coverage was
7/9, 22/24, 10/23 and 2/2 respectively; literal span matching can overcount
conceptual coverage. Of seven additional explicit capability probes, Qwen
identified the required capability on one, TF-IDF on none, and the rules on
seven. Registry checks separately mark missing prepared inputs: a capability
name is not permission or proof of execution. Eight separate semantic probes
all failed draft validation, with 0/4 prerequisite links and 0/4 quoted
misconceptions matched; no general semantic conclusion follows. See
[semantic_v3.json](semantic_v3.json).

The 75 main and capability requests took 544.2 seconds excluding 1.90 seconds
of model loading: 21,233 prompt and 11,604 generated tokens, 21.3 generated
tokens/second end to end including prompt processing. Peak MLX allocation was
2.775 decimal GB and peak process RSS 1,827,766,272 bytes; these are different
measurements, not additive. Separate semantic probes and one smoke run are
excluded from those totals. Timing and memory depend on host load.

## Dataset and training recommendation

The 217 existing rows yield 99 training and 40 validation candidates after
holding out tests/acceptance and excluding 12 rows: six weak annotations and six
related stack/queue rows crossing splits. Nine row labels were revised only
for V3; earlier datasets and reports remain unchanged. Train has 15
author-checked and 84 unreviewed rows; validation has 7 and 33 respectively.
None is independently expert-reviewed. The manifest records exclusions,
corrections and hashes. Chat JSONL and full source-linked references live in
`data/veim/blueprints_v3/`; [dimension_targets_v3.json](dimension_targets_v3.json)
maps all 60 dimensions to proxies, deterministic checks, human evidence or
untrained fields. Unknown and not-applicable remain distinct.

Do not train on these labels as if they were ground truth. First obtain
independent review and broader family coverage. A possible **unrun** MLX
quantized-base LoRA pilot (not a measured QLoRA training result) is:

```yaml
model: storage/veim/models/qwen3-4b-2507-4bit
data: data/veim/blueprints_v3
train: false
fine_tune_type: lora
num_layers: 4
batch_size: 1
max_seq_length: 768
grad_checkpoint: true
mask_prompt: true
learning_rate: 0.00001
lora_parameters: {rank: 8, dropout: 0.0, scale: 20.0}
```

The observed inference memory suggests a small pilot may be feasible, but
gradients, activations and optimizer state add memory. Measure peak memory
with a short separately approved pilot before expanding; no training was run.
Keep held-out XOR and Binary Search cases out of training.

## Bounded execution evidence

`trace.py` validates stable IDs, up to 12 ordered elements, three named pointers,
half-open active ranges, comparisons, swaps, movement and source-line anchors,
with at most 100 events. Counts describe the given trace, not asymptotic
complexity. E08 syntax parsing is separate from E09 declarative replay; no
source is executed. E12 renders state, E20 schedules fixed event holds, E21
decodes marker pixels, and E22 can correct one comparison only with subsequent
render validation. The experimental source-linked trace guard rejects text-only
or unlinked evidence. These adapters are not registered with the production
executor and do not authorize execution from model output.

Three trusted fixtures generated silent H.264 videos:

| Fixture | Duration | States | Pixel checks |
|---|---:|---:|---:|
| Sequential scan | 4.2 s | 7 | 91 |
| Selection sort | 16.8 s | 28 | 588 |
| Queue consumption | 7.8 s | 13 | 169 |

All are 1280×720, 15 fps in
`storage/veim/trace_demos_v3_final/` (ignored). The
[trace report](trace_demo_v3.json) includes fixture data, hashes, timings,
syntax evidence and FFprobe metadata. The renderer shows state and pointer
movement; marker checks cover event boundaries, not OCR, between-frame
semantics, narration or teaching effectiveness. Source lines are display data;
fixtures are not inferred programs. No general algorithm compiler or
complexity proof is provided.

## Reproduction

Use the project Python 3.12 environment and its existing VEIM dependencies.
Before a model install, check the 5 GiB combined allocation and 12 GiB free
floor. Only the pinned candidate is authorized:

```sh
python3.12 -m venv .venv-veim-mlx
.venv-veim-mlx/bin/python -m pip install -r requirements-veim-mlx.lock
.venv312/bin/python scripts/veim_fetch_model.py
.venv312/bin/python scripts/veim_fetch_model.py --download
.venv-veim-mlx/bin/python -m pip check
```

The fetcher requires network access; inference itself is local. Use new output
paths because evidence files are created exclusively. On macOS with Metal
access:

```sh
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.pretrained --output storage/veim/new_run.jsonl
env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VIZELUNE_ENABLE_LIVE_AI=0 \
  .venv-veim-mlx/bin/python -m backend.app.veim.pretrained --supplement --output storage/veim/new_semantic.jsonl
env PYTHONPATH=.venv312/veim-deps:. .venv312/bin/python -m backend.app.veim.benchmark_report \
  --run storage/veim/new_run.jsonl --tfidf storage/veim/smoke_v2_verified.joblib --report /tmp/veim-report.json
.venv312/bin/python -m backend.app.veim.semantic_report --run storage/veim/new_semantic.jsonl --report /tmp/veim-semantic.json
.venv312/bin/python -m backend.app.veim.dataset_v3
.venv312/bin/python -m backend.app.veim.trace_demo --output-dir storage/veim/new_trace_demos --report /tmp/veim-traces.json
```

Raw inference evidence is in ignored `storage/veim/benchmark_v3/`. The report
loads only the hash-verified local TF-IDF artifact; do not load untrusted
joblib files. Run the established backend/frontend checks as described in the
project README. The existing Starlette/HTTPX warning remains. No inference
output is trusted as factual evidence or sent to the production workflow.

## Verification

The complete Python 3.12 backend suite passed 450 tests with 2 skipped and the
existing Starlette/HTTPX deprecation warning. Frontend Vitest passed 12/12;
ESLint, TypeScript (`tsc -b` in the production build), Vite build, schema
drift, VEIM check, compilation, both `pip check` runs and Git whitespace
checks passed. The three trace videos passed 848 decoded marker checks.
These tests do not establish subjective teaching quality or general model
reliability.
