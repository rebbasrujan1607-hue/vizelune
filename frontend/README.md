# Vizelune frontend

This React and TypeScript application is the approved Vizelune Phase 2 workspace. For full application setup, API details, input restrictions, and limitations, see the [repository README](../README.md) and [development progress](../docs/DEVELOPMENT_PROGRESS.md).

From this directory, install the exact dependency tree and start Vite:

```sh
npm ci
npm run dev
```

The local Vite server proxies API requests to the FastAPI backend. Start that backend separately from the repository root using the official Python 3.12 environment:

```sh
.venv312/bin/python -m uvicorn backend.app.main:app --reload
```

Run frontend checks from this directory:

```sh
npm test
npm run lint
npm run build
```

Video generation is not implemented. The UI can submit and retrieve persisted requests while accurately reporting that no generation engine is connected.
