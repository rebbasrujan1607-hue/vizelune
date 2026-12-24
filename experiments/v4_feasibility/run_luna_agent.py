"""One operator-authorized, budgeted V4 diagnostic. Never invoked by the app."""
import argparse
import asyncio
import json
import logging
import os
import resource
import sqlite3
import subprocess
import time
from pathlib import Path

from backend.app.ai.contracts import SemanticRequest, SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.ledger import Ledger
from backend.app.ai.pricing import pricing_current
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService, prepare
from .run_agent import DEV_SOURCE, SYSTEM
from .runtime import ModelCall, Runtime, TOOL_HELP, TOOLS

LEDGER = Path("storage/ai_budget.sqlite3").resolve()
ROOT = Path("storage/v4_agent/luna_gate_v1")
PREFIX = "universal_visual_v4agent_"
PHASE = (("product_first_", "creative_closure_", "universal_visual_"), 20_000_000)
CAP = 17_000_000
MAX_TURNS, TOKENS, SECONDS, CALLS, REVISIONS, STALL = 24, 320, 600, 40, 2, 5
INSTRUCTIONS = SYSTEM.replace(
    'Return exactly one JSON object per turn: {"tool":"NAME","args":{...}}.',
    "Call exactly one provided function per turn. Its arguments are the tool arguments.",
) + json.dumps(TOOL_HELP, ensure_ascii=False)


def strict_schema(value):
    """Project the existing tool schemas to strict function schemas; runtime remains authoritative."""
    if isinstance(value, list):
        return [strict_schema(v) for v in value]
    if not isinstance(value, dict):
        return value
    out = {k: ({name: strict_schema(schema) for name, schema in v.items()}
               if k in ("properties", "$defs") else strict_schema(v)) for k, v in value.items()
           if k not in ("title", "description", "default", "pattern", "minimum", "maximum",
                        "exclusiveMinimum", "exclusiveMaximum", "minLength", "maxLength",
                        "minItems", "maxItems")}
    if "const" in out:
        out["enum"] = [out.pop("const")]
    if out.get("type") == "object" and "properties" in out:
        out["required"] = list(out["properties"])
        out["additionalProperties"] = False
    return out


class AgentCall(ModelCall):
    @classmethod
    def provider_schema(cls):
        return [{"type": "function", "name": name, "description": TOOL_HELP[name],
                 "strict": True, "parameters": strict_schema(model.model_json_schema())}
                for name, model in TOOLS.items()]

    def validate_references(self, request):
        # The unchanged Runtime validates tool arguments, evidence and references.
        return None


def request():
    return SemanticRequest(task="scene_strategy", model="gpt-6-luna", local_supported=False,
        reasoning_effort="none", max_output_tokens=TOKENS, required_objective_ids=["obj_agent_dev"],
        excerpts=[{"source_id": "src_agent_dev", "objective_ids": ["obj_agent_dev"], "text": DEV_SOURCE}],
        justification="Evaluate autonomous educational visual tool operation on the fixed diagnostic.")


def ledger_state():
    if not LEDGER.is_file() or LEDGER.is_symlink():
        raise RuntimeError("existing_ledger_required")
    with sqlite3.connect(LEDGER.as_uri() + "?mode=ro", uri=True) as db:
        frozen = db.execute("SELECT frozen FROM controls WHERE id=1").fetchone()[0]
        rows = db.execute("""SELECT approval_id,scope,status,reserved,cost FROM reservations
            WHERE status IN ('settled','reserved','uncertain')""").fetchall()
    active = [(a, s, cost if state == "settled" else reserved) for a,s,state,reserved,cost in rows]
    return {"frozen": frozen,
            "experiment": sum(n for a,_,n in active if a.startswith(PREFIX)),
            "phase": sum(n for a,_,n in active if a.startswith(PHASE[0])),
            "upgrade": sum(n for _,s,n in active if s == "cinematic_upgrade"),
            "uncertain": sum(n for _,_,state,n,_ in rows if state == "uncertain")}


def experiment_usage():
    with sqlite3.connect(LEDGER.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""SELECT approval_id,status,reserved,cost,input_tokens,cached_tokens,
            write_tokens,output_tokens,reasoning_tokens,provider_status,provider_error_code
            FROM reservations WHERE approval_id LIKE ? ORDER BY rowid""", (PREFIX + "%",)).fetchall()
    return [dict(row) for row in rows if row["approval_id"].startswith(PREFIX)]


def context(runtime, last):
    return json.dumps({"source_id": "agent_dev", "passages": [p.model_dump() for p in runtime.passages.values()],
                       "state": runtime.view(), "previous_result": last}, ensure_ascii=False, separators=(",", ":"))


def quote_turn(runtime, last):
    ctx = context(runtime, last)
    quote, _, _ = prepare(request(), output_type=AgentCall, instructions=INSTRUCTIONS, runtime_context=ctx)
    state = ledger_state()
    remaining = min(CAP-state["experiment"], PHASE[1]-state["phase"], 100_000_000-state["upgrade"])
    if state["frozen"] or not pricing_current() or quote.model != "gpt-6-luna" or quote.reserved_nanos > remaining:
        raise RuntimeError("budget_or_pricing_unavailable")
    return ctx, quote, state


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


async def run():
    runtime = Runtime(DEV_SOURCE, "agent_dev", max_calls=CALLS, max_revisions=REVISIONS, seconds=SECONDS)
    _, first, before = quote_turn(runtime, None)
    if before["experiment"] or ROOT.exists():
        raise RuntimeError("experiment_already_started")
    ROOT.mkdir(parents=True, mode=0o700, exist_ok=False)
    # Exclusive marker prevents another authorized run even after interruption.
    write(ROOT / "started.json", {"model": "gpt-6-luna", "cap_nanos": CAP, "limits": {
        "turns": MAX_TURNS, "tokens": TOKENS, "seconds": SECONDS, "calls": CALLS,
        "revisions": REVISIONS, "stalled_turns": STALL}, "ledger_before": before,
        "first_reservation_nanos": first.reserved_nanos})
    key = subprocess.run(["security", "find-generic-password", "-s", "vizelune-openai", "-w"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15)
    if key.returncode or not key.stdout.strip():
        raise RuntimeError("credential_unavailable")
    for name in ("openai", "httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    os.environ["OPENAI_API_KEY"] = key.stdout.decode().strip()
    del key
    service = SemanticService(Ledger(LEDGER, phase_budget=PHASE),
                              OpenAIProvider(function_tools=True), live_enabled=True)
    turns, last, stalled, outcome = [], None, 0, "turn_limit"
    started = time.monotonic()
    try:
        for turn in range(1, MAX_TURNS + 1):
            runtime.guard()
            ctx, quote, state = quote_turn(runtime, last)
            approval = SpendAuthorization(scope="cinematic_upgrade", approval_id=f"{PREFIX}{turn}",
                request_digest=quote.request_digest, max_request_nanos=quote.reserved_nanos)
            captured = []
            event = {"turn": turn, "version_before": runtime.version, "quote_nanos": quote.reserved_nanos,
                     "input_proxy": quote.input_token_estimate}
            turns.append(event)
            write(ROOT / "transcript.json", {"turns": turns, "trace": runtime.trace})
            try:
                async with asyncio.timeout(max(0, runtime.deadline-time.monotonic())):
                    await service.execute(request(), approval, output_type=AgentCall, instructions=INSTRUCTIONS,
                                          runtime_context=ctx, capture_output=captured.append)
            except TimeoutError:
                event["error"] = outcome = "wall_clock_limit"
                break
            except AIError as exc:
                event.update(error=exc.code, diagnostics=exc.diagnostic)
                outcome = exc.code
                break  # Never retry an ambiguous or invalid provider response.
            finally:
                if captured:
                    event["model_call"] = captured[0]
            version = runtime.version
            last = runtime.submit(captured[0], host_version=version)
            event["reply"] = last
            stalled = stalled + 1 if version == runtime.version else 0
            write(ROOT / "transcript.json", {"turns": turns, "trace": runtime.trace})
            if runtime.finalized:
                outcome = "finalized"
                break
            if stalled >= STALL:
                outcome = "stalled_without_scene_changes"
                break
    except (RuntimeError, ValueError) as exc:
        outcome = str(exc) if str(exc) == "budget_or_pricing_unavailable" else type(exc).__name__
    finally:
        service.live_enabled = False
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        write(ROOT / "transcript.json", {"source": DEV_SOURCE, "source_id": "agent_dev",
              "turns": turns, "trace": runtime.trace, "corrections": runtime.correction_records()})
        summary = {"outcome": outcome, "model": "gpt-6-luna", "model_invocations": len(turns),
                   "accepted": sum(t.get("reply", {}).get("ok", False) for t in turns),
                   "rejected": sum(not t.get("reply", {}).get("ok", False) for t in turns if "reply" in t),
                   "scene_version": runtime.version, "revisions": runtime.revisions,
                   "seconds": round(time.monotonic()-started, 3), "ledger_before": before,
                   "ledger_after": ledger_state(), "ledger_requests": experiment_usage(),
                   "peak_host_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "media": None}
        if runtime.finalized and runtime.board:
            from .run_agent import preview_media
            summary["media"] = preview_media(runtime, ROOT)
        write(ROOT / "summary.json", summary)
        print(json.dumps({k: summary[k] for k in ("outcome", "model_invocations", "accepted", "rejected",
                                                   "scene_version", "seconds", "ledger_after")}))


def main():
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--quote", action="store_true")
    group.add_argument("--authorize-experiment", action="store_true")
    args = p.parse_args()
    if args.quote:
        runtime = Runtime(DEV_SOURCE, "agent_dev")
        _, q, state = quote_turn(runtime, None)
        print(json.dumps({"model": q.model, "input_proxy": q.input_token_estimate,
                          "reservation_nanos": q.reserved_nanos, "ledger": state,
                          "cap_nanos": CAP, "max_turns": MAX_TURNS}))
    else:
        # ROOT creation is atomic; no retries or repeat experiments.
        asyncio.run(run())


if __name__ == "__main__":
    main()
