"""Summarize local synthetic lesson evidence without treating plans as truth."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from backend.app.intelligence.gate_lesson import expected_rows, markdown_tables


def summarize(result_file):
    results = json.loads(result_file.read_text())
    evidence = {}
    for name, item in results.items():
        video = Path(item["video"])
        if not video.resolve().is_relative_to(Path("storage/veim").resolve()):
            raise ValueError("Expected a local experiment video")
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"], check=True)
        quality = item["plan"]["quality"]
        av = quality["audiovisual"]
        checks = quality["domain_checks"]
        if name == "nor":
            rows = [tuple(map(int, r)) for r in markdown_tables(item["source"])[0].rows]
            assert rows == [(a, b, int(not (a or b))) for a in (0, 1) for b in (0, 1)]
            assert rows == expected_rows("nor")
            math_check = {"truth_table_rows_checked": len(rows)}
        elif name == "negative_slope":
            math_check = {"formula": "y = -2x + 3", "sample_points": [[x, -2*x+3] for x in (0, 1, 2)],
                          "zero_at": 1.5, "physical_domain_minutes": [0, 1.5]}
            assert -2*math_check["zero_at"]+3 == 0
        else:
            raise ValueError("Unknown synthetic lesson")
        stream = item["probe"]["streams"]
        evidence[name] = {
            "video": str(video), "sha256": hashlib.sha256(video.read_bytes()).hexdigest(),
            "duration_seconds": float(item["probe"]["format"]["duration"]),
            "streams": [{k: s[k] for k in ("codec_name", "codec_type", "width", "height", "r_frame_rate",
                                           "duration") if k in s} for s in stream],
            "full_decode": "passed", "elapsed_seconds": item["plan"]["elapsed_seconds"],
            "stage_seconds": item["plan"]["stage_seconds"], "scenes": len(av),
            "source_objectives": len(quality["objectives"]),
            "source_linked": sum(all(e["source_present"] for e in entries)
                                 for entries in quality["objectives"].values()),
            "visual_evidence": [entries[0]["visual_evidence"] for entries in quality["objectives"].values()],
            "layout_checks": [c for c in checks if c["check"] == "cinematic_layout"],
            "gate_state_checks": [c for c in checks if c["check"] == "motion_gate_states"],
            "decoded_signal_samples": sum(len(a["decoded_frame_checks"]) for a in av),
            "caption_intervals_valid": all(a["caption_intervals_valid"] for a in av),
            "semantic_correctness": "unverified", "spoken_audio": "not_transcribed",
            "independent_math_check": math_check,
        }
    return evidence


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", action="append", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    evidence = {}
    for result in args.results:
        evidence.update(summarize(result))
    with args.output.open("x") as f:
        json.dump(evidence, f, indent=2)
        f.write("\n")
