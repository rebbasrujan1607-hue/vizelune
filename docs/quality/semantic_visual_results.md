# Semantic visual boundary: verification

## Confirmed causes and correction

The [previous experiment](controlled_visual_experiment.md) showed that the
underlying compositor could render authored diagrams while the model-facing
proposal failed. The old Qwen adapter required word indices and links within
one sentence. The Luna adapter conflated labels with identity and required both
labels verbatim in one evidence string. Its schema allowed coordinates that the
renderer later rejected. Its compiler blocked movement of linked nodes and
excluded open path morphs even where the renderer supported them.

The new [intent contract](semantic_visual_intent.md) resolves stable passages,
separates entity and instance identity, uses explicit coordinate spaces and
resolves relative placement locally. Connected outlines are recalculated during
rendering. The private direction path can carry the new intent; no public
endpoint or paid inference is enabled. No existing specialized adapter was
replaced.

## Offline replay

The [replay audit](semantic_visual_replay.json) records normalizations and
rejections against the unchanged saved proposals. Neither of the two Luna
scenes nor any of the 12 Qwen reproduction attempts was eligible for rendering.
The Qwen captures are local reproductions of the earlier failures, not recovered
original outputs. The opportunity-cost proposal lacks a required dynamic action
and does not establish its typed links or narration. The surface-tension
proposal includes ambiguous entity labels and a path outside its declared
normalized space; it also lacks verifiable relationship and narration evidence.
No individual plan was rewritten. Compare the earlier authored
[opportunity cost](../../storage/controlled_visual/controls/opportunity-cost.mp4)
and [surface tension](../../storage/controlled_visual/controls/surface-tension.mp4)
controls, which are not model output.

A separate authored test fixture exercised the new moving connection and
rectangle-to-diamond morph. Its [manual control video](../../storage/semantic_visual/manual_control/manual_control.mp4)
is 2.47 s, H.264/AAC, 1920×1080 at 30 fps. Preview and 41 sampled layout checks
reported no issues. This is a mechanics check, not an educational quality score.

## Fresh local Qwen

One attempt per source, pinned local Qwen, temperature zero, maximum 1,800
output tokens. The [diagnostic outputs](semantic_visual_qwen_diagnostics.json)
and [frozen output](semantic_visual_qwen_frozen.json) preserve the raw text.
No retries or model-assisted corrections were made.

| Input | Result | Evidence |
| --- | --- | --- |
| Opportunity cost | Rejected | JSON parsed, but cue 0 exceeded the 60-character bound. Independently, the four term references selected occurrence 1 where the quoted passage occurred once; labels were paraphrases without reviewed aliases. |
| Surface tension | Rejected | Reached 1,800 output tokens with an unterminated JSON string. The incomplete plan cannot be evaluated for semantic correctness. |
| Frozen watershed | Rejected | The implementation was frozen before choosing the input. Object 0 was a polygon without required geometry; object 1 used the unsupported `line` shape. |

The diagnostics used 1,559 and 1,800 output tokens, respectively; the frozen
case used 1,059. Measured generation times were 77.3, 86.1 and 59.7 s. None
produced a model video. These results show continuing instruction and
representation failures, not successful autonomous educational generation.

## Limits

Source grammar is intentionally narrow. Paraphrase and multi-passage
entailment need an independent trusted review; no such review was supplied to
Qwen. The compiler does not independently verify source facts or infer
scientific simulation. It checks sampled geometry and structural objective
references, not educational effectiveness or speech alignment. Layout repair
is limited to two alternative placements for automatic objects. Straight
connections cannot route around obstacles. No independent viewing or listening
assessment was performed. A post-freeze diagnostic also found that repeated
instances of one entity whose IDs share the same final underscore segment
collide in the existing storyboard text IDs; use distinct final segments.
The compiler rejects the collision rather than merging the instances.

## Verification and cost

The backend suite passed 551 tests, with 3 skipped and the existing Starlette
HTTPX deprecation warning. The frontend suite passed 12 tests; ESLint,
TypeScript, production build, Python compilation, dependency consistency and
both schema drift checks passed. The focused semantic-intent suite passed 14
tests. The existing XOR application regression completed in 67.61 s, with
5/5 matched source/script/caption rows and the checked gate tables passing.
The 61.63 s result is in
`storage/universal_visual/xor-regression-a44a18c6-3db3-4f0d-bba1-0b8b1e31bdd8/`.
Those checks do not establish subjective teaching quality.

No paid requests, model downloads or training occurred. The budget ledger
remained at $0.03371631 settled for the upgrade and $0.00151125 uncertain for
the historical test. The uncertain reservation was not changed.
