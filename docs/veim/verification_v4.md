# VEIM reliability verification

## Results and scope

The 68 inspected cases are regression data, not a pristine holdout. The
[model-only report](model_only_v4.json) and [routed replay](hybrid_v4.json)
compare the same saved synthetic outputs with the original Qwen, TF-IDF and
rules baselines. Routing is an **offline replay**: the model was actually run
on all 75 cases (100 local generation attempts, 10,878 generated tokens).
The preflight would abstain on 19 instruction-only cases, seven of them
capability probes; the replay retains model results on the other 56. It would
have needed 62 attempts, not 100. No external provider was used.

| System | Intent | Method | Visual form | Capability exact match |
|---|---:|---:|---:|---:|
| Rules | 100.0% | 77.9% | 79.4% | 89.7% |
| TF-IDF | 67.6% | 27.9% | 33.8% | 70.6% |
| Original Qwen | 55.9% | 38.2% | 27.9% | 44.1% |
| Routed hybrid | 94.1% | 42.6% | 45.6% | 80.9% |

Denominators include all 68 cases; labels are synthetic reference judgments.
Rules share conventions with the labels, and the rules baseline is mapped to
the reference categories. These are decision-agreement measures, not learner
outcomes. The model alone compiled 56/68; the routed replay validated 65/68
(95.6%), including 12 main-set `needs_content` abstentions. Only 41/68 had a
content blueprint without unresolved flags. A valid structure does not mean a
complete lesson. The 95% structural target is met only with abstentions counted;
the content-generation target is not established. Three routed cases failed
validation. A third bounded retry on four rejected model cases, including one
capability probe, fixed none; [retry evidence](../../data/veim/evaluation_v4/final_retry_evidence.jsonl)
is separate from the two-attempt results.

The prior placeholder prompt, replayed with current validation and preflight,
produced 66/68 structural passes but zero content blueprints without unresolved
flags. The source-specific prompt is retained for its better explicit outcome
quality, not its structural score. Both are development comparisons, not a
blind model-selection result. Raw synthetic outputs are in
`data/veim/evaluation_v4/`.

All seven explicit capability probes were identified by deterministic checks;
this is not seven model detections or evidence that those capabilities were
prepared. Four prerequisite links matched on the semantic probes, but zero of
four expected misconceptions matched; six of eight probes compiled. The
remaining two failed validation. Factual correctness, semantic completeness and
educational effectiveness require independent review. Lexical coverage checks
cannot prove that every learning objective was understood.

## Narrated lessons

Four local videos cover search, selection ordering, queue consumption and an
idealized doubling model. Arithmetic was not rendered because the semantic
plan did not supply the required sequence visualization. No generated code was
executed. The [lesson evidence](lesson_evidence_v4.json) records plans, traces,
narration and objective links; [independent decoding](lesson_audit_v4.json)
checks 68 event boundaries and 785 marker samples, plus audio presence and
duration. Video hashes, frame counts and audio energy were checked. These checks
do not verify every frame, spoken accuracy, factual claims or learning outcomes.
The ordering plan included an incorrect free-form swap claim, which is excluded
from the narrated and displayed path. The model selected the teaching emphasis
and source concepts; explicit operation parameters supplied the trusted states.

## Training and regression

The [readiness report](qlora_readiness_v4.json) records an in-memory untrained
rank 8 Q/V attachment on the last four layers: 327,680 parameters, 1,310,720
bytes of arrays, peak MLX allocation 2.266 GB during the probe. The 139-row
semantic preview spans 402–484 tokens; the prompt prefix matched in all rows,
with no empty completions or sequences over 1,024 tokens. No optimizer, training
or adapter save occurred. Training activation and optimizer memory are unknown.
All 139 rows remain pending independent review. The 24-case encrypted holdout
has not been evaluated; its author is not an independent reviewer.

Python 3.12.16: 472 passed, 2 skipped, one existing Starlette/HTTPX warning.
Frontend: 12 passed; ESLint and TypeScript/Vite production build passed.
Schema drift check, compilation, both environment `pip check` runs and
`git diff --check` passed. Existing JSON Schema validation tests ran in the
backend suite. Test 2 remains paused. No paid API, deployment, model download or
training was performed; the financial ledger was not opened or modified.
