"""One final validation-guided attempt for failed synthetic benchmark cases."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

from .pretrained import benchmark_rows
from .semantic_indexed import repair_prompt, validate
from .preflight import abstain_without_content
from scripts import veim_fetch_model as pinned


def run(model_path, previous, output, skip_instruction_only=False):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", VIZELUNE_ENABLE_LIVE_AI="0")
    if shutil.disk_usage(output.parent).free < pinned.MIN_FREE:
        raise ValueError("12 GiB storage floor not met")
    pinned.MODEL = model_path.resolve()
    pinned.verify_local()
    rows = benchmark_rows()
    records = [json.loads(s) for s in previous.read_text().splitlines()]
    if [r["id"] for r in rows] != [r["id"] for r in records]:
        raise ValueError("Incomplete benchmark")
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler
    model, tokenizer = load(str(pinned.MODEL), tokenizer_config={"trust_remote_code":False}, trust_remote_code=False)
    with output.open("x") as out:
        for row, record in zip(rows, records):
            if not record["valid"] and not (skip_instruction_only and abstain_without_content(row["source"]) is not None):
                attempts = record.get("attempts", [])
                if len(attempts) != 2:
                    raise ValueError("Expected exactly two prior attempts")
                error = validate(row["source"], record["output"]).get("error", record["error"])
                prompt = repair_prompt(tokenizer, row["source"], "", record["output"], error)
                start = time.perf_counter()
                chunks, last = [], None
                for response in stream_generate(model, tokenizer, prompt=prompt, max_tokens=512, sampler=make_sampler(temp=0.0)):
                    chunks.append(response.text); last=response
                text = "".join(chunks)
                result = validate(row["source"], text)
                attempts.append({"valid":result["valid"], "error":result.get("error"), "output":text,
                                 "generation_tokens":getattr(last,"generation_tokens",None),
                                 "prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest()})
                for k in ("plan", "blueprint", "checks", "indexed_plan", "error"):
                    record.pop(k, None)
                record["previous_prompt_sha256"] = record.pop("prompt_sha256", None)
                record.update(result, output=text, attempts=attempts, planner="indexed-specific-retry-v4",
                              prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                              prompt_tokens=getattr(last,"prompt_tokens",None),
                              generation_tokens=getattr(last,"generation_tokens",None))
                record["seconds"] += time.perf_counter()-start
            out.write(json.dumps(record, ensure_ascii=False)+"\n"); out.flush()


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for arg in ("model", "previous", "output"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--skip-instruction-only",action="store_true")
    a=p.parse_args(); run(a.model,a.previous,a.output,a.skip_instruction_only)
