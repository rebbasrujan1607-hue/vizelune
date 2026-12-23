"""Local application-path benchmarks. No grants or model calls are enabled."""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

from backend.app.core.config import Settings
from backend.app.main import create_app
from experiments.product_first_benchmarks import SOURCES, submit

# Reserved transfer input: do not tune the implementation against this example.
TRANSFER = """# Thermal expansion

When most solids warm up, their particles vibrate more strongly around their positions.
The average separation can increase, making the solid slightly larger.

For example, a metal bridge expands in hot weather. An expansion joint leaves room for that change in length.

Cooling usually reverses the change. The joint can narrow as the bridge contracts."""


def main():
    from fastapi.testclient import TestClient
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", action="append", choices=[*SOURCES, "thermal-transfer"], required=True)
    args = parser.parse_args()
    os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
    os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
    root = Path("storage/creative_closure") / str(uuid4())
    root.mkdir(parents=True, mode=0o700)
    settings = Settings(storage_dir=root, database_url=f"sqlite:///{root / 'jobs.sqlite3'}", generation_enabled=True)
    results = {}
    with TestClient(create_app(settings)) as client:
        for name in args.case:
            results[name] = submit(client, root, name, (SOURCES | {"thermal-transfer": TRANSFER})[name])
            print(name, results[name]["status"], flush=True)
    (root / "summary.json").write_text(json.dumps(results, indent=2))
    print(root.resolve(), flush=True)


if __name__ == "__main__":
    main()
