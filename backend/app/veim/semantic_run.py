"""Offline pinned-model generation. Output is synthetic evidence, never execution input."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import time

from .semantic import prompt, validate_semantic
from .pretrained import benchmark_rows, supplement_rows, REVISION
from scripts import veim_fetch_model as pinned


def run(model_path, output, mode, indexed=False, repair=False, preflight=False):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
    if shutil.disk_usage(output.parent).free < pinned.MIN_FREE:
        raise ValueError("12 GiB free storage floor not met")
    pinned.MODEL = model_path.resolve()
    pinned.verify_local()  # hash verification, no network
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler
    model, tokenizer = load(str(pinned.MODEL), tokenizer_config={"trust_remote_code": False}, trust_remote_code=False)
    from .lesson_inputs import LESSONS, lesson_instructions
    if indexed:
        from . import semantic_indexed as planner
        make_prompt, validate = planner.prompt, planner.validate
    else:
        make_prompt, validate = prompt, validate_semantic
    rows = (benchmark_rows() if mode == "benchmark" else supplement_rows() if mode == "semantic" else
            LESSONS if mode == "lessons" else
            [{"id": "smoke", "source": "A perimeter is the distance around a shape."}])
    with output.open("x") as f:
        for row in rows:
            instructions = lesson_instructions(row) if mode == "lessons" else ""
            if preflight:
                from .preflight import abstain_without_content
                abstention = abstain_without_content(row["source"], instructions)
                if abstention is not None:
                    f.write(json.dumps({"id":row["id"], "revision":REVISION, "planner":"preflight-v1",
                        "seconds":0, "generation_tokens":0, "attempts":[],
                        "output":json.dumps(abstention["plan"]), **abstention}) + "\n")
                    f.flush()
                    continue
            p = make_prompt(tokenizer, row["source"], instructions)
            start = time.perf_counter()
            attempts = []
            for attempt in range(2 if repair else 1):
                chunks, last = [], None
                for response in stream_generate(model, tokenizer, prompt=p, max_tokens=512, sampler=make_sampler(temp=0.0)):
                    chunks.append(response.text)
                    last = response
                text = "".join(chunks)
                result = validate(row["source"], text, instructions)
                if mode == "lessons" and result["valid"] and not any(
                    d["method"] == "sequence" and d["visual"] == "sequence"
                    for d in result["plan"]["pedagogy"]
                ):
                    result = {"valid":False, "error":"Requested sequence method and visualization are missing"}
                if mode == "lessons" and result["valid"] and result["blueprint"]["unresolved"]:
                    result = {"valid":False, "error":"Unresolved requirements: " + "; ".join(result["blueprint"]["unresolved"])}
                attempts.append({"valid":result["valid"], "error":result.get("error"),
                                 "output":text, "generation_tokens":getattr(last,"generation_tokens",None)})
                if result["valid"] or not repair or attempt:
                    break
                p = planner.repair_prompt(tokenizer, row["source"], instructions, text, result["error"])
            record = {"id": row["id"], "revision": REVISION, "planner": "indexed-v1" if indexed else "quoted-v1",
                      "prompt_sha256": hashlib.sha256(p.encode()).hexdigest(),
                      "seconds": time.perf_counter()-start, "generation_tokens": getattr(last, "generation_tokens", None),
                      "prompt_tokens": getattr(last, "prompt_tokens", None), "output": text,
                      "peak_mlx_gb": getattr(last, "peak_memory", None),
                      "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "attempts": attempts, **result}
            if repair:
                record["planner"] = "indexed-specific-repair-v4"
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            print(row["id"], "valid" if record["valid"] else record["error"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--mode", choices=("smoke", "benchmark", "semantic", "lessons"), required=True)
    p.add_argument("--indexed", action="store_true")
    p.add_argument("--repair", action="store_true", help="One validation-guided retry; requires --indexed")
    p.add_argument("--preflight", action="store_true", help="Abstain on source-only instructions before generation")
    a = p.parse_args()
    if a.repair and not a.indexed:
        p.error("--repair requires --indexed")
    run(a.model, a.output, a.mode, a.indexed, a.repair, a.preflight)
