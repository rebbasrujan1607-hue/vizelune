"""Compare equivalent real adapter workloads, including worker startup and I/O."""
import argparse
import asyncio
import json
import time
import tracemalloc
from pathlib import Path

from backend.app.orchestration.registry import validate_snapshot
from .orchestration_adapters import exercise
from .orchestration_demo import prepare


async def benchmark(storage):
    metrics = {}
    tracemalloc.start()
    _, _, snapshot = prepare(metrics)
    tick = time.perf_counter_ns()
    validate_snapshot(snapshot)
    metrics["snapshot_validation_us"] = (time.perf_counter_ns() - tick) // 1000
    metrics["workloads"] = []
    for concurrency in (1, 2):
        report = await exercise(storage, concurrency)
        metrics["workloads"].append({"concurrency_limit": concurrency, "status": report.status,
            "elapsed_us": report.elapsed_us, "peak_concurrency": report.peak_concurrency,
            "task_us": {key: sum(a.elapsed_us for a in record.attempts) for key, record in report.tasks.items()},
            "asset_bytes": sum(a["size_bytes"] for a in report.assets)})
    _, metrics["peak_traced_python_bytes"] = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--storage", type=Path, default=Path("storage/orchestration"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = asyncio.run(benchmark(args.storage))
    text = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n")
    print(text)
    if any(w["status"] != "success" for w in result["workloads"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
