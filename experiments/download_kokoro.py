"""Download only approved official Kokoro files; no credentials or uploaded data."""
import hashlib
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "storage/experiments/models/kokoro"
root.mkdir(parents=True, exist_ok=True)
revision = "f3ff3571791e39611d31c381e3a41a3af07b4987"
hashes = {
    "config.json": "5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f",
    "kokoro-v1_0.pth": "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4",
    "voices/af_heart.pt": "0ab5709b8ffab19bfd849cd11d98f75b60af7733253ad0d67b12382a102cb4ff",
}
for name, expected in hashes.items():
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        with path.open("rb") as existing:
            if hashlib.file_digest(existing, "sha256").hexdigest() == expected:
                continue
        raise ValueError(f"Existing model file has an unexpected checksum: {name}")
    url = f"https://huggingface.co/hexgrad/Kokoro-82M/resolve/{revision}/{name}"
    temporary = path.with_suffix(path.suffix + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as output:
            digest = hashlib.sha256()
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
            if digest.hexdigest() != expected:
                raise ValueError("Model file checksum mismatch")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
(root / "revision.txt").write_text(revision + "\n")
