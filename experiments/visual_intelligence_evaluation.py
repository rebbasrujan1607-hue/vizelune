"""Compare local normal-job visual planners without live AI or authored scenes."""
import argparse
import json
import os
import re
import time
from pathlib import Path
from uuid import uuid4


def submit(client, root, name, source):
    from sqlalchemy import text
    from experiments.creative_closure_review import review
    started = time.monotonic()
    response = client.post("/api/v1/jobs", files={"explanation": (None, source)})
    response.raise_for_status()
    job = response.json()["job_id"]
    while time.monotonic()-started < 1200:
        response = client.get(f"/api/v1/jobs/{job}")
        response.raise_for_status()
        status = response.json()
        if status["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(1)
    else:
        raise TimeoutError("Local job exceeded evaluation limit")
    with client.app.state.engine.connect() as db:
        raw = db.execute(text("SELECT report_json FROM generation_outputs WHERE job_id=:id"), {"id":job}).scalar_one()
    report = json.loads(raw) if raw else {}
    (root / f"{name}-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    result = {"job_id":job, "status":status["status"], "wall_seconds":round(time.monotonic()-started, 2),
              "visual_planning": report.get("visual_planning", []), "error":status.get("error_message")}
    if status["status"] == "completed":
        video = client.get(f"/api/v1/jobs/{job}/video")
        video.raise_for_status()
        dest = root / f"{name}.mp4"
        dest.write_bytes(video.content)
        result.update(video=str(dest), review=review(dest, root / f"{name}-report.json"))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("inputs", type=Path)
    p.add_argument("--variant", choices=("deterministic", "qwen", "both"), default="both")
    args = p.parse_args()
    os.environ["VIZELUNE_ENABLE_LIVE_AI"] = "0"
    os.environ.pop("VIZELUNE_CREATIVE_GRANT", None)
    from fastapi.testclient import TestClient
    from backend.app.core.config import Settings
    from backend.app.main import create_app
    paths = sorted(args.inputs.glob("*.txt"))
    if not paths or any(not re.fullmatch(r"[a-z0-9-]+", f.stem) for f in paths):
        raise SystemExit("Expected lowercase hyphenated text files")
    root = Path("storage/visual_intelligence") / str(uuid4())
    root.mkdir(parents=True, mode=0o700)
    settings = Settings(storage_dir=root, database_url=f"sqlite:///{root.resolve() / 'jobs.sqlite3'}",
                        generation_enabled=True)
    variants = ("deterministic", "qwen") if args.variant == "both" else (args.variant,)
    results = {}
    with TestClient(create_app(settings)) as client:
        for variant in variants:
            os.environ["VIZELUNE_LOCAL_VISUAL"] = "1" if variant == "qwen" else "0"
            for path in paths:
                name = variant + "-" + path.stem
                results[name] = submit(client, root, name, path.read_text(encoding="utf-8"))
                print(name, results[name]["status"], flush=True)
    (root / "summary.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(root.resolve())


if __name__ == "__main__":
    main()
