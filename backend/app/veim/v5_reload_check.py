"""Check the saved adapter's teacher forced loss without updating any weights."""
import argparse
import json
from pathlib import Path

from .pretrained import MODEL_PATH
from .v5_resources import configure_mlx, enforce, sample
from .v5_train import load_data, sha, validation


def check(adapter):
    import mlx.core as mx
    from mlx.utils import tree_flatten
    from mlx_lm import load
    from scripts.veim_fetch_model import verify_local

    report = json.loads((adapter / "report.json").read_text())
    if report["status"] != "passed" or sha(adapter / "adapters.safetensors") != report["adapter_sha256"]:
        raise ValueError("Expected the frozen pilot adapter")
    initial = sample(mx)
    enforce(initial, initial)
    verify_local()
    configure_mlx(mx)
    model, tok = load(str(MODEL_PATH), adapter_path=str(adapter),
                      tokenizer_config={"trust_remote_code": False}, trust_remote_code=False)
    saved = mx.load(str(adapter / "adapters.safetensors"))
    loaded = dict(tree_flatten(model.parameters()))
    differences = [mx.max(mx.abs(loaded[name] - value)) for name, value in saved.items()]
    mx.eval(*differences)
    max_difference = max(float(d.item()) for d in differences)
    if max_difference != 0:
        raise ValueError("Reloaded adapter tensors differ from the saved tensors")
    data, manifest = load_data(tok)
    if manifest["sha256"] != report["dataset_sha256"]:
        raise ValueError("Validation dataset differs from the pilot")
    loss = validation(model, data["valid"], mx, lambda: enforce(sample(mx), initial))
    # Diagnose whether invalid free generation depends on batching. These are
    # already inspected development inputs, not sealed cases or tuning data.
    from mlx_lm import stream_generate
    from mlx_lm.generate import batch_generate
    from mlx_lm.sample_utils import make_sampler
    from .v5_data import messages
    from .v5_eval import MAX_TOKENS, parse, rows_for
    model.eval()
    rows = rows_for("development")[:2]
    prompts = [tok.encode(tok.apply_chat_template(messages(row["source"]), tokenize=False,
                add_generation_prompt=True, enable_thinking=False), add_special_tokens=False) for row in rows]
    batched = batch_generate(model, tok, prompts, max_tokens=MAX_TOKENS, sampler=make_sampler(temp=0.0),
                             completion_batch_size=2, prefill_batch_size=2).texts
    comparison = []
    for row, prompt, batch_text in zip(rows, prompts, batched):
        single = "".join(x.text for x in stream_generate(model, tok, prompt=prompt,
                          max_tokens=MAX_TOKENS, sampler=make_sampler(temp=0.0)))
        comparison.append({"id": row["id"], "identical_text": single == batch_text,
                           "single_valid": parse(row["source"], single)[0] is not None,
                           "batch_valid": parse(row["source"], batch_text)[0] is not None})
        enforce(sample(mx), initial)
    final = sample(mx)
    enforce(final, initial)
    return {"adapter_sha256": report["adapter_sha256"], "tensors_checked": len(saved),
            "max_tensor_difference": max_difference, "rows": len(data["valid"]),
            "recorded_loss": report["validation_after"], "reloaded_loss": loss,
            "absolute_difference": abs(loss - report["validation_after"]),
            "single_vs_batch": comparison, "resources": final}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = check(args.adapter)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
