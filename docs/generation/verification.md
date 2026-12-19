# Phase 9 verification

Implementation is ready for developer review. Phase 10 has not started.

## Local end-to-end demonstrations

The local HTTP demonstration submitted each job, polled its persisted status and downloaded its MP4 through the delivery endpoint. Outputs are in ignored `storage/phase9_final/videos/<job_id>/video.mp4`; the demonstration database and `results.json` are in the same output root. Each video contains H.264 video at 640 × 360 and 24 fps, plus AAC audio. FFprobe and a full FFmpeg decode checked the final files.

| Example | Job ID | Video seconds | Elapsed seconds | Scenes | Objectives |
|---|---|---:|---:|---:|---:|
| Programming | f284ee38-2afd-47d5-996a-e075d2e72c91 | 11.417 | 13.181 | 2 | 2 |
| Digital gate | 9bd3d3b2-07cf-42e0-bf52-255a8dff64e0 | 7.083 | 7.103 | 1 | 1 |
| Mathematics | e7c50b2c-36d9-447b-bd7f-44c987df86a0 | 3.375 | 7.107 | 1 | 1 |
| Science | 68063db5-7fbc-4653-911b-2fd486609669 | 8.250 | 8.110 | 1 | 1 |
| Mixed text and image | 1b28741f-c86c-4354-b6b5-21c1a86125d3 | 12.167 | 14.198 | 2 | 2 |
| Prerequisite mind map | 9a56ea9c-8016-4336-8e84-19f3f3c3ada2 | 10.800 | 27.329 | 2 | 2 |
| Numeric graph | 7e5eb574-cd8e-4b64-a368-85f7898e1333 | 6.805 | 21.229 | 1 | 1 |

All seven had planned coverage and no recorded unresolved objectives. This measures the planner's coverage of these synthetic inputs, not independent factual verification. The mixed job selected one supporting text block and one source image. A separate browser submission reached completed status and displayed the download link for job `1bfbe5fb-49f6-4381-af00-e677be91eae0`.

Observed peak individual worker RSS ranged from 41.0 to 47.3 MB across the demonstrations. This is not total process-tree memory: child Kokoro, FFmpeg, Node and browser processes are excluded. Times are single local runs and include polling; they are not throughput guarantees.

## Checks

- Python 3.12: 284 backend tests passed, including local media tests; one existing Starlette HTTPX deprecation warning remains.
- Frontend: 12 Vitest tests passed; ESLint, TypeScript and production build passed. Schema drift, Python compilation, dependency consistency and Git whitespace checks passed. Pip reported a non-writable cache directory and disabled caching.
- Tests cover lifecycle, cancellation and restart, unsupported inputs, typed task compilation, graph limits, output delivery and normalization. Existing suites cover input limits, security, contracts, planning, orchestration and disabled live inference.
- A mixed-renderer test initially revealed incorrect video duration when copying streams with different time bases. Delivery now normalizes frame rate, time base and audio before joining and checks final stream durations. A regression test uses two different source time bases.

## Limits and cost

Subtitles are estimated, voice quality has not been subjectively assessed, and visual spot checks do not establish professional alignment or accessibility. Arbitrary physical simulation, code execution and authored animation are unsupported. Source matching is heuristic; implicit objectives and contradictions can escape detection. Interrupted jobs are failed on restart, not resumed. Subprocesses are not a security sandbox and storage monitoring is not a strict quota. No production readiness or universal educational correctness is claimed.

No paid API requests were made in Phase 9. The existing ledger still has one uncertain reservation of $0.00151125 with no settled cost; it was not changed or reconciled.
