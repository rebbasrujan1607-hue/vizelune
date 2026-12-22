"""Fetch only the approved pinned MLX model, with bounded disk and hash checks."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REPO = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
REVISION = "50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b"
MODEL = ROOT / "storage/veim/models/qwen3-4b-2507-4bit"
ENV = ROOT / ".venv-veim-mlx"
MAX_NEW = 5 * 1024**3
MIN_FREE = 12 * 1024**3
FILES = ("config.json", "generation_config.json", "model.safetensors", "model.safetensors.index.json",
         "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "added_tokens.json",
         "chat_template.jinja", "merges.txt", "vocab.json")
PINNED = {
    "config.json": "ce8b8eccd1cdf6d8a30767f58e8ff858dd15eab5",
    "generation_config.json": "432531a002c181a19de338313d2375e9d7494d7e",
    "model.safetensors": "2a73c6c248601ab904e035548abd8e6abb65ea27dcb5f342fb0a8910eb44173f",
    "model.safetensors.index.json": "4741a210f9920c2949ca73bbb2a7ce9583e7fd83",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
    "tokenizer_config.json": "474bbcd82077828bdec32b8dbc1826cdff2a792a",
    "special_tokens_map.json": "ac23c0aaa2434523c494330aeb79c58395378103",
    "added_tokens.json": "b54f9135e44c1e81047e8d05cb027af8bc039eed",
    "chat_template.jinja": "a18870ad4ba26ac6c43758fc506c1bb6ff206bb4",
    "merges.txt": "31349551d90c7606f325fe0f11bbb8bd5fa0d7c7",
    "vocab.json": "4783fe10ac3adce15ac8f358ef5462739852c569",
}


def tree_bytes(path):
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file() and not p.is_symlink()) if path.exists() else 0


def metadata():
    url = f"https://huggingface.co/api/models/{REPO}/revision/{REVISION}?blobs=true"
    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.load(response)
    if data["sha"] != REVISION or data.get("cardData", {}).get("license") != "apache-2.0":
        raise ValueError("Unexpected model revision or license")
    siblings = {f["rfilename"]: f for f in data["siblings"]}
    if not all(n in siblings and isinstance(siblings[n].get("size"), int) for n in FILES):
        raise ValueError("Missing pinned model file metadata")
    return siblings


def digest_file(path, info):
    lfs = info.get("lfs") or {}
    digest = hashlib.sha256() if lfs.get("sha256") else hashlib.sha1()
    if not lfs.get("sha256"):
        digest.update(f"blob {info['size']}\0".encode())
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest() == (lfs.get("sha256") or info["blobId"])


def verify_local():
    for name, digest in PINNED.items():
        path = MODEL / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or linked model file")
        info = {"size": path.stat().st_size, "blobId": digest}
        if len(digest) == 64:
            info["lfs"] = {"sha256": digest}
        if not digest_file(path, info):
            raise ValueError("Pinned model checksum mismatch")


def fetch(download=False):
    files = metadata()
    if MODEL.resolve().is_relative_to(ROOT) is False:
        raise ValueError("Model directory is outside the workspace")
    missing = []
    for name in FILES:
        path = MODEL / name
        if path.is_symlink():
            raise ValueError("Linked model files are not allowed")
        if path.exists():
            if not path.is_file() or not digest_file(path, files[name]):
                raise ValueError("Existing model file does not match the pinned revision")
        else:
            missing.append(name)
    remaining = sum(files[n]["size"] for n in missing)
    allocation = tree_bytes(ENV) + tree_bytes(MODEL) + remaining
    free = shutil.disk_usage(ROOT).free
    if allocation > MAX_NEW or free - remaining < MIN_FREE:
        raise ValueError("Approved disk allocation or free-space floor would be exceeded")
    if download:
        MODEL.mkdir(parents=True, exist_ok=True)
        for name in missing:
            target = MODEL / name
            partial = MODEL / (name + ".part")
            url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
            opened = False
            try:
                with urllib.request.urlopen(url, timeout=120) as response, partial.open("xb") as out:
                    opened = True
                    size = 0
                    while chunk := response.read(4 * 1024**2):
                        size += len(chunk)
                        if size > files[name]["size"]:
                            raise ValueError("Model file exceeded declared size")
                        out.write(chunk)
                if size != files[name]["size"] or not digest_file(partial, files[name]):
                    raise ValueError("Model file failed integrity verification")
                partial.rename(target)
            except BaseException:
                if opened:
                    partial.unlink(missing_ok=True)
                raise
    return {"revision": REVISION, "remaining_bytes": remaining, "projected_allocation_bytes": allocation,
            "free_bytes": free, "downloaded": download}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(fetch(args.download), indent=2))
    except Exception as exc:
        # Never print signed redirect URLs or response bodies.
        raise SystemExit(f"Model setup failed: {type(exc).__name__}") from None
