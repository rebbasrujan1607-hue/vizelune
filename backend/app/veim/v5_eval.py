"""Frozen local inference for V5 and the V4 hybrid. Never opens sealed labels."""
import argparse
import json
from pathlib import Path
import time

from .baseline import ROOT
from .pretrained import MODEL_PATH, REVISION, benchmark_rows
from .v5_data import OUT, Target, messages
from .v5_resources import sample, enforce, configure_mlx
from .v5_train import sha

MAX_TOKENS = 512
BATCH_SIZE = 2


def rows_for(cohort):
    if cohort == "validation":
        return [{"id": r["id"], "source": r["source"]} for r in
                map(json.loads, (OUT / "annotations.jsonl").read_text().splitlines()) if r["split"] == "validation"]
    if cohort == "development":
        return [r for r in benchmark_rows() if r["cohort"] != "capability_challenge"]
    if cohort == "lessons":
        from .lesson_inputs import LESSONS
        return [{"id": r["id"], "source": r["source"]} for r in LESSONS[:4]]
    raise ValueError("Sealed evaluation is not available in this runner")


def parse(source, text):
    try:
        t = Target.model_validate_json(text)
        if t.source_context and t.source_context not in source:
            raise ValueError("Source context is not exact")
        if t.intent in ("source_content", "mixed") and not t.source_context:
            raise ValueError("Content needs source context")
        if t.intent == "knowledge_request" and (t.source_context or not t.knowledge_needed):
            raise ValueError("Knowledge request needs enrichment without invented source")
        if t.intent in ("missing_information", "unsupported_execution") and not t.unresolved:
            raise ValueError("Missing requirement must be explicit")
        return t.model_dump(), None
    except (ValueError, TypeError) as exc:
        return None, type(exc).__name__


def run(cohort, output, adapter=None, with_v4=False, sealed_rows=None):
    import mlx.core as mx
    from mlx_lm import load
    from mlx_lm.generate import batch_generate
    from mlx_lm.sample_utils import make_sampler
    from scripts.veim_fetch_model import verify_local
    if with_v4 and (adapter or cohort != "validation"):
        raise ValueError("V4 comparison uses the unmodified base on validation only")
    adapter_hash = None
    if adapter:
        report = json.loads((adapter / "report.json").read_text())
        adapter_hash = sha(adapter / "adapters.safetensors")
        if report["status"] != "passed" or adapter_hash != report["adapter_sha256"]:
            raise ValueError("Adapter does not match the successful pilot")
    initial = sample(mx)
    enforce(initial, initial)
    verify_local()
    configure_mlx(mx)
    model, tok = load(str(MODEL_PATH), adapter_path=str(adapter) if adapter else None,
                      tokenizer_config={"trust_remote_code": False}, trust_remote_code=False)
    rows = sealed_rows if sealed_rows is not None else rows_for(cohort)
    if sealed_rows is not None and (cohort != "sealed" or not adapter or with_v4):
        raise ValueError("Sealed evaluation requires a frozen adapter")
    def generate(prompts, limit):
        start = time.perf_counter()
        tokens = [tok.encode(p, add_special_tokens=False) for p in prompts]
        result = batch_generate(model, tok, tokens, max_tokens=limit, sampler=make_sampler(temp=0.0),
                                completion_batch_size=BATCH_SIZE, prefill_batch_size=BATCH_SIZE, return_token_ids=True)
        elapsed = time.perf_counter()-start
        return [(text, {"seconds": elapsed/len(prompts), "tokens": len(ids)})
                for text, ids in zip(result.texts, result.token_ids)]
    with output.open("x") as f:
        for start in range(0, len(rows), BATCH_SIZE):
            enforce(sample(mx), initial)
            batch = rows[start:start+BATCH_SIZE]
            prompts = [tok.apply_chat_template(messages(row["source"]), tokenize=False,
                        add_generation_prompt=True, enable_thinking=False) for row in batch]
            generated = generate(prompts, MAX_TOKENS)
            v4_results = [None]*len(batch)
            if with_v4:
                from . import semantic_indexed as v4
                from .preflight import abstain_without_content
                pending = []
                for j, row in enumerate(batch):
                    result = abstain_without_content(row["source"])
                    if result is None:
                        pending.append((j, v4.prompt(tok, row["source"])))
                    else:
                        v4_results[j] = {"result": result, "attempts": 0}
                for attempt in range(2):
                    if not pending:
                        break
                    results = generate([p for _, p in pending], 512)
                    retry = []
                    for (j, _), (raw, _) in zip(pending, results):
                        result = v4.validate(batch[j]["source"], raw)
                        if not result["valid"] and not attempt:
                            retry.append((j, v4.repair_prompt(tok, batch[j]["source"], "", raw, result["error"])))
                        else:
                            v4_results[j] = {"result": result, "attempts": attempt+1}
                    pending = retry
            for j, (row, (text, timing)) in enumerate(zip(batch, generated)):
                target, error = parse(row["source"], text)
                resources = sample(mx)
                enforce(resources, initial)
                rec = {"id": row["id"], "revision": REVISION, "adapter": bool(adapter),
                       "adapter_sha256": adapter_hash, "target": target, "error": error, "output": text,
                       "resources": resources, **timing}
                if with_v4:
                    rec["v4"] = v4_results[j]
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{start+len(batch)}/{len(rows)}", flush=True)
    enforce(sample(mx), initial)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cohort", choices=("validation", "development", "lessons"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--adapter", type=Path)
    p.add_argument("--with-v4", action="store_true")
    a = p.parse_args()
    run(a.cohort, a.output, a.adapter, a.with_v4)
