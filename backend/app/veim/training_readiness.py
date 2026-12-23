"""Read-only QLoRA compatibility probe. Never constructs an optimizer or trains."""
import argparse
import json
import math
from pathlib import Path
import shutil

from .baseline import ROOT
from scripts.veim_fetch_model import MIN_FREE, verify_local


def lengths(model_path, data_path, preview=False):
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True, trust_remote_code=False)
    results = []
    for line in data_path.read_text().splitlines():
        row = json.loads(line)
        if preview and row["mapping_issues"]:
            continue
        messages = row["messages"]
        whole = tok.apply_chat_template(messages, tokenize=True, return_dict=False)
        prompt = tok.apply_chat_template(messages[:-1], tokenize=True, return_dict=False,
                                         add_generation_prompt=True)
        results.append((len(whole), len(prompt), whole[:len(prompt)] == prompt))
    n = sorted(x[0] for x in results)
    if not n:
        return {"rows":0}
    return {"rows":len(n), "min":n[0], "median":n[len(n)//2], "p95":n[math.ceil(.95*len(n))-1],
            "max":n[-1], "over_1024":sum(x>1024 for x in n),
            "no_completion_tokens":sum(a<=b for a,b,_ in results),
            "prompt_prefix_mismatch":sum(not match for _,_,match in results)}


def probe(model_path, attach=False):
    if shutil.disk_usage(model_path).free < MIN_FREE:
        raise ValueError("12 GiB free storage floor not met")
    import scripts.veim_fetch_model as pinned
    pinned.MODEL = model_path.resolve()
    verify_local()
    report = {"train":False, "training_started":False,
              "lengths":{s:lengths(model_path, ROOT/"data/veim/blueprints_v3"/(s+".jsonl"))
                         for s in ("train","valid")}}
    preview = ROOT/"data/veim/review_v4/semantic_preview.jsonl"
    if preview.exists():
        report["semantic_preview_lengths_mapping_clean"] = lengths(model_path, preview, preview=True)
    if attach:
        import mlx.core as mx
        from mlx.utils import tree_flatten
        from mlx_lm import load
        from mlx_lm.tuner.utils import linear_to_lora_layers
        model,_=load(str(model_path), tokenizer_config={"trust_remote_code":False}, trust_remote_code=False)
        model.freeze()
        linear_to_lora_layers(model, 4, {"rank":8,"dropout":0.0,"scale":20.0,
            "keys":["self_attn.q_proj","self_attn.v_proj"]})
        params=tree_flatten(model.trainable_parameters())
        mx.eval([v for _,v in params])
        report["untrained_adapter"]={"tensors":len(params), "parameters":sum(v.size for _,v in params),
            "bytes":sum(v.nbytes for _,v in params), "peak_mlx_gb":mx.get_peak_memory()/1e9,
            "keys":[k for k,_ in params], "saved":False}
    return report


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--probe-lora",action="store_true",help="Attach untrained adapters in memory only")
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    with a.report.open("x") as f:
        json.dump(probe(a.model,a.probe_lora),f,indent=2); f.write("\n")
