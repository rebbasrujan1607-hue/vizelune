"""Compare offline creative advice, or explicitly run one budgeted live experiment.

Live modes use synthetic text only. No key is read into output or written to disk.
"""
import argparse
import asyncio
import json
import os
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

from backend.app.ai.contracts import SemanticOutput, SemanticRequest, SpendAuthorization
from backend.app.contracts.common import Model
from backend.app.ai.errors import AIError
from backend.app.ai.ledger import Ledger
from backend.app.ai.service import SemanticService, prepare
from backend.app.intelligence.cinematic import CreativeAdvice, storyboard
from backend.app.intelligence.director import MotionPlan
from backend.app.intelligence.gate_lesson import expected_rows
from backend.app.intelligence.semantic import FixtureSDK, run_fixture
from backend.app.ai.provider import OpenAIProvider

SOURCE = "An XOR gate outputs one when A and B differ. Its expression is A'B + AB'."
OBJECTIVE, CONCEPT, SOURCE_ID = "obj_demo", "con_demo", "src_demo"
MAX_REQUEST_NANOS = 10_000_000


class SmokeRule(Model):
    rule: Literal["different_inputs"]


def request_for(smoke=False):
    return SemanticRequest(task="concept_extraction" if smoke else "scene_strategy",
        required_objective_ids=[OBJECTIVE],
        excerpts=[{"source_id":SOURCE_ID,"objective_ids":[OBJECTIVE],"text":SOURCE}],
        local_supported=False, model="gpt-6-luna", max_output_tokens=512,
        justification=('For item.text return JSON {"rule":"different_inputs"} if this describes XOR, '
                       'or mark the objective unresolved otherwise.' if smoke else
            'Recommend a visual teaching focus. Put JSON in item.text with strategy "construct", '
            'focus "signals", "relationships", or "formula", and a short rationale.'))


def fixture_output():
    advice = CreativeAdvice(strategy="construct",focus="signals",
                            rationale="Trace signal changes before connecting the expression.")
    return SemanticOutput(items=[{"concept_id":CONCEPT,"objective_ids":[OBJECTIVE],
        "source_ids":[SOURCE_ID],"text":advice.model_dump_json()}],unresolved_objective_ids=[])


def compare(advice):
    motion = MotionPlan(kind="gate_circuit",title="XOR gate",gate="xor",rows=expected_rows("xor"))
    base = storyboard(motion)
    assisted = storyboard(motion,advice=advice)
    return {"deterministic":{"strategy":base.strategy,"focus":base.focus},
            "advised":{"strategy":assisted.strategy,"focus":assisted.focus},
            "same_verified_motion":base.motion == assisted.motion,
            "object_ids_preserved":{o.id for o in base.objects} == {o.id for o in assisted.objects},
            "camera_changed":base.camera != assisted.camera}


async def fixture_advice():
    from tempfile import TemporaryDirectory
    req = request_for()
    quote,_,_ = prepare(req)
    fixture = SimpleNamespace(state="ok",output=fixture_output())
    with TemporaryDirectory(prefix="vizelune-creative-fixture-") as temp:
        result = await run_fixture(req,fixture,quote,Path(temp)/"ledger.db")
    return CreativeAdvice.model_validate_json(result.output.items[0].text)


async def offline():
    return {"mode":"synthetic_fixture_not_live_ai",**compare(await fixture_advice())}


def render_pair(root, advice, mode):
    from backend.app.engines.cinematic_render import render_cinematic
    from backend.app.engines.common import Context
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    motion = MotionPlan(kind="gate_circuit",title="XOR gate",gate="xor",rows=expected_rows("xor"))
    for name, board in (("deterministic",storyboard(motion)), ("advised",storyboard(motion,advice=advice))):
        render_cinematic(Context(root),board,{"frames":90,"fps":30,"cues":[]},None,root/(name+".mp4"))
    return {"mode":mode,"directory":str(root.resolve()),**compare(advice)}


def smoke_verified(ledger, marker):
    if not marker.is_file():
        return False
    try:
        m = json.loads(marker.read_text())
        with sqlite3.connect(ledger.resolve().as_uri()+"?mode=ro",uri=True) as db:
            return bool(db.execute("SELECT 1 FROM reservations WHERE id=? AND approval_id=? "
                "AND scope='cinematic_upgrade' AND status='settled' AND model='gpt-6-luna'",
                (m["reservation_id"],"cinematic_v1_smoke")).fetchone())
    except (OSError,ValueError,KeyError,sqlite3.Error):
        return False


async def live(mode, root):
    # Presence only. The SDK obtains the credential after the authorization gate.
    if not os.environ.get("OPENAI_API_KEY"):
        return {"mode":mode,"state":"credential_unavailable","requests":0}
    ledger_path = Path("storage/ai_budget.sqlite3")
    marker = root/"live_smoke.json"
    if mode == "storyboard" and not smoke_verified(ledger_path,marker):
        return {"mode":mode,"state":"successful_smoke_required","requests":0}
    req = request_for(smoke=mode=="smoke")
    quote,_,_ = prepare(req)
    if quote.model != "gpt-6-luna" or quote.reserved_nanos > MAX_REQUEST_NANOS:
        return {"mode":mode,"state":"quote_exceeds_limit","requests":0}
    approval = SpendAuthorization(scope="cinematic_upgrade",approval_id="cinematic_v1_"+mode,
        request_digest=quote.request_digest,max_request_nanos=MAX_REQUEST_NANOS)
    ledger = Ledger(ledger_path)
    # Live access exists only in this short-lived process and this service instance.
    service = SemanticService(ledger,OpenAIProvider(),live_enabled=True)
    try:
        result = await service.execute(req,approval)
        if (len(result.output.items) != 1 or result.output.unresolved_objective_ids
                or result.output.items[0].concept_id != CONCEPT):
            return {"mode":mode,"state":"output_not_usable","reservation_id":result.reservation_id}
        if mode == "smoke":
            SmokeRule.model_validate_json(result.output.items[0].text)
            marker.write_text(json.dumps({"reservation_id":result.reservation_id}))
            extra = {}
        else:
            advice = CreativeAdvice.model_validate_json(result.output.items[0].text)
            extra = render_pair(root/"live_comparison",advice,"live_advice")
        with sqlite3.connect(ledger_path.resolve().as_uri()+"?mode=ro",uri=True) as db:
            usage = db.execute("SELECT input_tokens,output_tokens,reasoning_tokens,cost FROM reservations "
                               "WHERE id=?",(result.reservation_id,)).fetchone()
        return {"mode":mode,"state":"validated","model":result.model,"usage_and_cost_nanos":usage,**extra}
    except (AIError,ValueError) as exc:
        return {"mode":mode,"state":exc.code if isinstance(exc,AIError) else "invalid_advice",
                "retry":"disabled"}


def main():
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group()
    group.add_argument("--live-smoke",action="store_true")
    group.add_argument("--live-storyboard",action="store_true")
    group.add_argument("--render-offline",action="store_true")
    args = p.parse_args()
    root = Path("storage/cinematic_review")
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    result = (render_pair(root,asyncio.run(fixture_advice()),"synthetic_fixture_not_live_ai") if args.render_offline else
              asyncio.run(live("smoke" if args.live_smoke else "storyboard",root)
                          if args.live_smoke or args.live_storyboard else offline()))
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
