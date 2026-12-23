"""Private opt-in bridge to the pinned local Qwen runtime. No provider calls."""
import json
import os
from pathlib import Path
import subprocess
import time
from asyncio import CancelledError

ROOT = Path(__file__).resolve().parents[3]


def local_visual_enabled():
    return os.getenv("VIZELUNE_LOCAL_VISUAL") == "1"


def request_visuals(items, cancel=None):
    if not items:
        return {}
    if len(items) > 8:
        raise ValueError("Local visual request exceeds scene budget")
    python = ROOT / ".venv-veim-mlx/bin/python"
    if not python.is_file():
        return {i["id"]: {"error": "runtime_unavailable"} for i in items}
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL") if k in os.environ}
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", VIZELUNE_ENABLE_LIVE_AI="0")
    try:
        if cancel and cancel.is_set():
            raise CancelledError()
        with subprocess.Popen([str(python), "-m", "backend.app.veim.visual_generate"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, cwd=ROOT, env=env) as proc:
            deadline, payload = time.monotonic() + 600, json.dumps(items)
            while True:
                try:
                    stdout, _ = proc.communicate(input=payload, timeout=.5)
                    break
                except subprocess.TimeoutExpired:
                    payload = None
                    if (cancel and cancel.is_set()) or time.monotonic() >= deadline:
                        proc.kill()
                        proc.communicate()
                        if cancel and cancel.is_set():
                            raise CancelledError()
                        raise TimeoutError()
            result = json.loads(stdout)
        if proc.returncode or not isinstance(result, list) or {r["id"] for r in result} != {i["id"] for i in items}:
            raise ValueError("Invalid local response")
        return {r["id"]: r for r in result}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, TimeoutError):
        return {i["id"]: {"error": "runtime_unavailable"} for i in items}
