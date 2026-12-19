"""Run a fixed worker in a bounded process group; cancellation terminates the group."""
import asyncio
import errno
import json
import os
import signal
import sys
import time
from pathlib import Path

from ..contracts.engines import EngineResponse
from .adapters import ARGUMENTS
from .registry import ROOT, dependency_present, verify_snapshot
from .validation import validate_result


class TaskFailure(Exception):
    def __init__(self, category):
        self.category = category
        super().__init__(category)


async def stop_process(proc):
    if proc.returncode is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    await proc.wait()


async def execute(task, arguments, assets, attempt, snapshot, limits):
    try:
        verify_snapshot(snapshot)
        if snapshot.reference or not snapshot.entries[task.request.capability].available:
            raise TaskFailure("missing_dependency")
        for flag, dependencies in snapshot.entries[task.request.capability].conditional_dependencies.items():
            if arguments.get(flag) and not all(dependency_present(d) for d in dependencies):
                raise TaskFailure("missing_dependency")
        ARGUMENTS[task.request.capability].model_validate(arguments)
        if task.request.capability == "code_trace":
            from ..engines.technical import TRACE_FIXTURE
            code = task.request.payload.code
            if code.language != "python" or code.text != TRACE_FIXTURE:
                raise TaskFailure("unsafe")
    except (ValueError, KeyError):
        raise TaskFailure("invalid_input") from None
    allowed = set(task.request.input_asset_ids)
    allowed.update(getattr(task.request.payload, "source_ids", []))
    for dep in task.dependencies:
        if dep.kind == "data":
            allowed.update(assets.task_outputs.get(dep.task_id, []))
    folder = None
    success = False
    proc = None
    try:
        folder, files = assets.prepare(task.task_id, attempt, allowed)
        raw = {"request": task.request.model_dump(mode="json"), "arguments": arguments, "files": files,
               "generated": sorted(set(files) & assets.generated), "file_bytes": limits.file_bytes,
               "result_bytes": limits.result_bytes, "seconds": task.timeout_seconds}
        encoded = json.dumps(raw, allow_nan=False).encode()
        if len(encoded) > limits.result_bytes:
            raise TaskFailure("resource")
        (folder / "request.json").write_bytes(encoded)
        env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PIP_NO_INDEX": "1"}
        env.pop("OPENAI_API_KEY", None)
        env["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "backend.app.orchestration.worker", str(folder), cwd=ROOT,
            env=env, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True)
        deadline = time.monotonic() + task.timeout_seconds
        while proc.returncode is None:
            if time.monotonic() >= deadline:
                await stop_process(proc)
                raise TaskFailure("timeout")
            if assets.usage() > limits.disk_bytes:
                await stop_process(proc)
                raise TaskFailure("resource")
            try:
                await asyncio.wait_for(proc.wait(), min(0.1, max(0.001, deadline - time.monotonic())))
            except TimeoutError:
                pass
        if proc.returncode != 0 or not (folder / "result.json").is_file():
            raise TaskFailure("render" if task.resource == "render" else "engine")
        result_file = folder / "result.json"
        if result_file.stat().st_size > limits.result_bytes:
            raise TaskFailure("resource")
        body = json.loads(result_file.read_text())
        try:
            response = EngineResponse.model_validate(body["response"])
        except (ValueError, KeyError, TypeError):
            raise TaskFailure("invalid_response") from None
        if response.status != "succeeded":
            category = {"invalid_request": "invalid_input", "unsupported_capability": "unsupported",
                        "missing_dependency": "missing_dependency", "validation_failed": "validation"}.get(
                            response.status, "render" if task.resource == "render" else "engine")
            raise TaskFailure(category)
        try:
            evidence = validate_result(task, body)
            ids = assets.publish(task, folder, body)
        except (ValueError, KeyError, TypeError, OSError):
            raise TaskFailure("validation") from None
        assets.task_outputs[task.task_id] = ids
        success = True
        return {"data": body["data"], "assets": body["assets"], "validation": evidence,
                "peak_rss": body.get("peak_rss"), "engine_us": response.execution_metadata.elapsed_us}
    except FileNotFoundError:
        raise TaskFailure("missing_asset") from None
    except OSError as exc:
        raise TaskFailure("transient" if exc.errno == errno.EAGAIN else "resource") from None
    except (ValueError, KeyError, TypeError):
        raise TaskFailure("resource") from None
    finally:
        if proc is not None and proc.returncode is None:
            await stop_process(proc)
        if folder is not None:
            assets.clean_attempt(folder, success)
