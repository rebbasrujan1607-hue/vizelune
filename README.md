# Vizelune

See. Understand. Beyond.

An engine-first, LLM-on-demand audiovisual explanation platform. A pasted structured AI explanation is mandatory; reference documents and user instructions are optional. The system chooses appropriate visualization techniques, verifies supported technical behavior, and produces a complete narrated video.

## Phase 1: local foundation

This starter contains a minimal FastAPI health endpoint, a test and architecture decisions. It does not generate videos or call AI APIs yet.

Prerequisites: Python 3.12 (approved baseline), Node.js LTS, Git, VS Code. SQLite ships with Python. Install other tools when needed. From the repository root:

### macOS/Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn backend.app.main:app --reload
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Visit http://127.0.0.1:8000/health and http://127.0.0.1:8000/docs.

## Next milestones

- [ ] Verify local tools and runtime versions.
- [ ] Create private GitHub repository and push foundation.
- [ ] Initialize React + TypeScript + Vite frontend.
- [ ] Establish scene contracts and local rendering proof of concept.
- [ ] Validate cross-domain technical experiments (Java and Digital Electronics are examples only).
- [ ] Obtain explicit budget approval before paid API integration.

See [architecture](docs/ARCHITECTURE.md) and [API checkpoint](docs/API_CHECKPOINT.md).
