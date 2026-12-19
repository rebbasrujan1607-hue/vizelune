# Phase 9: local multimedia pipeline

The existing job API accepts a pasted explanation and optional supporting files and instructions. A single local worker queues the job, selects supporting material, runs the Phase 8 Intelligence Core and Phase 5 planner, and compiles the selected capabilities into the existing E07 execution graph. E07 runs allowlisted adapters; scene videos are checked, joined and decoded before delivery. No external inference is called.

## Workflow and API

- `POST /api/v1/jobs` retains the multipart fields and HTTP 201 acceptance response. A generated job then moves from `accepted` to `queued` to `processing` and finally `completed`, `failed` or `cancelled`. Terminal states cannot transition. Existing Phase 2 records without generation output are not replayed.
- `GET /api/v1/jobs/{id}` returns the persisted status, stage, progress and, on completion, a relative video URL. Progress reflects completed tasks and stages, not predicted time.
- `POST /api/v1/jobs/{id}/cancel` requests cancellation of an active local job.
- `GET /api/v1/jobs/{id}/video` serves only the completed job's MP4. Uploads and internal artifacts are never served.
- Scene plans, objective coverage, source references, task validation and execution metrics are stored with the job output. An unresolved plan fails explicitly; structural validation does not establish factual or educational correctness.

## Supported scope

Primary text is retained verbatim in SQLite. The local planner uses structured sections and bounded blocks; scenes show source text, with syntax coloring for code, E10 tables for supported ideal digital gates, and E11 results for supported polynomial expressions. Explicit prerequisite mind maps and numeric graphs (for example `Graph: (0, 1), (1, 2)`) use the existing diagram renderer. Narration uses the local Kokoro model. Subtitles are estimated from audio duration, not speech aligned.

Supporting text is selected only when the filename matches the explanation and a text block shares at least two terms with a primary block. E02 supports text-layer PDF, DOCX, PPTX, TXT and Markdown; E15 can display a uniquely matched image. Unmatched or unsupported resources are noted. This heuristic does not establish relevance or complete extraction. The primary explanation remains the authority. Additional instructions needing semantic interpretation, unsupported simulations, animations and code execution are not silently fulfilled. No uploaded program is executed.

The renderer supports up to 16 scenes, 600 narration characters and 1,200 visual characters per scene, with local font and layout limits. Unsupported or unresolved plans fail rather than being labeled complete. These limits apply to generation, not the approved input acceptance limits. Explicit markers can identify unsupported requests; implicit requests may not be detected reliably. General physical simulation, code execution and authored animation are not supported by this pipeline. This is not universal semantic understanding.

## Local operation

Use Python 3.12 in `.venv312`, the locked dependencies, FFmpeg and FFprobe, and the locally installed Kokoro model described in [engine experiments](../engines/README.md). Diagram rendering also requires the existing Remotion setup. Install dependencies and model assets before running; the pipeline does not download models.

```sh
.venv312/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd frontend
npm run dev
```

For reproducible local HTTP demonstrations (no paid requests):

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.multimedia_demo --case all
```

Outputs and the demonstration database are under ignored `storage/phase9_demos/`. The script starts and stops its own loopback API, submits real multipart jobs and downloads completed videos through the delivery endpoint. Override the output directory with `--output`. The local database and uploaded files are private; keep the server bound to loopback.

## Operational limits

One worker runs at a time with eight queued slots. E07 limits task concurrency, attempts and runtime; final assembly checks the 500 MB output ceiling. Runs use private job directories and clean temporary assets on normal failure or cancellation. Restart marks interrupted jobs failed instead of resuming them. Subprocess isolation is not a security sandbox, and disk monitoring is not an enforced filesystem quota. Hard crashes can leave temporary files requiring local inspection. Local deployment has no authentication or production isolation.

The Phase 7 provider and ledger remain separate. Phase 9 does not enable live AI, invoke enrichment, change budgets or reconcile the existing uncertain $0.00151125 reservation. No paid API requests are made by the pipeline.
