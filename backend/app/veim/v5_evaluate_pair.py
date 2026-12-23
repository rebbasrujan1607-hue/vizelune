"""Run the frozen local comparisons sequentially; never open sealed labels."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .baseline import ROOT
from .v5_train import sha


def run(adapter, output):
    report = json.loads((adapter / "report.json").read_text())
    if report["status"] != "passed" or sha(adapter / "adapters.safetensors") != report["adapter_sha256"]:
        raise ValueError("A completed, checksum-matched pilot is required")
    if not output.resolve().is_relative_to((ROOT / "storage/veim").resolve()):
        raise ValueError("Use ignored local storage")
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    env.pop("OPENAI_API_KEY", None)
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", VIZELUNE_ENABLE_LIVE_AI="0")
    for cohort in ("validation", "development", "lessons"):
        for variant in ("base", "tuned"):
            dest = output / f"{cohort}_{variant}.jsonl"
            cmd = [sys.executable, "-m", "backend.app.veim.v5_eval", "--cohort", cohort, "--output", str(dest)]
            if variant == "tuned":
                cmd += ["--adapter", str(adapter)]
            if variant == "base" and cohort == "validation":
                cmd += ["--with-v4"]
            print("Starting", cohort, variant, flush=True)
            with (output / f"{cohort}_{variant}.log").open("x") as log:
                subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=3600)
            print("Finished", cohort, variant, flush=True)
        if cohort != "lessons":
            subprocess.run([sys.executable, "-m", "backend.app.veim.v5_report", "--cohort", cohort,
                "--base", str(output / f"{cohort}_base.jsonl"), "--tuned", str(output / f"{cohort}_tuned.jsonl"),
                "--report", str(output / f"{cohort}_report.json")], env=env, check=True, timeout=120)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--adapter", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(a.adapter, a.output)
