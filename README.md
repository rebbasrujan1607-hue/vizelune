# Vizelune

**See. Understand. Beyond.**

Vizelune is an engine-first, LLM-on-demand platform for turning a mandatory pasted structured explanation into a visual explanation video. The local workspace accepts jobs and produces narrated MP4s for supported structured explanations.

## Current phase

**Phase 10 — Quality evaluation and optimization implemented for review.** The local worker checks source passages against executed manifests and narration scripts, measures stream timing, and reports limited deterministic checks. Educational accuracy and spoken meaning remain unverified. Architecture baseline: V3.3. Live AI calls are disabled; the $0.00151125 uncertain reservation remains unchanged. See the [quality report](docs/quality/verification.md), [pipeline guide](docs/generation/README.md) and [diagnostic status](docs/ai/README.md#live-verification-incident-2026-12-19).

See [architecture](docs/ARCHITECTURE.md), [API purchasing checkpoint](docs/API_CHECKPOINT.md), and [development progress](docs/DEVELOPMENT_PROGRESS.md).

The [vector motion upgrade](docs/motion/README.md) adds local, checked scene direction for supported gates, linear plots and stack traces. It is ready for visual review; subjective quality remains unverified.

The [cinematic direction experiments](docs/cinematic/README.md) add persistent
storyboard objects, camera and signal choreography, and an optional trusted
Manim adapter. The vector backend remains the default. A [live Luna direction
experiment](docs/cinematic/luna.md) records its validated storyboard, frame
review, cost and limits. The [creative intelligence upgrade](docs/cinematic/creative_intelligence.md)
documents the subsequent authored scene experiment and its bounded spending.
Live execution remains disabled by default.

The versioned Phase 3 interchange models, schema export and validation boundaries are described in [contract overview](docs/contracts/OVERVIEW.md). The local pipeline compiles these contracts into E07 tasks.

## Requirements

- Python 3.12. The official verified interpreter is 3.12.16 in `.venv312` (`/opt/homebrew/bin/python3.12` on the verification machine). The pre-existing Python 3.14 `.venv` is preserved and Git-ignored.
- Node.js compatible with the installed Vite version (Node 22.12+ recommended).
- SQLite, included with Python.
- FFmpeg, FFprobe, local fonts and the Kokoro model and dependencies for generation; see the [pipeline guide](docs/generation/README.md) and [engine setup](docs/engines/README.md).

## Setup

From the repository root on macOS/Linux:

```sh
python3.12 --version  # verified: Python 3.12.16
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements.lock
.venv312/bin/python -m pip install -r requirements-engines.txt
cd frontend
npm ci
```

The local database and uploads are created under `storage/` on first backend startup. They are ignored by Git. Configuration can be supplied through process environment variables:

- `VIZELUNE_STORAGE_DIR` — local storage root (default: repository `storage/`).
- `VIZELUNE_DATABASE_URL` — SQLite URL (default: `storage/vizelune.sqlite3`).

Live AI is disabled by default. Backend-only configuration and spending controls are documented in [AI infrastructure](docs/ai/README.md). No key is needed for local development or tests.

`requirements.lock` pins the fully verified Python dependency set; `requirements.txt` records the supported direct dependency ranges. `frontend/package-lock.json` pins the verified frontend dependency tree. The verified backend versions are FastAPI 0.168.0, Uvicorn 0.57.0, Pydantic 2.14.4, SQLAlchemy 2.1.10, python-multipart 0.0.34, Pytest 9.2.0, HTTPX 0.29.0, and Starlette 1.10.0. See [development progress](docs/DEVELOPMENT_PROGRESS.md) for the complete environment and verification record.

## Start the application

Start the backend in one terminal from the repository root:

```sh
.venv312/bin/python -m uvicorn backend.app.main:app --reload
```

Start the frontend in another terminal:

```sh
cd frontend
npm run dev
```

Open the Vite URL printed in the terminal (normally http://127.0.0.1:5173). Vite proxies `/api` and `/health` to FastAPI at http://127.0.0.1:8000. The API is configured for local development only.

## Input rules

The pasted explanation is mandatory; supporting files and instructions are optional. Text limits count Unicode code points. File-size limits use decimal bytes.

The frontend and backend both read the approved limits and extension allowlist from `shared/input_limits.json`.

| Input | Limit |
|---|---:|
| Explanation | 1,000,000 code points |
| Additional instructions | 10,000 code points |
| One attachment | 100,000,000 bytes (100 MB) |
| All attachments | 500,000,000 bytes (500 MB) |
| Attachment count | 20 |

Allowed extensions are `.pdf`, `.ppt`, `.pptx`, `.doc`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.txt`, `.md`, `.rtf`, `.csv`, `.json`, `.py`, `.java`, `.c`, `.cpp`, `.h`, `.hpp`, `.js`, `.jsx`, `.ts`, `.tsx`, `.html`, `.css`, `.sql`, `.go`, `.rs`, `.cs`, `.kt`, `.r`, `.m`, `.ipynb`, `.xml`, `.yaml`, and `.yml`. Extensions are case-insensitive. Executables, SVG files, and standalone archives are rejected. Files are accepted and stored only; uploaded code is never executed and uploaded HTML/JavaScript is never served as active content.

## API

- `GET /health` — health check.
- `POST /api/v1/jobs` — multipart fields `explanation`, optional `instructions`, and repeated optional `files`; returns HTTP 201 with a UUID and `status: accepted` after files and job metadata are persisted.
- `GET /api/v1/jobs/{job_id}` — returns persisted status, progress, timestamps, attachment metadata and a video URL when completed.
- `POST /api/v1/jobs/{job_id}/cancel` — requests cancellation.
- `GET /api/v1/jobs/{job_id}/video` — delivers the completed MP4.

Errors use `{"error":{"code":"...","message":"..."}}`. The API does not return local filesystem paths or expose stored files over HTTP.

## Tests and checks

From the repository root:

```sh
.venv312/bin/python -m pytest -q
cd frontend
npm test
npm run lint
npm run build
```

The backend tests use temporary SQLite databases and upload directories. The frontend tests cover rendering, Unicode counters, multipart API submission/status retrieval, attachment handling, and unsupported types.

Check the generated contract schemas without changing them:

```sh
.venv312/bin/python -m backend.app.contracts.export_schemas --check
```

See [contract specifications](docs/contracts/SPECIFICATIONS.md) for bundle validation and schema regeneration.

## Current limitations

- Local generation supports a bounded subset of structured explanations. Unsupported requirements can fail; structural validation does not prove factual accuracy. Supporting text and image selection is heuristic and subtitles are estimated.
- The worker does not resume interrupted jobs. Local subprocesses are not a security sandbox and disk monitoring is not a filesystem quota.
- Storage is local to this checkout and has no authentication or multi-user access controls. Keep the development server local.
- Local request-size limits are enforced while the ASGI server receives the body; the frontend also enforces the same approved input restrictions.
- `docs/API_CHECKPOINT.md` remains the required approval gate before any future paid API integration.
- The accepted Checkpoint D verification backlog is recorded in `docs/DEVELOPMENT_PROGRESS.md`: browser-based multi-file submission; dedicated mobile, tablet, and 1,448-pixel viewport checks; actual 100 MB and 500 MB uploads; maximum-length browser performance; and the retained Starlette TestClient warning. File signatures are not malware detection.

## Development progress

- Phase 1: completed.
- Phase 2: completed and approved for local development; Checkpoints A–E approved.
- Phase 3: completed and approved; seven specification families, 14 schemas and five synthetic examples verified.
- Phase 4: completed and approved at experimental maturity; see [engine experiments](docs/engines/README.md) and [verification](docs/engines/verification.md).
- Phase 5: completed and approved for closure; see [Decision Engine](docs/decision/README.md) and [evaluation](docs/decision/evaluation.md).
- Phase 6: completed and approved at experimental maturity; see [orchestration guide](docs/orchestration/README.md).
- VEIM reliability work remains experimental and local only; see the [reliability report](docs/veim/reliability_v4.md).
- Phase 7: offline provider infrastructure implemented for review; live inference requires separate authorization. See [AI infrastructure](docs/ai/README.md).
- Phase 8: internal Intelligence Core planning and offline verification implemented for review. See [Intelligence Core](docs/intelligence/README.md).
- Phase 9: local multimedia pipeline implemented and verified for supported examples; final developer review pending. See [pipeline verification](docs/generation/README.md).
- Phase 10: quality evaluation and local optimizations implemented for review. See [quality methodology](docs/quality/README.md).
- Product-first teaching composition: see the [benchmark, limitations and reproduction guide](docs/quality/product_first.md). Live direction did not produce a verified final video in this evaluation.

Run the prepared, local narrated demonstration from the repository root after installing the optional tools and model described in the [experiment guide](docs/engines/README.md):

```sh
.venv312/bin/python -m experiments.orchestration_demo
```

This developer demonstration exercises the isolated orchestration experiment. Use `python -m experiments.multimedia_demo` with the project environment for the application job workflow.

Run the synthetic decision demonstrations with `.venv312/bin/python -m experiments.decision_demo`. They produce plans only.

## Phase 4 experiments

The optional experiments use the Phase 3 contracts and remain separate from the application API. Setup, commands, capability limits and licensing are in [the experiment guide](docs/engines/README.md). Generated assets and models stay under ignored local storage.

Future phases follow architecture approval, continuous implementation and comprehensive verification, then final review and closure.
