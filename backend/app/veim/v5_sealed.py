"""One-shot, gated research evaluation. Never writes decrypted labels."""
import argparse
import hashlib
import json
from pathlib import Path

from .baseline import ROOT
from .unseal import SEALED, unseal
from .v5_eval import run
from .v5_gate import decide
from .v5_report import classify, multivalue, read, v5_prediction
from .v5_train import sha


def evaluate(adapter, validation, development, output, key):
    gate = decide(json.loads(validation.read_text()), json.loads(development.read_text()))
    digest = sha(adapter / "adapters.safetensors")
    if not gate["eligible_for_one_shot_sealed"] or gate["adapter_sha256"] != digest:
        raise ValueError("Frozen candidate did not pass the research gate")
    if not output.resolve().is_relative_to((ROOT / "storage/veim").resolve()):
        raise ValueError("Use ignored local storage")
    manifest = json.loads((SEALED / "manifest.json").read_text())
    if sha(SEALED / "inputs.jsonl") != manifest["input_sha256"] or not key.is_file():
        raise ValueError("Holdout inputs or reviewer key unavailable")
    rows = read(SEALED / "inputs.jsonl")
    if len(rows) != manifest["rows"]:
        raise ValueError("Holdout count mismatch")
    # Exclusive directory is the one-shot marker, including after interruption.
    output.mkdir(parents=True, exist_ok=False)
    (output / "attempt.json").write_text(json.dumps(gate, indent=2) + "\n")
    run("sealed", output / "predictions.jsonl", adapter, sealed_rows=rows)
    predictions = read(output / "predictions.jsonl")
    plain = unseal(SEALED, key)
    try:
        labels = [json.loads(line) for line in plain.decode().splitlines() if line.strip()]
    finally:
        del plain
    if [r["id"] for r in labels] != [r["id"] for r in predictions]:
        raise ValueError("Sealed label IDs do not match predictions")
    preds = [v5_prediction(r["target"]) for r in predictions]
    if not all("intent" in r and "method" in r and "visual_form" in r and "capabilities" in r for r in labels):
        raise ValueError("Sealed label format does not support the common metrics")
    result = {"adapter_sha256": digest, "rows": len(labels),
              "scope": "one-shot synthetic agreement; not independent educational review",
              "valid": sum(p["valid"] for p in preds),
              **{k: classify([r[k] for r in labels], [p[k] for p in preds])
                 for k in ("intent", "method", "visual_form")},
              "capabilities": multivalue([r["capabilities"] for r in labels], [p["capabilities"] for p in preds])}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("adapter", "validation", "development", "output", "key"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    evaluate(a.adapter, a.validation, a.development, a.output, a.key)
