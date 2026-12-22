"""Read-only local diagnosis. Emits counts and categories, never source text or paths."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
from uuid import UUID

from ..intelligence.models import IntelligenceInput
from ..intelligence.parsing import closed_fence
from ..intelligence.workflow import plan_intelligence


def diagnose(database, job_id):
    UUID(job_id)
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as db:
        row = db.execute("SELECT j.explanation,j.instructions,j.status,o.report_json FROM generation_jobs j "
                         "LEFT JOIN generation_outputs o ON o.job_id=j.id WHERE j.id=?", (job_id,)).fetchone()
    if not row:
        raise ValueError("Job not found")
    source, instructions, status, report = row
    stored = json.loads(report or "{}")
    plan = plan_intelligence(IntelligenceInput(job_id=UUID(job_id), explanation=source,
        instructions=instructions or "", language="en-US"), block_chars=240)
    code = [b for b in plan.blocks if b.kind == "code"]
    quality = stored.get("quality", {})
    return {
        "status": status, "source_characters": len(source), "instruction_characters": len(instructions or ""),
        "stored_scenes": len(stored.get("scenes", [])), "stored_unresolved": len(stored.get("unresolved", [])),
        "stored_live_direction": bool(stored.get("creative_direction")),
        "stored_motion_kinds": dict(Counter(x.get("motion_kind") or "none" for x in quality.get("audiovisual", []))),
        "replanned_blocks": dict(Counter(b.kind for b in plan.blocks)),
        "incomplete_code_fences": sum(not closed_fence(b) for b in code),
        "replanned_findings": dict(Counter(f.category for f in plan.findings)),
        "replanned_feasibility": plan.decision.feasibility if plan.decision else None,
        "replanned_unresolved": len(plan.decision.unresolved) if plan.decision else None,
        "semantic_states": dict(Counter(s.state for s in plan.semantic_results)),
        "live_invocation_note": "No provider call was made by this diagnosis. Failed job reports do not "
                                "record a request ID; check the authorized ledger separately.",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--database", required=True)
    p.add_argument("--job", required=True)
    args = p.parse_args()
    print(json.dumps(diagnose(args.database, args.job), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
