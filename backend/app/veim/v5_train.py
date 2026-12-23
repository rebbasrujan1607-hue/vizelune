"""Bounded local MLX quantized-base LoRA pilot. Never merges base weights."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import time

from .baseline import ROOT
from .pretrained import MODEL_PATH, REVISION
from .v5_data import OUT
from .v5_resources import sample, enforce, configure_mlx

CONFIG = {"seed": 42, "rank": 8, "num_layers": 4, "keys": ["self_attn.q_proj", "self_attn.v_proj"],
          "scale": 20.0, "dropout": 0.0, "batch_size": 1, "grad_checkpoint": True,
          "mask_prompt": True, "max_seq_length": 768, "learning_rate": 1e-5,
          "optimizer": "Adam", "base_frozen": True, "max_steps": 300, "passes": 1}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024**2), b""):
            h.update(chunk)
    return h.hexdigest()


def load_data(tokenizer):
    manifest = json.loads((OUT / "manifest.json").read_text())
    result = {}
    for split, name in (("train", "train.jsonl"), ("valid", "valid.jsonl")):
        path = OUT / name
        if sha(path) != manifest["sha256"][name]:
            raise ValueError("Frozen dataset checksum mismatch")
        items = []
        for line in path.read_text().splitlines():
            messages = json.loads(line)["messages"]
            tokens = tokenizer.apply_chat_template(messages, tokenize=True, return_dict=False, enable_thinking=False)
            prompt = tokenizer.apply_chat_template(messages[:-1], tokenize=True, return_dict=False,
                                                   add_generation_prompt=True, enable_thinking=False)
            if tokens[:len(prompt)] != prompt or len(tokens) <= len(prompt):
                raise ValueError("Prompt masking boundary is invalid")
            if len(tokens) > CONFIG["max_seq_length"]:
                raise ValueError("Sequence exceeds limit; refusing silent truncation")
            items.append((tokens, len(prompt)))
        if not items:
            raise ValueError("Empty frozen split")
        result[split] = items
    return result, manifest


def weights_hash(model):
    import numpy as np
    from mlx.utils import tree_flatten
    h = hashlib.sha256()
    for name, value in sorted(tree_flatten(model.trainable_parameters())):
        h.update(name.encode())
        h.update(np.asarray(value).tobytes())
    return h.hexdigest()


def batch(mx, item):
    tokens, offset = item
    return mx.array([tokens]), mx.array([[offset, len(tokens)]])


def validation(model, items, mx, guard):
    from mlx_lm.tuner.trainer import default_loss
    model.eval()
    total = count = 0
    for i, item in enumerate(items):
        if i % 4 == 0:
            guard()
        loss, n = default_loss(model, *batch(mx, item))
        mx.eval(loss, n)
        l, k = float(loss.item()), int(n.item())
        if not math.isfinite(l) or k <= 0:
            raise RuntimeError("Nonfinite validation loss")
        total += l*k
        count += k
    model.train()
    return total/count


def run(mode, output, probe_report=None):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm import load
    from mlx_lm.tuner.trainer import default_loss, grad_checkpoint
    from mlx_lm.tuner.utils import linear_to_lora_layers
    from scripts.veim_fetch_model import verify_local

    if not output.resolve().is_relative_to((ROOT / "storage/veim").resolve()):
        raise ValueError("Training output must be in ignored local storage")
    if output.exists():
        raise FileExistsError("Output directory already exists")
    manifest = json.loads((OUT / "manifest.json").read_text())
    if mode == "train":
        if not probe_report:
            raise ValueError("A successful feasibility probe is required")
        probe = json.loads(probe_report.read_text())
        if (probe.get("status") != "passed" or probe.get("mode") != "probe" or
            probe.get("dataset_sha256") != manifest["sha256"] or probe.get("config") != CONFIG):
            raise ValueError("Probe does not match this frozen dataset and configuration")
    initial = sample(mx)
    enforce(initial, initial)
    verify_local()
    configure_mlx(mx)
    mx.random.seed(CONFIG["seed"])
    started = time.perf_counter()
    model, tok = load(str(MODEL_PATH), tokenizer_config={"trust_remote_code": False}, trust_remote_code=False)
    data, manifest = load_data(tok)
    model.freeze()
    linear_to_lora_layers(model, CONFIG["num_layers"], {k: CONFIG[k] for k in ("rank", "scale", "dropout", "keys")})
    params = tree_flatten(model.trainable_parameters())
    if not params or any(n.rsplit(".", 1)[-1] not in ("lora_a", "lora_b") for n, _ in params):
        raise ValueError("Unexpected trainable base parameters")
    if any(not any(k in n for k in CONFIG["keys"]) for n, _ in params):
        raise ValueError("Unexpected adapter projection")
    mx.eval(model.trainable_parameters())
    before = weights_hash(model)
    grad_checkpoint(model.layers[0])
    optimizer = optim.Adam(learning_rate=CONFIG["learning_rate"])
    loss_grad = nn.value_and_grad(model, default_loss)
    output.mkdir(parents=True)
    report = {"mode": mode, "status": "failed", "config": CONFIG, "base_revision": REVISION,
              "dataset_sha256": manifest["sha256"], "initial_resources": initial,
              "trainable_parameters": sum(v.size for _, v in params), "steps": 0,
              "initial_adapter_hash": before, "train_rows": len(data["train"]), "valid_rows": len(data["valid"])}
    def guard():
        current = sample(mx)
        enforce(current, initial)
        return current
    try:
        validation_items = data["valid"][:2] if mode == "probe" else data["valid"]
        report["validation_before"] = validation(model, validation_items, mx, guard)
        model.train()
        order = list(range(len(data["train"])))
        random.Random(CONFIG["seed"]).shuffle(order)
        steps = 8 if mode == "probe" else min(len(order)*CONFIG["passes"], CONFIG["max_steps"])
        if mode == "probe" and len(order) < 8:
            raise ValueError("Probe needs eight distinct training rows")
        with (output / "steps.jsonl").open("x") as log:
            for i, idx in enumerate(order[:steps], 1):
                guard()
                tick = time.perf_counter()
                (loss, tokens), grads = loss_grad(model, *batch(mx, data["train"][idx]))
                squares = [mx.sum(mx.square(v.astype(mx.float32))) for _, v in tree_flatten(grads)]
                norm = mx.sqrt(sum(squares))
                mx.eval(loss, norm)
                lv, gn = float(loss.item()), float(norm.item())
                if not math.isfinite(lv) or not math.isfinite(gn) or gn <= 0:
                    raise RuntimeError("Nonfinite loss or missing gradient")
                optimizer.update(model, grads)
                mx.eval(model.trainable_parameters(), optimizer.state)
                resources = guard()
                event = {"step": i, "loss": lv, "gradient_norm": gn, "seconds": time.perf_counter()-tick,
                         "resources": resources}
                log.write(json.dumps(event) + "\n")
                log.flush()
                report["steps"] = i
                print(f"step {i}/{steps} loss {lv:.4f} {event['seconds']:.2f}s", flush=True)
        after = weights_hash(model)
        if before == after:
            raise RuntimeError("Adapter parameters did not change")
        report["final_adapter_hash"] = after
        report["validation_after"] = validation(model, validation_items, mx, guard)
        if mode == "train":
            mx.save_safetensors(str(output / "adapters.safetensors"), dict(tree_flatten(model.trainable_parameters())))
            (output / "adapter_config.json").write_text(json.dumps({"fine_tune_type": "lora", "num_layers": 4,
                "lora_parameters": {k: CONFIG[k] for k in ("rank", "scale", "dropout", "keys")}}, indent=2) + "\n")
            report["adapter_sha256"] = sha(output / "adapters.safetensors")
        report["status"] = "passed"
    except BaseException as exc:
        report["error"] = type(exc).__name__ + ": " + str(exc)[:160]
        raise
    finally:
        report["seconds"] = time.perf_counter()-started
        report["final_resources"] = sample(mx)
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("probe", "train"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--probe-report", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.mode, a.output, a.probe_report), indent=2))
