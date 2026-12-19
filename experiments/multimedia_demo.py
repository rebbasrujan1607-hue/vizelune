"""Exercise the actual local HTTP job API. Outputs stay in ignored storage."""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from backend.app.engines.media import probe
from experiments.quality_cases import CASES as QUALITY_CASES, EXPECTED_FAILURES

CASES = {
    "programming": "# Java threads\nA Java thread runs a task. Calling start schedules the thread to run.\n\n```java\nclass Worker implements Runnable {\n  public void run() { }\n}\n```",
    "digital": "An AND gate outputs one only when both inputs are one. For inputs one and zero, the output is zero.",
    "mathematics": "Simplify: x^2 + 2*x",
    "science": "Evaporation occurs when molecules leave a liquid surface. Cooling water vapor can form liquid droplets through condensation.",
    "mixed": "# Mutex\nA mutex protects a critical section.\n\n# Throughput\nThroughput counts work per unit time.",
    "mindmap": "# Base\nA base concept introduces the topic.\n\n# Child\nRequires: Base\nMind map: show the prerequisite relationship.",
    "graph": "Graph: (0, 1), (1, 2), (2, 4)\nThe measured values increase as x increases.",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["phase9", "quality"], default="phase9")
    parser.add_argument("--case", choices=[*dict.fromkeys([*CASES, *QUALITY_CASES]), "all"], default="all")
    parser.add_argument("--output", type=Path, default=Path("storage/phase9_demos"))
    args = parser.parse_args()
    cases = CASES if args.suite == "phase9" else QUALITY_CASES
    if args.case != "all" and args.case not in cases:
        parser.error("The selected case does not belong to this suite")
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "VIZELUNE_STORAGE_DIR": str(root),
           "VIZELUNE_DATABASE_URL": f"sqlite:///{root / 'jobs.sqlite3'}", "VIZELUNE_ENABLE_LIVE_AI": "0",
           "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PIP_NO_INDEX": "1"}
    env.pop("OPENAI_API_KEY", None)
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1",
        "--port", str(port), "--log-level", "error"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    results = {}
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10) as client:
            for _ in range(100):
                try:
                    if client.get("/health").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                if server.poll() is not None:
                    raise RuntimeError("Local API failed to start")
                time.sleep(0.2)
            else:
                raise RuntimeError("Local API did not start")
            for name, text in cases.items():
                if args.case not in ("all", name):
                    continue
                start = time.monotonic()
                files = [("explanation", (None, text))]
                if name in {"mixed", "hybrid"}:
                    files.append(("files", ("mutex.md", b"A mutex protects a critical section from concurrent access.", "text/plain")))
                    from io import BytesIO
                    from PIL import Image, ImageDraw
                    picture = Image.new("RGB", (320, 180), "#eee7ff")
                    ImageDraw.Draw(picture).rectangle((90, 45, 230, 135), fill="#6948c5")
                    buffer = BytesIO()
                    picture.save(buffer, format="PNG")
                    files.append(("files", ("mutex.png", buffer.getvalue(), "image/png")))
                response = client.post("/api/v1/jobs", files=files)
                response.raise_for_status()
                job = response.json()["job_id"]
                deadline = time.monotonic() + 1800
                while time.monotonic() < deadline:
                    details = client.get(f"/api/v1/jobs/{job}").json()
                    if details["status"] in ("completed", "failed", "cancelled"):
                        break
                    time.sleep(1)
                else:
                    raise RuntimeError("Local job timed out")
                item = {"job_id": job, "status": details["status"], "elapsed_seconds": round(time.monotonic()-start, 3),
                        "error": details.get("error_message")}
                if details["status"] == "completed":
                    video = client.get(details["video_url"])
                    video.raise_for_status()
                    path = root / "videos" / job / "video.mp4"
                    info = probe(path)
                    item.update({"file": str(path), "bytes": len(video.content), "duration": info["format"]["duration"],
                                 "streams": [{k: s[k] for k in ("codec_type", "codec_name", "width", "height") if k in s}
                                             for s in info["streams"]]})
                results[name] = item
                print(name, json.dumps(item), flush=True)
        (root / "results.json").write_text(json.dumps(results, indent=2))
    finally:
        server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    expected_failures = EXPECTED_FAILURES if args.suite == "quality" else set()
    if any(r["status"] != ("failed" if name in expected_failures else "completed") for name, r in results.items()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
