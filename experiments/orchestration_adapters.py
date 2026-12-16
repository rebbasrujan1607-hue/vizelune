"""Exercise real adapters with synthetic local inputs. No public API is involved."""
import argparse
import asyncio
import json
import tempfile
from pathlib import Path
from uuid import uuid4

from PIL import Image

from backend.app.contracts.engines import BINDINGS, EngineRequest
from backend.app.engines.technical import TRACE_FIXTURE
from backend.app.orchestration.models import Dependency, ExecutionPlan, Limits, Task
from backend.app.orchestration.orchestrator import execute_plan
from backend.app.orchestration.registry import registry
from .decision_cases import cases, make_input
from .demo import pdf_fixture


async def exercise(storage, concurrency=2):
    snapshot, job = registry(), uuid4()
    tasks = []
    def add(name, cap, payload, args, dependencies=()):
        entry = snapshot.entries[cap]
        _, kind, output = BINDINGS[cap]
        req = EngineRequest.model_validate({"contract_version": "1.0.0", "request_id": "req_" + name,
            "job_id": job, "engine_id": entry.engine_id, "capability": cap, "payload": {"kind": kind, **payload},
            "constraints": {}, "output_kind": output, "trace_id": "trace_adapters"})
        tasks.append(Task(task_id=req.request_id, request=req, arguments=args,
            dependencies=[Dependency(task_id="req_" + d, kind="data") for d in dependencies],
            resource=entry.resource, timeout_seconds=entry.timeout_seconds, max_attempts=1,
            validation=entry.validation))
    code = {"language": "python", "text": TRACE_FIXTURE, "purpose": "Inspect a trusted counter"}
    add("extract", "source_inventory", {"source_ids": ["src_pdf", "src_notes"]}, {})
    concept = make_input(next(c for c in cases() if c["name"] == "document")).concepts[0]
    # Source references in this adapter accept source IDs; the fixture is synthetic.
    add("knowledge", "knowledge_index", {"source_ids": ["src_pdf", "src_notes"]},
        {"concepts": [concept.model_dump(mode="json")], "blocks": {"$ref": "req_extract", "path": ["blocks"]},
         "query": "counter"}, ["extract"])
    add("syntax", "code_analysis", {"code": code}, {})
    add("trace", "code_trace", {"code": code}, {})
    add("walkthrough", "screen_content", {"representation": "screen_content", "description": "Trusted counter walkthrough"},
        {"heading": "Counter walkthrough", "text": "Each tick advances the counter.",
         "code": TRACE_FIXTURE, "language": "python", "lines": [1, 2]})
    add("math", "math_calculation", {"expressions": [{"expression_id": "expr", "notation": "text",
                                                       "expression": "x^2"}],
        "requested_operations": ["differentiate"]}, {"tree": ["pow", ["symbol", "x"], 2], "operation": "differentiate"})
    add("mind", "mind_map_specification", {"representation": "mind_map", "description": "Counter hierarchy"},
        {"nodes": {"counter": "Counter", "state": "State"}, "edges": [["counter", "state", ""]]})
    add("graph", "graph_specification", {"representation": "graph", "description": "Square function"},
        {"points": [[-1, 1], [0, 0], [1, 1]], "x_label": "x", "y_label": "x squared"})
    add("image", "source_asset_specification", {"source_ids": ["src_image"]},
        {"source_id": "src_image", "size": [32, 32]})
    execution = ExecutionPlan(run_id=uuid4(), job_id=job, plan_id="plan_adapters",
                              snapshot_id=snapshot.snapshot_id, policy_version="1.0.0", tasks=tasks,
                              limits=Limits(concurrency=concurrency))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        pdf_fixture(root / "counter.pdf")
        (root / "notes.md").write_text("# Counter\nA counter advances on a clock edge.\n")
        Image.new("RGB", (120, 60), "white").save(root / "image.png")
        report, _ = await execute_plan(execution, snapshot, storage,
            {"src_pdf": root / "counter.pdf", "src_notes": root / "notes.md", "src_image": root / "image.png"})
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--storage", type=Path, default=Path("storage/orchestration"))
    report = asyncio.run(exercise(parser.parse_args().storage))
    print(json.dumps({"status": report.status, "run_id": str(report.run_id),
                      "tasks": {k: v.state for k, v in report.tasks.items()}}, indent=2))
    if report.status != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
