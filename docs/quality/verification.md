# Phase 10 verification report

## Scope and result

The local workflow was evaluated on seven Phase 9 examples and eight additional lesson cases. Seven examples and four lessons produced playable narrated MP4s; four deliberately invalid or unsupported lessons failed explicitly. This is evidence for these fixtures, not a general accuracy certification. Phase 10 is ready for developer review. Vizelune is not production ready.

## Comparable local runs

The table compares an initial Phase 10 run of the existing implementation with a run after the changes. Times are elapsed HTTP submission to terminal status, rounded by the one-second polling interval; each is a single run. They are not the historical Phase 9 timings or guaranteed performance. All outputs used 640 × 360, 24 fps H.264 and AAC.

| Case | Initial s | Updated s | Video s | Objectives / source passages | Sampled OCR recall |
|---|---:|---:|---:|---:|---:|
| Programming | 14.122 | 13.149 | 11.417 | 2 / 2 | 0.938 |
| Digital electronics | 7.065 | 8.110 | 7.083 | 1 / 1 | 1.000 |
| Mathematics | 7.074 | 7.091 | 3.375 | 1 / 1 | 1.000 |
| Science | 8.079 | 8.103 | 8.250 | 1 / 1 | 1.000 |
| Mixed | 14.218 | 14.204 | 12.167 | 2 / 3 | 1.000 |
| Mind map | 26.201 | 14.240 | 10.792 | 2 / 2 | 1.000 |
| Numeric graph | 20.176 | 8.112 | 6.792 | 1 / 1 | 1.000 |

The initial and updated suites took 98.10 and 74.30 seconds of wall time respectively. macOS time reported 84.95/71.70 seconds user CPU, 16.59/11.01 seconds system CPU and 1,853,636,608 bytes maximum RSS for both. This is process-level reporting, not aggregate memory across all concurrent workers. Static mind-map and graph panels no longer start a browser renderer per scene; the graph progressively reveals the supplied points. No source passages were removed. Differences on individual short jobs include normal timing and polling variation.

Updated planning took 0.0058–0.0121 s per job, execution 6.77–13.14 s and delivery 0.15–0.26 s. Summed narration task wall time was 4.95–10.78 s, versus 0.33–0.77 s for render manifests; summed tasks may overlap and should not be added to elapsed time. Narration initialization remains the main cost. Per-capability engine and wall times are stored in each job report.

The raster/encode spot benchmark used the same 8.25 s audio and four synthetic visual frames: 640 × 360 took 0.035 s raster + 0.147 s encode (118,383 bytes); 1280 × 720 took 0.050 s + 0.327 s (162,422 bytes). This is not a full pipeline or complex-scene benchmark. The default resolution remains unchanged.

## Coverage and accuracy

All 10 objectives and 11 source passages in the seven demonstrations matched original source ranges, executed render manifests, narration scripts and caption text. These are distinct checks; they do not prove that a viewer heard or understood the material. The OCR column averages per-passage word recall from three sampled frames per scene, excluding the caption band. OCR is approximate, especially for code and punctuation; it is not a semantic or speech check. The contact sheet was visually inspected for layout, code, graph and caption placement. Text-only scenes remain visually sparse. No human listening or educational effectiveness study was performed.

The digital example passed an independent ideal Boolean table check and the supported explicit input/output claim check. Python structure checks compare AST locations without executing source; the programming demonstration used Java, for which source locations were checked, not runtime behavior. Polynomial coefficient verification passed for the supported simplification. Numeric graph points matched the supplied data. General science claims, implicit dependencies, Java runtime behavior and semantic correctness remain unverified. Unsupported expressions are not certified by the polynomial check.

The additional HTTP workflow cases produced:

| Case | Result | Elapsed s | Scenes / objectives |
|---|---|---:|---:|
| Short stack | Completed | 7.106 | 1 / 1 |
| Stack lesson | Completed | 21.295 | 3 / 3 |
| Longer code and mathematics | Completed | 53.609 | 8 / 8 |
| Hybrid with text and image attachments | Completed | 15.183 | 2 / 2 |
| Contradictory statements | Failed as expected | 1.020 | — |
| Unsupported 3D simulation | Failed as expected | 1.038 | — |
| Incorrect AND output | Failed as expected | 7.110 | — |
| Missing prerequisite | Failed as expected | 1.045 | — |

The incorrect gate claim was detected before delivery; a later preflight check moves this failure earlier. Lesson durations and scene counts follow the source rather than a fixed duration. The lesson run preceded the final visual layout adjustments. Contradiction detection covers explicit patterns, not arbitrary contradictions.

## Audiovisual evidence

FFprobe found matching final audio/video stream durations at reported precision in all seven demonstrations. FFmpeg decoded delivered videos and measured mean volume from −26.8 to −25.8 dB and peaks from −8.6 to −2.8 dB; silence intervals of at least 0.3 s below −45 dB are recorded in the local metrics. This does not establish intelligibility or absence of perceptual distortion.

Kokoro predicted token timings were used in these runs. Exact text matching and monotonic bounds are required; otherwise captions fall back to proportional timing. These are not measured acoustic word boundaries. Caption intervals are checked for overlap and scene bounds; the delivery check allows two 24 fps frames plus one 24 kHz AAC packet for end drift. A separate timing sample measured 3.600 s narration, 87 video frames (3.625 s), 25 ms scene padding and caption frame intervals [7,58] and [58,84]. Human assessment of pronunciation, pacing and technical terminology remains pending.

## Reliability and security

Tests exercise concurrent admission, cancellation, invalid inputs, engine failures, timeouts, delivery validation and job specific cleanup. The browser submitted a local explanation, displayed the actual completed job and exposed its MP4 link. The demo client also fetched each completed video over the delivery endpoint. Restart cleanup marks interrupted jobs failed and removes identified temporary directories; it does not resume work or automatically identify every orphan.

No uploaded code is executed. Existing subprocess restrictions are not a security sandbox; disk monitoring is not a hard quota and strict memory isolation is absent. Local service operation is not authenticated or suitable for public exposure. The model router remains disabled for live inference; the local budget ledger still held the unchanged $0.00151125 uncertain reservation. No paid requests or purchases were made for Phase 10. That reservation is not an actual verified charge.

### Remaining limitations by severity

| Severity | Finding |
|---|---|
| Blocker for broad educational use | No independent general factual or pedagogical verification; structural, script and sampled OCR evidence cannot establish accurate learning outcomes. Unsupported objectives must remain explicit. |
| Blocker for public deployment | No security sandbox, authentication, hard filesystem quota, strict memory isolation or durable resumable recovery. Keep the service local. |
| High | Narration quality and acoustic alignment need human review; predicted or proportional captions are not word aligned. |
| Prototype constraint | 360p output, sparse text scenes, limited domain adapters and selective source parsing. Higher resolution needs full workload testing. |
| Maintenance | Starlette TestClient deprecation warning remains with the approved HTTPX dependency; pip reported an unwritable cache but dependency consistency passed. |

## Verification commands and results

Python 3.12.16, with local media tests enabled and live inference disabled:

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  VIZELUNE_MEDIA_TESTS=1 VIZELUNE_KOKORO_MODEL="$PWD/storage/experiments/models/kokoro" \
  .venv312/bin/python -m pytest -q
.venv312/bin/python -m backend.app.contracts.export_schemas --check
.venv312/bin/python -m compileall -q backend experiments tests
.venv312/bin/python -m pip check
git diff --check
cd frontend
npm test -- --run
npm run lint
npx tsc -b
npm run build
```

Backend: 291 passed, 0 failed, 0 skipped; one Starlette warning. A sandboxed attempt had 290 passes and one Remotion loopback permission failure; the complete run with loopback permission passed. Frontend: 12 passed; lint, TypeScript and build passed. Schema drift, compilation, dependency consistency and whitespace checks passed. The media test needs local browser/loopback access.

## Artifacts and reproduction

Local ignored artifacts: `storage/phase10_baseline/results.json`, `storage/phase10_final/results.json`, `storage/phase10_final/quality_metrics.json`, `storage/phase10_final/quality_samples.png`, `storage/phase10_lessons/results.json` and `storage/phase10_resolution/results.json`. The results files identify individual `videos/<job_id>/video.mp4` files. SQLite job reports retain objective evidence and stage metrics. These generated files are not committed.

See [reproduction instructions](README.md). For the resolution spot check, run `.venv312/bin/python -m experiments.resolution_benchmark <local-narrated-mp4>`. Use new output directories for independent runs. Phase 10 does not authorize Phase 11 or live inference.
