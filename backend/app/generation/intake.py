"""Select available supporting text with E02. Never execute uploaded files."""
import hashlib
import re
import shutil
from pathlib import Path
from uuid import uuid4

from ..contracts.engines import EngineRequest
from ..intelligence.models import SupportingMaterial
from ..intelligence.parsing import ParseLimit, blocks
from ..orchestration.models import ExecutionPlan, Limits, Task
from ..orchestration.orchestrator import execute_plan
from .pipeline import GenerationError

TEXT_FORMATS = {"txt", "md", "pdf", "pptx", "docx"}
STOP = {"the", "and", "for", "with", "this", "that", "from", "into", "have", "will", "are", "was", "notes"}


def terms(text):
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in STOP}


async def select_support(job_id, explanation, attachments, storage, snapshot, cancel):
    if not attachments:
        return [], [], []
    try:
        primary = blocks(explanation, "src_primary", 240)
    except ParseLimit:
        raise GenerationError("The explanation exceeds the local structural planning limit.") from None
    selected, notes, images = [], [], []
    primary_terms = [(b.start, terms(b.text)) for b in primary]
    explanation_terms = terms(explanation)
    for attachment in attachments:
        name, ext = attachment["name"], attachment["extension"]
        label_terms = terms(Path(name).stem)
        if not label_terms.intersection(explanation_terms):
            notes.append("A supporting file was not selected: no filename match.")
            continue
        if ext in {"png", "jpg", "jpeg", "webp", "bmp"}:
            images.append({"id": "src_" + attachment["id"].replace("-", ""), "path": attachment["path"],
                           "terms": label_terms})
            continue
        if ext not in TEXT_FORMATS:
            notes.append("A matched supporting file has no supported text extraction format.")
            continue
        sid = "src_" + attachment["id"].replace("-", "")
        rid = "req_" + hashlib.sha256(sid.encode()).hexdigest()[:20]
        req = EngineRequest(contract_version="1.0.0", request_id=rid, job_id=job_id, engine_id="E02",
            capability="source_inventory", payload={"kind": "references", "source_ids": [sid]},
            constraints={"max_attempts": 1}, output_kind="specification", trace_id="trace_" + rid[4:])
        entry = snapshot.entries["source_inventory"]
        task = Task(task_id=rid, request=req, arguments={"ocr_scans": False}, resource=entry.resource,
                    timeout_seconds=min(60, entry.timeout_seconds), max_attempts=1)
        execution = ExecutionPlan(run_id=uuid4(), job_id=job_id, plan_id="plan_intake", snapshot_id=snapshot.snapshot_id,
                                  policy_version="1.0.0", tasks=[task], limits=Limits(run_seconds=90))
        base = Path(storage) / "generation_runs" / str(job_id)
        run_root = base / str(execution.run_id)
        try:
            report, results = await execute_plan(execution, snapshot, base,
                sources={sid: attachment["path"]}, cancel=cancel)
            if cancel.is_set():
                import asyncio
                raise asyncio.CancelledError()
            if report.status != "success" or rid not in results:
                notes.append("A matched supporting file could not be extracted.")
                continue
            data = results[rid]["data"]
            notes.extend(data.get("limitations", []))
            for i, part in enumerate(data["blocks"]):
                text = part["text"]
                matches = [start for start, words in primary_terms if len(words & terms(text)) >= 2]
                if not matches:
                    continue
                if len(text) > 600 or len(selected) >= 20:
                    notes.append("A matching supporting block exceeds the local selection limit.")
                    continue
                selected.append(SupportingMaterial(source_id=sid + "_" + str(i), label="Supporting text: " + name[:200],
                    kind="text", text=text, primary_starts=matches))
            if not data["blocks"]:
                notes.append("A matched supporting file has no available text layer.")
        finally:
            if run_root.exists():
                shutil.rmtree(run_root)
    return selected, notes, images
