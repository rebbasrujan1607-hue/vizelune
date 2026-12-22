# Generalization closure: normal job workflow

V3.3, E01–E24, contracts 1.0.0, the UI and public job API are unchanged.
This is a structural and rendered-state verification for the tested lessons.
It does not establish a new subjective score or universal teaching quality.

## What changed

The earlier recommended artifact used authored grouping and reviewed narration;
the generic candidate repeated scenes. The normal job path now recognizes the
existing checked, structured gate lesson and groups consecutive source passages
by their roles. It derives the script from those passages and verified Boolean
behavior, keeps the checklist as metadata and retains source/objective links.
Unknown material or unsupported structures fall back to the existing path.
The gate circuit adapter uses one identity per input and checked branch wiring.
E12 schedules every worked case and reveals its output and equation on the same
case clock. E21 checks the planned order against the source-derived plan.

The normal job manager can use an operator-provisioned private, exact-source,
single-use grant. The grant binds the request digest and Luna model to the
existing budget ledger. Public job fields cannot enable paid execution. Without
the grant and explicit live setting the workflow stays local; attachments do not
trigger this creative path. Luna's typed choices influence object timing and
emphasis, camera, transitions and strategy within the checked scene geometry.
They do not replace the source script or logical states. No authored plan or
replay flag is used for the acceptance submissions.

## Evidence

The original submission was read from the existing job's source and submitted
to `POST /api/v1/jobs` in an isolated application database. The harness polled
the normal status endpoint and fetched `GET /api/v1/jobs/{id}/video`. It used
the normal job manager, planner, orchestrator and renderer. The paraphrase used
the same endpoints without live inference. Both completed with five scenes,
ten source passages linked to five requested objectives, no unresolved entries,
and structural validation passed. The automatic adapter produced `gate_rule`,
`gate_circuit`, `gate_table`, `gate_step` and `gate_compare`. The original's
worked cases were 00→0, 01→1, 10→1, 11→0. Its application scene compared
equal and different inputs. The reports retain semantic correctness as
unverified and do not transcribe speech.

| Result | Original | Paraphrase |
|---|---|---|
| Elapsed generation | 72.171 s | 67.842 s |
| Decoded samples / signal checks | 16 / 43 passed | 16 / 43 passed |
| Direction | Live Luna, validated | Local only |

Original artifact: `storage/generalization_closure/original-72f5c1fe-b66b-4841-ac30-fd359ffcb0ff/videos/6b759939-b2de-41cb-b5c1-fa3262c98dbc/video.mp4`.
FFprobe: H.264/AAC, 1920×1080, 30 fps, 76.300 s, 11,784,803 bytes; stream end
drift 0.0 s. Beside the run are `generation-report.json`,
`baseline-comparison.png` and `worked-cases.png`. The paraphrase is under
`storage/generalization_closure/paraphrase-ab36a16d-222c-4001-ad02-e3f968ce6069/`.
Media and source-bearing reports remain ignored by Git.

The final original report records ten source-bound Luna choices. Recompiling the
local base and applying those recorded choices changed: scene 1 objects and
strategy; scene 2 camera and transition; scene 3 camera, objects and strategy;
scene 4 camera and objects; scene 5 camera, objects, transition and strategy.
These are bounded visual changes, not independent evidence of semantic accuracy.
The contact sheet compares sampled frames, not matched timestamps or a new
independent rating. The previous 81/90 rating cannot be assigned to this video
without independent review and listening.

The 85.70 s file is the earlier guided artifact
`storage/general_creative_review/videos/48a61332-cc53-4050-a1db-1f34478fbf39/video.mp4`.
The 85.266667 s report refers to a different file,
`storage/general_creative_review/videos/c3d71aad-9b6c-4574-a91c-de2e22c21814/video.mp4`.
Both durations were checked with FFprobe; the files were not interchangeable.

## Spending and checks

Four individually authorized Luna requests were made while correcting successive
render defects; no SDK retries or other models were used. Each had a $0.00994875
conservative reservation below its $0.015 ceiling. All four settled:

| Attempt | Input | Output | Reasoning within output | Estimated USD |
|---|---:|---:|---:|---:|
| 1 | 3296 | 625 | 146 | 0.00113605 |
| 2 | 3296 | 618 | 141 | 0.00034223 |
| 3 | 3296 | 618 | 129 | 0.00034223 |
| 4 | 3296 | 650 | 181 | 0.00035823 |

Total new estimated usage cost $0.00217874; cumulative upgrade $0.03103509;
remaining upgrade authorization $0.06896491. These are ledger estimates from
provider usage, not billing invoices. The separate historical $0.00151125
uncertain reservation remains untouched; no new reservations remain outstanding.
The temporary grant was removed and live execution was disabled after the run.
No key is stored in the repository or reports.

Python 3.12: `.venv312/bin/python -m pytest -q` — 425 passed, 2 skipped, one
existing Starlette HTTPX deprecation warning. Frontend `npm test` — 12 passed;
`npm run lint` and `npm run build` (including TypeScript) passed. Schema
`python -m backend.app.contracts.export_schemas --check`, `python -m compileall -q
backend experiments tests`, `python -m pip check` and `git diff --check` passed.
The video checks used `python -m experiments.verify_cinematic_video REPORT VIDEO
--gate xor` in the project environment.

For an offline paraphrase run:

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.generalization_closure --paraphrase
```

Use `--local-original` for the original source without a provider call. The
`--prepare` / `--original` path is for an authorized operator only; a consumed
approval ID cannot be reused. Never place credentials in command arguments or
files. Do not reissue a live grant merely to reproduce the video.

## Limits

The adapter recognizes bounded, structured gate lessons with mapped objectives;
unrecognized content uses the existing general compiler. Circuit expansion is
specialized to exclusive gates. It does not provide general circuit synthesis.
The paraphrase was rendered locally; live direction was tested on the original.
Captions and narration are segment based, not acoustically aligned. Frame samples
and source links cannot prove every pixel, spoken phrase, factual assertion or
educational outcome. Independent viewing and listening are still needed to
compare quality against the accepted baseline. Test 2 was not started.
