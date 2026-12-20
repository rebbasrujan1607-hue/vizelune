# Live Luna direction experiment

This experiment used the Phase 7 Responses adapter and durable ledger for three
single-use, authorized `gpt-6-luna` requests: a structured smoke test, a
source-linked storyboard, and a review of four decoded stills. SDK retries were
disabled; no tools were enabled and `store=False` was set. No public route enables
live inference. The credential was loaded from the local Keychain for the
request processes only. Live execution is disabled by default.

| Request | Input | Output | Reasoning included in output | Estimated USD |
|---|---:|---:|---:|---:|
| Smoke | 315 | 113 | 61 | 0.00008800 |
| Storyboard | 2,274 | 1,311 | 310 | 0.00122355 |
| Frame review | 758 | 830 | 608 | 0.00049080 |
| Total | 3,347 | 2,254 | 979 | 0.00180235 |

The $0.10 upgrade cap has $0.09819765 remaining. The previous $0.00151125
reservation remains uncertain and unchanged; it is accounted for separately in
the global ledger. These are reconciled estimates from provider usage and
configured prices, not an independently checked invoice. The global $3 ceiling
has $2.99668640 remaining at the time of this run.

## How direction affects the video

Luna received the supported primitive catalog and scene summaries. The local
validator requires exact source/objective references and accepts only typed
strategy, focus, composition, choreography and narration choices. The trusted
renderer applies these to camera framing, signal emphasis, circuit construction,
comparison layout and short teaching cues. Original narration and verified gate
states remain intact. Eight of ten compiled scenes changed in objects, camera
or narration compared with the deterministic baseline. The circuit uses
progressive construction; the application scene uses a spatial comparison.
Model text never becomes executable code.

The frame review identified a partially visible formula and small labels. A
longer completed-circuit hold was added and the video was rerendered locally
without another inference. The review also misread a partial OR gate state;
still images do not establish motion, spoken quality or full lesson coverage.
The model's review is advisory, not a substitute for deterministic checks or
independent viewing.

## Verified local result

The final local render is under
`storage/cinematic_review/luna/videos/e17b322b-871a-474a-9035-43ae555e2683/video.mp4`.
It is H.264/AAC, 1920×1080 at 30 fps, 101.1 seconds. Both streams report
101.1 seconds. The run took 116.897 seconds: 0.031 planning, 108.187 execution
and 8.661 delivery seconds. The earlier deterministic benchmark was 85.767
seconds long; the directed narration changes duration, so this is not a controlled
speed comparison.

The report records ten structural objectives mapped to scenes with none unresolved;
these correspond to the five requested lesson themes. The independent decoder
sampled 19 frames and passed 53 signal checks. This verifies sampled states, not
every frame or the semantic accuracy of spoken teaching. The final frames and
baseline comparison are in `storage/cinematic_review/luna/final_frames/` and
`storage/cinematic_review/luna/final_baseline_vs_luna.png` respectively.
`final_review_frames.png` contains four representative stills. The live review
preceded the final hold correction and is not a review of the entire final video.

The visual input was a metadata-free PNG bound to the approval digest. The
provider adapter accepts it only for Luna quality review and reserves a
conservative image-token allowance. The review cannot assess audio, motion or
the entire truth table from those four stills.

## Reproduce locally

```sh
.venv312/bin/python -m experiments.luna_cinematic_lesson --source-job YOUR_LOCAL_JOB_UUID --quote
.venv312/bin/python -m experiments.luna_cinematic_lesson --source-job YOUR_LOCAL_JOB_UUID --render-saved
.venv312/bin/python -m experiments.verify_cinematic_video REPORT.json VIDEO.mp4 --gate xor
.venv312/bin/python -m experiments.luna_visual_review --job RENDER_UUID --quote
```

`--render-saved` uses the locally saved validated direction and checks its
settled ledger record. It makes no API calls. Live modes require a separately
authorized, single-use approval and a securely supplied credential; the fixed
approval IDs for this experiment have already been consumed. Generated videos,
frames, direction and ledger files stay under ignored `storage/`.

The renderer uses the existing SVG/resvg, Pillow, FFmpeg and Kokoro path; Manim
remains an optional trusted adapter. The result is not a guarantee of premium
quality. Caption timing remains segment based, narration needs listening review,
and frame sampling cannot verify every visual or educational claim.
