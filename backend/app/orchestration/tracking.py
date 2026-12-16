"""Atomic, content-minimal run manifests and legal task transitions."""
import os
from datetime import datetime, timezone

ALLOWED = {
    "pending": {"ready", "blocked", "skipped", "cancelled"},
    "ready": {"running", "blocked", "cancelled"},
    "running": {"succeeded", "failed", "cancelled"},
    "succeeded": set(), "failed": set(), "blocked": set(), "skipped": set(), "cancelled": set(),
}


def now():
    return datetime.now(timezone.utc).isoformat()


def transition(record, state, reason=None):
    if state not in ALLOWED[record.state]:
        raise ValueError("Illegal task transition")
    record.state = state
    record.transitions.append((state, now()))
    if reason:
        record.reason = reason


def write_report(root, report):
    tmp = root / "manifest.tmp"
    tmp.write_text(report.model_dump_json(indent=2) + "\n")
    os.replace(tmp, root / "manifest.json")
