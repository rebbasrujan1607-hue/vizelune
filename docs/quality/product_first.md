# Product-first educational composition

## Scope and audit

This is a bounded development evaluation, not acceptance of cinematic or teaching
quality. The approved UI, public job contract, V3.3 engine registry, and accepted
XOR artifact are unchanged. Formal Test 2 remains paused. V5 is not loaded.

The accepted XOR work combined a checked circuit, coherent worked cases, and
source grouping (`intelligence/gate_teaching.py`, `logic_scene.py`). Its reported
81/90 is an earlier assessed visual/educational result; narration was unassessed.
The later trace experiments (`veim/trace_render.py`) checked operations but used
separate experimental layouts. The normal pipeline often selected source excerpts
or text scenes for examples, and a planned source link did not prove that a visual
or spoken explanation reached the viewer. The affine continuity experiment in
`intelligence/recovery_direction.py` was opt-in. These differences explain why
technical success alone did not deliver the same teaching experience.

The normal E04/E06 path still starts with source-linked planning. E06 now selects
checked local gate decomposition, explicit signal labels, bounded search traces,
and related affine graph continuations when the source supports them. E07 owns
execution; E12 compiles the existing typed storyboard; E17 uses local Kokoro;
E19/E20 assemble and time the media; E21 checks source/script/manifest evidence
and bounded domain state. E22 remains the existing correction boundary. No new
logical engine, arbitrary execution, model training or public paid route was added.
Educational, pedagogical, creative and execution decisions are coordinated by the
existing planner and adapters; they are not four independently trained models.

## Supported improvements and limits

- NOR/NAND circuit construction uses the verified OR/AND intermediate and NOT.
  Explicit `A/B/Y represents ...` definitions can label subsequent nearby gate
  examples. The same adapter serves both complemented gates.
- Explicit bounded integer lists and targets in a named linear/sequential search
  compile to trusted replayed comparisons. The pointer, result, code outline and
  comparison-count graphic use that trace. No pasted program is executed.
- An explicit affine equation can carry into nearby source passages about its
  intercept, slope and stated physical endpoint. Explicit numeric point claims
  and contradictory bounded search outcomes are rejected when recognized.
- Instruction-only requests now ask for source content rather than narrating the
  instruction. Unrecognized statements retain the existing fallback. There is no
  general factual verifier, natural-language proof system, or automatic knowledge
  enrichment. The graph and search recognizers are deliberately narrow.
- Directed scenes now apply the validated focus, motion and transition to the
  final storyboard, including complemented circuits. Guidance cannot change
  checked logical values. Source-linked evidence records distinguish scene
  objects and script/caption matches from independently checked pixels or meaning.
  A source match in a manifest is not evidence of educational fulfillment.

## Reproduction

From the repository root, with the documented local voice, FFmpeg and renderer
dependencies installed:

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 .venv312/bin/python -m experiments.product_first_benchmarks --case nor-gate --case negative-slope --case linear-search --case nand-transfer --case search-transfer
.venv312/bin/python -m experiments.product_first_review storage/product_first/REPLACE_WITH_RUN_ID
.venv312/bin/python -m experiments.verify_cinematic_video storage/product_first/REPLACE_WITH_RUN_ID/nor-gate-report.json storage/product_first/REPLACE_WITH_RUN_ID/nor-gate.mp4 --gate nor
```

The benchmark posts ordinary synthetic explanations to the application job API,
polls status, and retrieves the delivered MP4. It supplies no scene plans. Each
run has distinct filenames, reports and a temporary local database under ignored
storage. `product_first_review` checks selected decoded graphics against expected
geometry; it does not establish semantic correctness or listen to speech.

## Review and limitations

The three benchmark videos and transfer files are listed below. All use native
1920×1080, 30 fps, H.264/AAC. Frame contact sheets are local review artifacts.
No external AI was used for the final local videos.

Final local run: `storage/product_first/c1d1435b-291f-4e40-8564-e6d127036abb/`.

| Video | Duration | Scenes | Source/script/caption rows matched | Generation | Planning / execution / delivery |
| --- | ---: | ---: | ---: | ---: | ---: |
| `nor-gate.mp4` | 52.733 s | 6 | 6/6 | 66.103 s | 0.054 / 61.806 / 4.224 s |
| `negative-slope.mp4` | 51.400 s | 5 | 5/5 | 60.526 s | 0.019 / 56.466 / 4.036 s |
| `linear-search.mp4` | 72.733 s | 5 | 5/5 | 73.100 s | 0.019 / 67.512 / 5.562 s |

`nor-gate-contact.png`, `negative-slope-contact.png` and
`linear-search-contact.png` are sampled frame sheets in the same directory.
`review.json` records FFprobe metadata, peak audio levels and worker memory.
Stream end drift was 0 s for all three. NOR passed 67 decoded signal checks in
22 frames; slope passed 17 sampled graphic checks in 12 frames; search passed
10 in 10 frames. These color and geometry samples cannot verify every frame.
The first generic slope/search scenes have source excerpts rather than verified
visual demonstrations. The reported rows match source, script and caption
manifests; they do not establish semantic completeness.

The summed narration task wall times were 35.83 / 30.70 / 33.14 s and render
task times 20.58 / 21.46 / 30.46 s respectively. Tasks overlap, so sums are not
wall-clock stages. Peak voice worker RSS was approximately 2.1–2.8 GB; whole
system peak and CPU time were not measured. Audio peaks were 0.743 / 0.920 /
0.546, not evidence of intelligibility. Vector construction runs inside render
tasks and has no separate asset-generation timer.

`nand-transfer.mp4` and `search-transfer.mp4` in the same directory use the
unchanged local adapters with different source text and values. The original
NAND transfer was rerun after the final directed-scene correction at
`storage/product_first/1bade7f4-05ea-44d7-8e3f-20dc1f311b69/nand-transfer.mp4`;
its 43 decoded signal checks passed in 14 sampled frames. The original
XOR comparison sheet is `storage/product_first/baseline-xor-contact.png`.
Its checked circuit and worked cases are visually similar in structure to the
new gate output; the search and slope introductions remain less visual. No
new 81/90 comparison score can be inferred from these sampled frames.

Sampled contact sheets show NOR's OR/NOT circuit, table and alarm labels; slope's
points, rise/run triangle and bounded tank interval; and search's moving index,
match/no-match cases and code outline. Introductory fallback scenes remain text
heavy, and search code typography and pacing need further review. Sampled visual
checks do not certify every transition, visual collision, source claim or the
full teaching narrative. Narration is locally synthesized; caption timing is
segment estimated, not word aligned. Subjective voice quality and a full human
educational review remain unassessed.

### Common rubric

| Dimension | Evidence and status for these three videos |
| --- | --- |
| Conceptual accuracy / 20 | NOR truth states, affine arithmetic and bounded search traces checked in their supported scope; prose claims remain unverified. |
| Explanation / 20 | Narration scripts and sampled frames reviewed for structure only; teaching effectiveness unassessed. |
| Graphics / 20 | Sampled diagrams, graph and array visible; subjective score unassessed. |
| Animation / 15 | Sampled state changes and graph markers checked; continuity and aesthetic score unassessed. |
| Narration / 10 | Local audio streams and peak levels measured; intelligibility and pacing unassessed. |
| AV sync / 10 | Stream durations and segment cues checked; word alignment unverified. |
| Completeness / 5 | Source/script/caption matches counted below; semantic objective completion unverified. |

No defensible total out of 100 or comparable score against the historical 81/90
is available without an independent review. Do not treat source rows as a score.

## Financial controls

Two separately authorized, single-use Luna requests used the existing provider
and ledger with SDK retries disabled. The first reached local rendering but failed
because a contextual gate scene lacked the required checked visual. That boundary
was fixed. The second settled with no retained validated direction; the generic
job failure did not preserve the exact validation error. No final video can be
attributed to either response. Live access was disabled and no further request
was made. The offline test verifies the direction-to-storyboard path using a
synthetic brief, not a live model result.

| Request | Input | Output | Reasoning (included in output) | Estimated cost |
| --- | ---: | ---: | ---: | ---: |
| First | 2,130 | 505 | 171 | $0.00078455 |
| Replacement | 2,130 | 414 | 80 | $0.00022857 |

New estimated spend: $0.00101312 of the $0.02 phase ceiling. The cumulative
upgrade ledger is $0.03204821 of $0.10, leaving $0.06795179. The historical
$0.00151125 uncertain `live_test` reservation remains unchanged and separately
counted in global controls. These are ledger estimates, not independently
verified provider invoices. There are no outstanding new reservations.

## Verification

Python 3.12: `.venv312/bin/python -m pytest -q` passed 490 tests, with 3 skipped
and one Starlette warning. Frontend `npm test -- --run` passed 12 tests;
`npm run lint`, `npx tsc -b --pretty false`, and `npm run build` passed.
Schema `--check`, `compileall`, `pip check`, and `git diff --check` passed.

The existing Starlette/HTTPX deprecation warning remains. A short instruction-only
job was submitted locally and failed with a request for source content. Transfer
cases use a different gate and a paraphrased search with different values; no
implementation changes were made to optimize those inputs. No private data,
weights, generated media or local databases are committed.
