"""One explicitly authorized Luna review of four locally rendered frames.

No video or source document is uploaded. The approval ID is single use in the
durable ledger, including when a request fails or times out.
"""
import argparse
import asyncio
import io
import json
import os
import subprocess
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageDraw
from pydantic import Field

from backend.app.ai.contracts import SemanticRequest, SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.image_evidence import ImageEvidence
from backend.app.ai.ledger import Ledger
from backend.app.ai.service import SemanticService, prepare
from backend.app.contracts.common import Model

ROOT = Path("storage/cinematic_review/luna")
LEDGER = Path("storage/ai_budget.sqlite3")


class VisualReview(Model):
    observations: list[str] = Field(min_length=1, max_length=8)
    limitations: list[str] = Field(min_length=1, max_length=4)


def make_evidence(job):
    job = str(UUID(job))
    report = json.loads((ROOT / (job + ".json")).read_text())["generation"]
    video = ROOT / "videos" / job / "video.mp4"
    wanted = {"gate_circuit": .82, "gate_table": .60, "gate_step": .85, "gate_compare": .60}
    frames = {}
    offset = 0.0
    for scene in report["quality"]["audiovisual"]:
        duration = scene["frames"] / scene["fps"]
        kind = scene["motion_kind"]
        if kind in wanted and kind not in frames:
            at = offset + duration * wanted[kind]
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(video),
                                  "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                                 check=True, capture_output=True, timeout=30).stdout
            with Image.open(io.BytesIO(raw)) as frame:
                frames[kind] = frame.convert("RGB").resize((384, 216))
        offset += duration
    if set(frames) != set(wanted):
        raise ValueError("Required review frames missing")
    sheet = Image.new("RGB", (768, 432))
    for i, kind in enumerate(wanted):
        sheet.paste(frames[kind], ((i % 2) * 384, (i // 2) * 216))
    buf = io.BytesIO()
    sheet.save(buf, format="PNG")
    return ImageEvidence(buf.getvalue())


def request():
    return SemanticRequest(task="quality_review", model="gpt-6-luna", local_supported=False,
        max_output_tokens=1536, required_objective_ids=["obj_review"],
        excerpts=[{"source_id":"src_frames", "objective_ids":["obj_review"],
                   "text":"Four decoded frames from a Boolean gate lesson: circuit, truth table, "
                          "signal step and comparison. XOR is 1 exactly when inputs differ."}],
        justification="Review visible readability, hierarchy, logical consistency and visual teaching. "
            "Return one item (concept_id con_review, source src_frames, objective obj_review). "
            "Its text must be JSON with observations and limitations arrays of short strings. "
            "Only assess what the still frames show; do not infer motion or narration.")


async def review(job, live):
    image = make_evidence(job)
    req = request()
    quote, _, _ = prepare(req, image=image)
    if not live:
        return {"model":quote.model,"reserved_nanos":quote.reserved_nanos,"input_bound":quote.input_token_estimate}
    if not os.environ.get("OPENAI_API_KEY") or quote.reserved_nanos > 10_000_000:
        raise ValueError("Credential or budget unavailable")
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id="cinematic_v3_visual_review",
                              request_digest=quote.request_digest,max_request_nanos=10_000_000)
    result = await SemanticService(Ledger(LEDGER), live_enabled=True).execute(req,auth,image=image)
    if len(result.output.items) != 1 or result.output.unresolved_objective_ids:
        raise ValueError("Incomplete review")
    parsed = VisualReview.model_validate_json(result.output.items[0].text)
    out = {"model":result.model,"reservation_id":result.reservation_id,
           "cost_nanos":result.estimated_cost_nanos,"image_digest":image.digest,"review":parsed.model_dump()}
    (ROOT / "visual_review.json").write_text(json.dumps(out,indent=2))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--quote", action="store_true")
    mode.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(asyncio.run(review(args.job,args.live)),indent=2))
    except (AIError, ValueError) as exc:
        print(json.dumps({"state":"failed","reason":exc.code if isinstance(exc,AIError) else "validation_failed",
                          "automatic_retries":0}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
