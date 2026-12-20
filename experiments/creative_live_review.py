"""Review four decoded lesson frames through the existing budgeted provider.

The image is a bounded contact sheet, not a video or a source upload. A unique
ledger approval permits one request only, including on an ambiguous failure.
"""
import argparse
import asyncio
import io
import json
import os
import sqlite3
import subprocess
from uuid import UUID

from PIL import Image, ImageDraw

from backend.app.ai.contracts import SemanticRequest, SpendAuthorization
from backend.app.ai.errors import AIError
from backend.app.ai.image_evidence import ImageEvidence
from backend.app.ai.ledger import Ledger
from backend.app.ai.service import SemanticService, prepare
from experiments.creative_luna_director import LEDGER, ROOT
from experiments.luna_visual_review import VisualReview

APPROVAL = "cinematic_v7_creative_review"


def evidence(job):
    job = str(UUID(job))
    report = json.loads((ROOT / (job + ".json")).read_text())["generation"]
    video = ROOT / "videos" / job / "video.mp4"
    scenes = report["quality"]["audiovisual"]
    if len(scenes) != 5:
        raise ValueError("Expected the five-scene creative lesson")
    offsets, at = [], 0.0
    for scene in scenes:
        offsets.append(at)
        at += scene["frames"] / scene["fps"]
    sheet = Image.new("RGB", (768, 432), "#10182b")
    for i, (scene_index, fraction) in enumerate(((1, .93), (2, .93), (3, .65), (4, .82))):
        scene = scenes[scene_index]
        second = offsets[scene_index] + fraction * scene["frames"] / scene["fps"]
        data = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(second), "-i", str(video),
                               "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                              check=True, capture_output=True, timeout=30).stdout
        with Image.open(io.BytesIO(data)) as frame:
            tile = frame.convert("RGB").resize((384, 216))
        sheet.paste(tile, ((i % 2) * 384, (i // 2) * 216))
    buf = io.BytesIO()
    sheet.save(buf, format="PNG")
    return ImageEvidence(buf.getvalue())


def request():
    return SemanticRequest(task="quality_review", model="gpt-6-luna", local_supported=False,
        max_output_tokens=2048, required_objective_ids=["obj_review"],
        excerpts=[{"source_id":"src_frames", "objective_ids":["obj_review"],
                   "text":"Four decoded frames, in order: XOR internal circuit, truth table, "
                          "signal example, inequality detector. XOR is one iff inputs differ."}],
        justification="Review visible clarity, logical labels, hierarchy, spacing, overlap and "
            "whether the examples teach the intended concept. Return one item with concept_id "
            "con_review, source src_frames and objective obj_review. Its text is JSON with "
            "observations and limitations arrays of short strings. Assess only the stills; "
            "do not infer motion, narration or full video quality.")


async def review(job, live):
    image, req = evidence(job), request()
    quote, _, _ = prepare(req, image=image)
    if not live:
        return {"model":quote.model, "reserved_nanos":quote.reserved_nanos,
                "image_digest":image.digest}
    if not os.environ.get("OPENAI_API_KEY") or quote.reserved_nanos > 10_000_000:
        raise ValueError("Credential or budget unavailable")
    with sqlite3.connect(LEDGER.resolve().as_uri() + "?mode=ro", uri=True) as db:
        prior = db.execute("SELECT status FROM reservations WHERE approval_id=?",
                           ("cinematic_v6_creative_plan",)).fetchone()
    if prior != ("settled",):
        raise ValueError("Settled creative plan required")
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=APPROVAL,
        request_digest=quote.request_digest, max_request_nanos=10_000_000)
    result = await SemanticService(Ledger(LEDGER), live_enabled=True).execute(req, auth, image=image)
    if len(result.output.items) != 1 or result.output.unresolved_objective_ids:
        raise ValueError("Incomplete review")
    parsed = VisualReview.model_validate_json(result.output.items[0].text)
    out = {"model":result.model, "reservation_id":result.reservation_id,
           "cost_nanos":result.estimated_cost_nanos, "image_digest":image.digest,
           "review":parsed.model_dump()}
    (ROOT / "visual_review.json").write_text(json.dumps(out, indent=2))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--quote", action="store_true")
    mode.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(asyncio.run(review(args.job, args.live)), indent=2))
    except (AIError, ValueError) as exc:
        print(json.dumps({"state":"failed", "reason":exc.code if isinstance(exc, AIError)
                          else "validation_failed", "automatic_retries":0}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
