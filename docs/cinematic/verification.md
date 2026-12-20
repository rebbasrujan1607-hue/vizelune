# Cinematic upgrade verification

## Local XOR benchmark

The original local job's explanation and instructions were read without modifying the source record. The normal generation runner produced a 1920×1080, 30 fps H.264/AAC MP4 lasting 85.767 seconds. The output is kept in ignored local storage:

`storage/cinematic_review/videos/a9e01c9c-06bc-41e9-a198-2928dc26f722/video.mp4`

The matching report is `storage/cinematic_review/a9e01c9c-06bc-41e9-a198-2928dc26f722.json`. The sampled contact sheet and full-size frames are in `storage/cinematic_review/xor_final/`. These artifacts are local and are not part of the commit.

The five source checklist objectives map to scenes: definition, expression, all truth-table rows, input changes, and the comparison application. None were marked unresolved. The plan and script mappings do not establish that every objective is taught effectively. The Boolean checks cover the canonical states; decoded-frame sampling checked 53 signal rings across 19 frames with no mismatches. This is not exhaustive pixel verification. Sampled layout checks found no text bounds or overlap violations.

The run took 107.453 seconds wall time: planning 0.029 s, execution 100.445 s and delivery 6.950 s. The largest child peak RSS was about 2.62 GB on this Mac; this is a maximum, not simultaneous total memory. The local speech worker accounts for the large peak. FFprobe reported equal audio and video stream durations. FFmpeg measured mean audio volume −25.9 dB and peak −2.4 dB. Eighteen silence intervals were at least 0.5 s below −45 dB. Two phrase anchors were used; subtitle timing otherwise relies on local model predictions. Pronunciation, pacing and teaching effectiveness have not been independently assessed.

## Regression and review

- Python 3.12: 350 backend tests passed, 2 skipped. The existing Starlette TestClient deprecation warning remains.
- Frontend: 12 Vitest tests passed; ESLint, TypeScript and production build passed.
- Schema drift, Python compilation, dependency consistency and Git whitespace checks passed.
- The AND circuit, affine graph and stack trace rendered locally. Vector and Manim comparison clips and measurements are in `storage/cinematic_review/probes/`. The comparison sheet is `storage/cinematic_review/renderer_comparison.png`.
- `storage/cinematic_review/creative_comparison.png` compares a deterministic storyboard with a synthetic SDK fixture. Both preserve the same verified motion and object identities. It is not evidence of live AI quality.

The approved UI and public API were unchanged. Scene transitions are composed within scenes; arbitrary animation, full cross-scene compositing and precise word alignment remain unsupported. Independent review of the actual video is still required before accepting its cinematic or educational quality.

## Financial boundary

No live inference request was made: the verification process had no `OPENAI_API_KEY`. Project permissions and real model access therefore remain unverified. Public pricing was checked against the [official pricing page](https://developers.openai.com/api/docs/pricing?context-length=short&latest-pricing=standard); a listing does not establish inference access. No model was used, no tokens were billed, and new API expenditure was $0. The $0.10 upgrade cap remains available. The prior $0.00151125 reservation remains uncertain and unchanged; the local $3 cumulative ceiling has $2.99848875 remaining after that hold. Actual provider billing for the prior uncertain request remains unknown.
