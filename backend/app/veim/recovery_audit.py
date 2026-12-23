"""Read-only audit of frozen V5 outputs and local tokenizer boundaries."""
import argparse
from collections import Counter
import json
from pathlib import Path

from .baseline import ROOT
from .pretrained import MODEL_PATH
from .v5_data import OUT, Target, messages
from .v5_eval import MAX_TOKENS, rows_for


def raw_audit(directory):
    result = {}
    for variant in ("base", "tuned"):
        rows = [json.loads(line) for cohort in ("validation", "development")
                for line in (directory / f"{cohort}_{variant}.jsonl").read_text().splitlines()]
        errors, samples = Counter(), []
        for row in rows:
            try:
                Target.model_validate_json(row["output"])
            except ValueError as exc:
                errors.update(f"{'.'.join(map(str, e['loc'])) or 'root'}:{e['type']}"
                              for e in exc.errors(include_input=False, include_url=False))
        for row in rows[:2]:
            samples.append({"id": row["id"], "prefix": row["output"][:180],
                            "suffix": row["output"][-80:], "tokens": row["tokens"]})
        result[variant] = {"rows": len(rows), "valid": sum(r["target"] is not None for r in rows),
            "at_token_cap": sum(r["tokens"] >= MAX_TOKENS for r in rows),
            "starts_object": sum(r["output"].lstrip().startswith("{") for r in rows),
            "ends_object": sum(r["output"].rstrip().endswith("}") for r in rows),
            "min_tokens": min(r["tokens"] for r in rows), "max_tokens": max(r["tokens"] for r in rows),
            "schema_errors": dict(errors.most_common()), "synthetic_samples": samples}
    return result


def tokenizer_audit():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(MODEL_PATH), local_files_only=True, trust_remote_code=False)
    counts, lengths, ends, examples = Counter(), [], Counter(), []
    for split in ("train", "valid"):
        for line in (OUT / f"{split}.jsonl").read_text().splitlines():
            chat = json.loads(line)["messages"]
            full = tok.apply_chat_template(chat, tokenize=True, return_dict=False, enable_thinking=False)
            prompt = tok.apply_chat_template(chat[:-1], tokenize=True, return_dict=False,
                                             add_generation_prompt=True, enable_thinking=False)
            text = tok.apply_chat_template(chat[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=False)
            infer = tok.encode(text, add_special_tokens=False)
            counts["rows"] += 1
            counts["training_prefix_matches"] += full[:len(prompt)] == prompt
            counts["inference_prompt_matches"] += infer == prompt
            counts["completion_within_512"] += len(full)-len(prompt) <= MAX_TOKENS
            lengths.append(len(full)-len(prompt))
            ends.update([str(tok.convert_ids_to_tokens(full[-2:]))])
            if not examples:
                examples.append({"prompt_tail": tok.convert_ids_to_tokens(prompt[-5:]),
                    "completion_start": tok.convert_ids_to_tokens(full[len(prompt):len(prompt)+6]),
                    "completion_tail": tok.convert_ids_to_tokens(full[-5:]),
                    "target_key_order": list(json.loads(chat[-1]["content"]))})
    return {**counts, "completion_token_range": [min(lengths), max(lengths)],
            "template_endings": dict(ends), "tokenizer_eos_id": tok.eos_token_id, "example": examples[0]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=ROOT / "storage/veim/v5_evaluation_batch2")
    parser.add_argument("--tokenizer", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {"raw": raw_audit(args.runs)}
    if args.tokenizer:
        result["tokenizer"] = tokenizer_audit()
    with args.output.open("x") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
