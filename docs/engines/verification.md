# Phase 4 verification

## Outcome

The 17 selected engines were exercised locally using synthetic, developer-controlled inputs. All produced successful experimental outputs. Phase 4 is completed and approved for closure at experimental maturity: 15 verified, E02 and E17 partially verified. The public API still accepts and stores jobs with generation unavailable.

### Capability status and one-run timings

Times are wall-clock seconds from the final demonstration, not throughput guarantees. A single small fixture was used; startup costs and machine load affect these numbers.

| Engine | Status | Actual output / limitation | Seconds |
|---|---|---|---:|
| E02 | Partially verified | PDF page text, slide text, Markdown and raster OCR; DOCX paragraph test. Legacy Office and full layout unsupported. | 0.1263 |
| E03 | Verified | Structured sections, source catalog and keyword matches; no inferred relationships. | 0.0002 |
| E15 | Verified | Resized PNG with original metadata and provenance; crop and invalid bounds tested. | 0.0021 |
| E08 | Verified | Syntax nodes and line ranges; tests cover Python, Java, C and C++. No semantic resolution. | 0.0033 |
| E09 | Verified | Actual trace and stdout from the fixed trusted fixture; other code rejected. | 0.0233 |
| E10 | Verified | Gate truth table, counter and flip-flop events; ideal logic only. | 0.0001 |
| E11 | Verified | Exact derivative; tests also cover simplify, solve, integrate, evaluate and sample. | 0.3931 |
| E12 | Verified | Real Remotion animation MP4; graph interpolation and movement exercised in render tests. | 4.1924 |
| E13 | Verified | Graphviz mind map SVG from explicit tree edges. | 0.1814 |
| E14 | Verified | Directed diagram and numeric graph SVGs. | 0.1624 |
| E16 | Verified | Escaped HTML with highlighted code and KaTeX MathML. | 0.2130 |
| E17 | Partially verified | Real local Kokoro WAV; one English voice. Naturalness and pronunciation have no formal listener assessment. | 6.1017 |
| E18 | Verified | SRT and WebVTT from prepared text; timing is estimated. | 0.0008 |
| E19 | Verified | Resolved manual composition with visual, narration and subtitle tracks. Only one narration track is supported. | 0.0003 |
| E20 | Verified | Measured WAV duration, frame alignment and decoded visual marker. | 0.0820 |
| E21 | Verified | Deterministic checks with evidence; no general factual or educational assessment. | 0.0300 |
| E23 | Verified | Real H.264/AAC MP4; FFprobe properties and full FFmpeg decode passed. | 10.7121 |

The numeric graph alone took 0.0005 s. Verified means the bounded experiment and its defined acceptance checks passed, not production readiness.

## Actual outputs

The complete [run report](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/report.json) contains structured outputs, contract envelopes, asset metadata, timings and relative paths. In particular, extracted blocks, syntax results, math and simulation results are in the report. Local generated files are ignored by Git and are recreated by the demo.

- [Narrated MP4](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/73587faf26dd442fafa3d353d7e5379a.mp4): 640×360, 24 fps, H.264 video 5.583333 s, AAC audio 5.589 s, 275,280 bytes.
- [Narration WAV](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/6318a0c7e4534fdfa9f6d53bc4a0833a.wav): 24 kHz mono, 5.575 s.
- [Animation](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/3bdeaddf39274d989670fb1716e92902.mp4), [mind map](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/8805dbb445004b739ef820b549a27392.svg), [diagram](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/352450cc876149fbabe24ab7d1d08539.svg).
- [Trace](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/11419e8d731c435894164e3e5ec33e17.json), [screen content](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/0898cb0ac3754222be03d7f44d108137.html), [SRT](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/0123a675a15b4afca31d03225bd3d0a3.srt), [WebVTT](../../storage/experiments/run_111844afdd72413c885ec745ef40fa0b/f0444a5d09c445fc93f8364ef460ada9.vtt).

The manually specified counter demonstration used the Phase 3 synthetic bundle, actual counter states, original diagram, screen text, local voice and estimated subtitles. The purple marker was intended at 2,787,500 µs and detected in the decoded video at 2,791,667 µs: +4.17 ms for that visual marker only. This does not establish complete speech synchronization. The experimental video does not demonstrate autonomous video generation or production-ready multimedia quality. Voice worker peak RSS was 1,683,718,144 bytes; measured RMS was 0.0481 and peak amplitude 0.3703. The Python parent high water mark was 69,697,536 bytes; it excludes child processes. RSS is cumulative, not a per-engine allocation measurement.

## Verification commands

Executed with Python 3.12.16 on macOS ARM64, Node 26.13.1 and npm 11.20.0:

```sh
VIZELUNE_MEDIA_TESTS=1 VIZELUNE_KOKORO_MODEL="$PWD/storage/experiments/models/kokoro" .venv312/bin/python -m pytest -q
.venv312/bin/python -m experiments.demo --render --model storage/experiments/models/kokoro
.venv312/bin/python -m compileall -q backend tests experiments
.venv312/bin/python -m pip check
.venv312/bin/python -m backend.app.contracts.export_schemas --check
git diff --check
cd frontend
npm test -- --run
npm run lint
npm run build
```

Backend: 127 passed, no skips with media and voice enabled. The pre-existing Starlette HTTPX deprecation warning remains; HTTPX 0.29.0 is retained. Frontend: 10 passed; lint and TypeScript production build passed. Schema check matched all 14 exports. Dependency check and Python compilation passed. Pip warned that its shared cache was not writable and disabled caching.

## Boundaries and future work

The approved UI, API, database, input limits, Phase 3 schemas, examples and engine registry remain unchanged. No paid API or external model service was used. Local model downloads and native dependencies were approved separately. The approved 24-engine registry remains the architecture source of truth.

E02 extraction coverage remains incomplete. E17 subjective voice quality remains unassessed. Subtitle timings remain estimated where applicable. Document parsers and native tools are not a hardened hostile-file sandbox. Code execution is limited to a fixed project fixture. Remotion licensing and GPL components require review before distribution. Phase 5 is not authorized; a future Decision Engine can evaluate these explicit capability results and limitations after separate authorization.

### Acceptance checklist

- [x] All 17 selected engines exercised with real local operations.
- [x] Existing contract envelopes, assets, timelines and validation results used.
- [x] Five synthetic contract domains exercised through knowledge organization.
- [x] Manual narrated MP4 created, decoded and measured.
- [x] Backend, frontend, schema, compilation, dependency and Git whitespace checks run.
- [x] Public API, UI, database schema, input limits and contract schemas preserved.
- [x] No paid API integration or expenditure.
- [x] Final developer approval granted for Phase 4 experimental closure.
- [ ] Phase 5 awaits separate developer authorization.

Closure commit: `feat: implement Vizelune Phase 4 specialized engine experiments`.
