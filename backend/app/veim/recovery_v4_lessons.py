"""Try the frozen V4 hybrid on the two synthetic lessons, without training."""
import argparse
import json
from pathlib import Path

from .baseline import ROOT
from .pretrained import MODEL_PATH
from .preflight import abstain_without_content
from . import semantic_indexed as v4
from .v5_resources import configure_mlx, enforce, sample


def run(output):
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler
    from scripts.veim_fetch_model import verify_local
    from experiments.veim_recovery_lessons import LESSONS

    if not output.resolve().is_relative_to((ROOT / "storage/veim").resolve()):
        raise ValueError("Keep raw generations in ignored local storage")
    initial = sample(mx)
    enforce(initial, initial)
    verify_local()
    configure_mlx(mx)
    model, tok = load(str(MODEL_PATH), tokenizer_config={"trust_remote_code": False}, trust_remote_code=False)
    model.eval()
    def generate(prompt):
        enforce(sample(mx), initial)
        return "".join(c.text for c in stream_generate(model, tok, prompt=prompt, max_tokens=512,
                                                       sampler=make_sampler(temp=0.0)))
    result = {}
    for name, source in LESSONS.items():
        preflight = abstain_without_content(source)
        if preflight is not None:
            result[name] = {"attempts": 0, "result": preflight}
            continue
        raw = generate(v4.prompt(tok, source))
        checked = v4.validate(source, raw)
        attempts = 1
        if not checked["valid"]:
            raw = generate(v4.repair_prompt(tok, source, "", raw, checked["error"]))
            checked = v4.validate(source, raw)
            attempts += 1
        result[name] = {"attempts": attempts, "result": checked}
    enforce(sample(mx), initial)
    with output.open("x") as f:
        json.dump(result, f, indent=2)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    run(p.parse_args().output)
