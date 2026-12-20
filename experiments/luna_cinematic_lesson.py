"""One authorized Luna storyboard request, followed by local rendering.

The live mode never retries. A validated plan is saved before rendering so
rendering can be repeated without another paid request.
"""
import argparse
import asyncio
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

from pydantic import Field

from backend.app.ai.contracts import SemanticRequest, SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.ledger import Ledger
from backend.app.ai.provider import OpenAIProvider
from backend.app.ai.service import SemanticService, prepare
from backend.app.contracts.common import Model
from backend.app.generation.pipeline import build
from backend.app.generation.runner import generate
from backend.app.intelligence.cinematic import CreativeAdvice
from backend.app.orchestration.registry import registry
from experiments.creative_direction import smoke_verified

ROOT = Path("storage/cinematic_review/luna")
LEDGER = Path("storage/ai_budget.sqlite3")
STRATEGY = {"gate_intro":"trace", "gate_rule":"compare", "gate_circuit":"construct",
            "gate_table":"construct", "gate_step":"trace", "gate_compare":"compare"}


class SavedDirection(Model):
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    model: str
    reservation_id: str
    advice: dict[str, CreativeAdvice]


def source_job(job_id):
    with sqlite3.connect(Path("storage/vizelune.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        row = db.execute("SELECT explanation,instructions FROM generation_jobs WHERE id=?",(job_id,)).fetchone()
    if not row:
        raise ValueError("Local source job not found")
    return row


def digest(row):
    return hashlib.sha256(json.dumps(row,ensure_ascii=False).encode()).hexdigest()


def scene_catalog(row):
    _, execution, _, _ = build(uuid4(),*row,[],registry())
    scenes = []
    for task in execution.tasks:
        if task.request.capability != "render_manifest":
            continue
        board = task.arguments.get("storyboard")
        if not board or not board["motion"].get("gate") or len(task.request.concept_ids) != 1:
            raise ValueError("This experiment requires a supported single-concept gate scene")
        motion = board["motion"]
        if motion["kind"] not in STRATEGY:
            raise ValueError("Unsupported scene")
        scenes.append({"concept_id":task.request.concept_ids[0],"objectives":board["objective_ids"],
            "kind":motion["kind"],"gate":motion["gate"],"rows":motion["rows"],
            "order":motion["order"],"goal":board["objective"],
            "strategy":STRATEGY[motion["kind"]]})
    if not scenes or len({s["concept_id"] for s in scenes}) != len(scenes):
        raise ValueError("Scene concepts must be unique")
    return scenes


def make_request(scenes):
    catalog = {
        "fields": {"strategy":["trace","compare","construct"],
            "focus":["signals","relationships","formula"],
            "composition":["balanced","focal","spatial"],
            "choreography":["steady","progressive","pulse"],
            "narration_style":["direct","causal","question"],
            "rationale":"brief reason for this scene's teaching choices"},
        "constraints": [
            "Use the scene's supplied strategy. Formula focus is only valid for gate_circuit.",
            "Spatial composition is a comparison view for gate_compare; focal enlarges text and framing.",
            "Progressive reveals circuit branches in order; pulse emphasizes signals.",
            "Narration styles add a verified local teaching cue without replacing source narration.",
            "All motion uses trusted local vector or Manim primitives. No code or new facts."
        ],
        "primitives":["persistent objects","path morphs","eased keyframes","signal pulses",
                      "camera zoom","progressive truth rows","formula token movement"],
    }
    excerpts = [{"source_id":"src_catalog","objective_ids":[],"text":json.dumps(catalog)}]
    for i,s in enumerate(scenes,1):
        excerpts.append({"source_id":f"src_scene_{i:02}","objective_ids":s["objectives"],
                         "text":json.dumps(s,ensure_ascii=False)})
    return SemanticRequest(task="scene_strategy",model="gpt-6-luna",local_supported=False,
        max_output_tokens=6144,required_objective_ids=[o for s in scenes for o in s["objectives"]],
        excerpts=excerpts,justification=(
            "Create one teaching direction per scene. Return one item per scene, with its exact concept_id, "
            "objective_ids and only its src_scene_NN source_id. In item.text put a JSON object with exactly "
            "strategy, focus, composition, choreography, narration_style, rationale. Use the catalog choices. "
            "Choose varied, purposeful composition and choreography; explain the teaching reason briefly."))


def validate_advice(output, scenes):
    if output.unresolved_objective_ids or len(output.items) != len(scenes):
        raise ValueError("Incomplete direction")
    indexed = {item.concept_id:item for item in output.items}
    if len(indexed) != len(scenes):
        raise ValueError("Duplicate concept")
    result = {}
    for i,s in enumerate(scenes,1):
        item = indexed.get(s["concept_id"])
        if not item or set(item.objective_ids) != set(s["objectives"]) or item.source_ids != [f"src_scene_{i:02}"]:
            raise ValueError("Direction source mismatch")
        advice = CreativeAdvice.model_validate_json(item.text)
        if (advice.strategy != s["strategy"] or (advice.focus == "formula" and s["kind"] != "gate_circuit")
                or (advice.composition == "spatial" and s["kind"] != "gate_compare")):
            raise ValueError("Unsupported direction")
        result[s["concept_id"]] = advice
    return result


async def plan_live(job_id):
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("Credential unavailable")
    if not smoke_verified(LEDGER,Path("storage/cinematic_review/live_smoke.json")):
        raise ValueError("Validated smoke required")
    row = source_job(job_id)
    scenes = scene_catalog(row)
    req = make_request(scenes)
    quote,_,_ = prepare(req)
    if quote.model != "gpt-6-luna" or quote.reserved_nanos > 10_000_000:
        raise ValueError("Request exceeds the per-request ceiling")
    approval = SpendAuthorization(scope="cinematic_upgrade",approval_id="cinematic_v2_storyboard",
        request_digest=quote.request_digest,max_request_nanos=10_000_000)
    result = await SemanticService(Ledger(LEDGER),OpenAIProvider(),live_enabled=True).execute(req,approval)
    advice = validate_advice(result.output,scenes)
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
    saved = SavedDirection(source_digest=digest(row),model=result.model,
                           reservation_id=result.reservation_id,advice=advice)
    (ROOT/"direction.json").write_text(saved.model_dump_json(indent=2))
    return {"state":"validated","model":result.model,"reservation_id":result.reservation_id}


async def render_saved(job_id):
    row = source_job(job_id)
    saved = SavedDirection.model_validate_json((ROOT/"direction.json").read_text())
    if saved.model != "gpt-6-luna" or saved.source_digest != digest(row):
        raise ValueError("Saved direction does not match the source")
    with sqlite3.connect(LEDGER.resolve().as_uri()+"?mode=ro",uri=True) as db:
        usage = db.execute("SELECT input_tokens,output_tokens,reasoning_tokens,cost FROM reservations "
            "WHERE id=? AND scope='cinematic_upgrade' AND approval_id='cinematic_v2_storyboard' "
            "AND status='settled' AND model='gpt-6-luna'",(saved.reservation_id,)).fetchone()
    if not usage:
        raise ValueError("No settled live direction")
    scenes = scene_catalog(row)
    if set(saved.advice) != {s["concept_id"] for s in scenes}:
        raise ValueError("Saved direction is incomplete")
    # Compare the actual compiled storyboards before executing either video.
    _, base, _, _ = build(uuid4(),*row,[],registry())
    _, directed, _, _ = build(uuid4(),*row,[],registry(),creative_advice=saved.advice)
    def boards(ex):
        return {t.request.concept_ids[0]:t.arguments["storyboard"] for t in ex.tasks
                if t.request.capability == "render_manifest" and t.arguments.get("storyboard")}
    a,b = boards(base),boards(directed)
    evidence = [{"concept_id":cid,"kind":b[cid]["motion"]["kind"],
        "objects_changed":a[cid]["objects"] != b[cid]["objects"],
        "camera_changed":a[cid]["camera"] != b[cid]["camera"],
        "narration_changed":a[cid]["narration"] != b[cid]["narration"],
        "direction":saved.advice[cid].model_dump()} for cid in b]
    if not any(e["objects_changed"] or e["camera_changed"] or e["narration_changed"] for e in evidence):
        raise ValueError("Direction did not change the executed storyboard")
    job = str(uuid4())
    async def progress(stage,percent):
        pass
    report = await generate(job,*row,[],ROOT,asyncio.Event(),progress,creative_advice=saved.advice)
    (ROOT/(job+".json")).write_text(json.dumps({"generation":report,"direction_evidence":evidence,
        "model":saved.model,"usage_and_cost_nanos":usage},indent=2,default=str))
    return {"state":"rendered","video":str((ROOT/"videos"/job/"video.mp4").resolve()),
        "report":str((ROOT/(job+".json")).resolve()),"model":saved.model,"usage_and_cost_nanos":usage,
        "changed_scenes":sum(e["objects_changed"] or e["camera_changed"] or e["narration_changed"] for e in evidence)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-job",required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--quote",action="store_true")
    mode.add_argument("--plan-live",action="store_true")
    mode.add_argument("--render-saved",action="store_true")
    args = p.parse_args()
    try:
        if args.quote:
            quote,_,_ = prepare(make_request(scene_catalog(source_job(args.source_job))))
            result = {"model":quote.model,"input_bound":quote.input_token_estimate,
                      "output_ceiling":quote.output_token_ceiling,"reservation_nanos":quote.reserved_nanos}
        else:
            result = asyncio.run(plan_live(args.source_job) if args.plan_live else render_saved(args.source_job))
    except (AIError,ValueError) as exc:
        result = {"state":"failed","reason":exc.code if isinstance(exc,AIError) else "validation_failed",
                  "automatic_retries":0}
    print(json.dumps(result,indent=2))
    if result.get("state") == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
