"""Frozen-model, development-only structured and teaching diagnostics. No training."""
import argparse
import json
from pathlib import Path
from typing import Literal

from ..contracts.common import Model
from .contracts import Intent, Method, Visual
from .pretrained import MODEL_PATH
from .propose import propose
from .v5_data import messages
from .v5_eval import rows_for
from .v5_resources import configure_mlx, enforce, sample
from .v5_train import sha

IDS = ("cell_respiration_1", "moment_arm_2", "scope_local_2", "variance_calc_2",
       "velocity_axes_2", "conditional_probability_3")
METHODS = ("definition", "sequence", "comparison", "worked_example", "formula", "code", "diagram", "graph", "none")
INTENTS = ("content", "instruction_only", "mixed", "unknown")
VISUAL = {"definition": "text", "sequence": "sequence", "comparison": "comparison",
          "worked_example": "text", "formula": "formula", "code": "code", "diagram": "diagram",
          "graph": "graph", "none": "text"}


class Choice(Model):
    intent: Intent
    method: Method | Literal["none"]


def compile_choice(source, value):
    choice = Choice.model_validate_json(value)
    local = propose(source)
    issues = list(local.unresolved)
    if choice.intent != local.intent:
        issues.append("Model intent differs from source partition.")
    if choice.method == "none" and local.objectives:
        issues.append("Content has no teaching method.")
    if not local.objectives:
        issues.append("No source content to teach; reviewed knowledge required.")
    return {"choice": choice.model_dump(), "visual": VISUAL[choice.method],
            "source_spans": [s.model_dump() for s in local.spans],
            "unresolved": list(dict.fromkeys(issues)), "semantic_status": "unverified"}


def trie_for(tokenizer):
    """Finite language of valid compact JSON; EOS is allowed only at a leaf."""
    root = {}
    for intent in INTENTS:
        for method in METHODS:
            text = json.dumps({"intent": intent, "method": method}, separators=(",", ":"))
            node = root
            for token in tokenizer.encode(text, add_special_tokens=False):
                node = node.setdefault(token, {})
            node[None] = {}
    return root


def constrained_generate(model, tok, prompt, root, mx, limit=64):
    """Greedy token-by-token decoding in the finite JSON language."""
    from mlx_lm.models.cache import make_prompt_cache
    cache = make_prompt_cache(model)
    ids = tok.encode(prompt, add_special_tokens=False)
    logits = model(mx.array([ids]), cache=cache)[:, -1, :]
    node, result = root, []
    for _ in range(limit):
        allowed = [k for k in node if k is not None]
        if None in node:
            allowed.append(tok.eos_token_id)
        if not allowed:
            raise ValueError("Empty JSON grammar state")
        candidates = mx.array(allowed)
        token = int(candidates[mx.argmax(logits[0, candidates])].item())
        if token == tok.eos_token_id:
            return {"text": tok.decode(result), "tokens": len(result), "finish": "stop"}
        result.append(token)
        node = node[token]
        logits = model(mx.array([[token]]), cache=cache)[:, -1, :]
    raise ValueError("Constrained output exceeded its token limit")


CHOICE_PROMPT = ("Classify the educational input. Return only compact JSON with keys intent and method. "
    "Intent: content, instruction_only, mixed, unknown. Method: definition, sequence, comparison, "
    "worked_example, formula, code, diagram, graph, none. Choose none when no method can be supported. "
    "Do not treat instructions as source facts.")
TEACH_PROMPT = ("Suggest a concise teaching plan for this input. Use six short labeled lines: "
    "Objective, Prerequisite, Example, Misconception, Sequence, Visual. "
    "Distinguish source facts from suggestions; say unknown when unsupported. "
    "For a request without content, identify what knowledge needs verification. No JSON.")


def run(output):
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler
    from scripts.veim_fetch_model import verify_local
    from .baseline import ROOT
    adapter = ROOT / "storage/veim/v5_pilot"
    report = json.loads((adapter / "report.json").read_text())
    if sha(adapter / "adapters.safetensors") != report["adapter_sha256"] or report["status"] != "passed":
        raise ValueError("Frozen adapter mismatch")
    if not output.resolve().is_relative_to((ROOT / "storage/veim").resolve()):
        raise ValueError("Keep raw generations in ignored local storage")
    rows = {r["id"]: r for r in rows_for("validation")}
    initial = sample(mx)
    enforce(initial, initial)
    verify_local()
    configure_mlx(mx)
    output.mkdir(parents=True, exist_ok=False)
    for variant in ("base", "tuned"):
        model, tok = load(str(MODEL_PATH), adapter_path=str(adapter) if variant == "tuned" else None,
                          tokenizer_config={"trust_remote_code": False}, trust_remote_code=False)
        model.eval()
        grammar = trie_for(tok)
        def generate(prompt, limit, constrained=False):
            enforce(sample(mx), initial)
            if constrained:
                return constrained_generate(model, tok, prompt, grammar, mx, limit)
            kwargs = {"sampler": make_sampler(temp=0.0)}
            chunks = list(stream_generate(model, tok, prompt=prompt, max_tokens=limit, **kwargs))
            return {"text": "".join(c.text for c in chunks), "tokens": chunks[-1].generation_tokens,
                    "finish": chunks[-1].finish_reason}
        def prompt(system, source):
            return tok.apply_chat_template([{"role": "system", "content": system},
                {"role": "user", "content": source}], tokenize=False, add_generation_prompt=True,
                enable_thinking=False)
        with (output / f"{variant}.jsonl").open("x") as out:
            for id_ in IDS:
                source = rows[id_]["source"]
                choice = generate(prompt(CHOICE_PROMPT, source), 64, True)
                compiled = compile_choice(source, choice["text"])
                teaching = generate(prompt(TEACH_PROMPT, source), 192)
                rec = {"id": id_, "choice": choice, "compiled": compiled, "teaching": teaching}
                if id_ in IDS[:2]:
                    original = tok.apply_chat_template(messages(source), tokenize=False,
                        add_generation_prompt=True, enable_thinking=False)
                    # Match the empty thinking prefix inserted in full training chats.
                    rec["prefill_diagnostic"] = generate(original + "<think>\n\n</think>\n\n", 512)
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                print(variant, id_, flush=True)
        del model
        mx.clear_cache()
    enforce(sample(mx), initial)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
