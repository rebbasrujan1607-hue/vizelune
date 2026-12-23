"""Reproduce the previous local failures with raw capture for these public inputs only."""
import argparse
import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4


def items():
    from backend.app.generation.pipeline import build, narration_text
    from backend.app.intelligence.knowledge import key
    from backend.app.orchestration.registry import registry
    from .controlled_visual import sources
    os.environ["VIZELUNE_LOCAL_VISUAL"] = "0"
    result = []
    for _, _, _, source in sources():
        plan, _, _, _ = build(uuid4(), source, "", [], registry())
        blocks = {key("con", b):b for b in plan.blocks if b.source_id == "src_primary"}
        concepts = {c.concept_id:c for c in plan.decision.bundle.concepts}
        for scene in plan.decision.bundle.scene_plan.scenes:
            cid = scene.concept_ids[0]
            source = blocks[cid].text
            result.append({"id":scene.scene_id, "source":source, "narration":narration_text(source),
                "objectives":[o.description for o in concepts[cid].learning_objectives]})
    return result


def whole_items():
    """Use the same complete source excerpts as the Luna request."""
    from .controlled_visual import sources
    segmented = items()
    result = []
    for name, sid, _, source in sources():
        matching = [item for item in segmented if item["source"].strip() in source]
        result.append({"id": sid, "source": source, "narration": source,
                       "objectives": [o for item in matching for o in item["objectives"]]})
    return result


def worker():
    from backend.app.veim import visual_generate as vg
    from backend.app.intelligence import visual_intelligence as vi
    records = []
    expand, compile_ = vg.expand_local, vi.compile_proposal
    def traced_expand(raw, source):
        row = {"raw":raw, "stage":"word_expansion"}
        records.append(row)
        try:
            result = expand(raw, source)
            row["stage"] = "visual_compilation"
            return result
        except Exception as exc:
            row["error"] = type(exc).__name__
            row["detail"] = str(exc)[:1000]
            raise
    def traced_compile(*args, **kwargs):
        try:
            result = compile_(*args, **kwargs)
            records[-1]["stage"] = "accepted"
            return result
        except Exception as exc:
            records[-1].update(error=type(exc).__name__, detail=str(exc)[:1000])
            raise
    vg.expand_local, vi.compile_proposal = traced_expand, traced_compile
    requests = json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):
        results = vg.run(requests)
    print(json.dumps({"results":results,"attempt_records":records}, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--worker", action="store_true")
    p.add_argument("--whole-inputs", action="store_true")
    args = p.parse_args()
    if args.worker:
        worker()
        return
    env = {k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL") if k in os.environ}
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", VIZELUNE_ENABLE_LIVE_AI="0")
    data = whole_items() if args.whole_inputs else items()
    proc = subprocess.run([str(Path.cwd() / '.venv-veim-mlx/bin/python'), "-m", "experiments.controlled_qwen_trace", "--worker"],
        input=json.dumps(data), capture_output=True, text=True, timeout=600, env=env)
    if proc.returncode:
        raise SystemExit("Local diagnostic worker failed; no provider request was made.")
    result = json.loads(proc.stdout)
    root = Path("storage/controlled_visual/qwen_whole" if args.whole_inputs
                else "storage/controlled_visual/qwen_reproduction")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    (root / "trace.json").write_text(json.dumps({"kind":"local_reproduction_not_original_capture",
        "inputs":data, **result}, indent=2, ensure_ascii=False))
    print(json.dumps({"trace":str(root.resolve() / 'trace.json'), "attempts":len(result['attempt_records']),
        "accepted":sum(r['stage']=='accepted' for r in result['attempt_records'])}))


if __name__ == "__main__":
    main()
