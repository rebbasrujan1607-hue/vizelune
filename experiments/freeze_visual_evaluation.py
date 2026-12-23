"""Freeze/check the code and contracts before selecting cross-domain evaluation inputs."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def fingerprint():
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    ).decode().split("\0")
    files = {}
    for name in sorted(set(paths)):
        path = Path(name)
        if (not name or not path.is_file() or not name.startswith(
                ("backend/", "frontend/src/", "shared/", "tests/", "experiments/", "docs/contracts/"))
                or path.suffix not in (".py", ".ts", ".tsx", ".json", ".css")):
            continue
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    current = fingerprint()
    if args.freeze:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        with args.manifest.open("x", encoding="utf-8") as f:
            json.dump(current, f, indent=2)
            f.write("\n")
    elif json.loads(args.manifest.read_text(encoding="utf-8")) != current:
        raise SystemExit("Frozen implementation has changed")
    print("Frozen files:", len(current))


if __name__ == "__main__":
    main()
