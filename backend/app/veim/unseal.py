"""Explicit reviewer-only holdout unsealing. Never called by training or evaluation."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import subprocess

from .baseline import ROOT

SEALED = ROOT / "data/veim/sealed_v4"


def unseal(directory, key_path):
    manifest = json.loads((directory/"manifest.json").read_text())
    key = json.loads(key_path.read_text())
    ciphertext = (directory/"labels.enc").read_bytes()
    if hashlib.sha256((directory/"inputs.jsonl").read_bytes()).hexdigest() != manifest["input_sha256"]:
        raise ValueError("Holdout inputs changed")
    mac = hmac.new(bytes.fromhex(key["mac_key"]), ciphertext, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, manifest["ciphertext_hmac_sha256"]):
        raise ValueError("Holdout authentication failed")
    return subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
        "-pass", "stdin", "-in", str(directory/"labels.enc")], input=(key["password"]+"\n").encode(),
        capture_output=True, check=True, timeout=60).stdout


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--authorize-final-review", action="store_true", required=True)
    a=p.parse_args()
    data=unseal(SEALED, a.key)
    with a.output.open("xb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
