"""Replay synthetic model outputs against current local validators without inference."""
import argparse
import json
from pathlib import Path

from .pretrained import benchmark_rows, supplement_rows
from .lesson_inputs import LESSONS, lesson_instructions
from .semantic_indexed import validate


def replay_run(path, mode, output):
    rows = benchmark_rows() if mode == "benchmark" else supplement_rows() if mode == "semantic" else LESSONS
    records = [json.loads(line) for line in path.read_text().splitlines()]
    if [r["id"] for r in records] != [r["id"] for r in rows]:
        raise ValueError("Incomplete or mismatched run")
    with output.open("x") as out:
        for row, record in zip(rows, records):
            for key in ("plan", "blueprint", "checks", "error", "indexed_plan"):
                record.pop(key, None)
            result = validate(row["source"], record["output"], lesson_instructions(row) if mode == "lessons" else "")
            if mode == "lessons" and result["valid"] and not any(
                d["method"] == "sequence" and d["visual"] == "sequence" for d in result["plan"]["pedagogy"]
            ):
                result = {"valid":False, "error":"Requested sequence method and visualization are missing"}
            if mode == "lessons" and result["valid"] and result["blueprint"]["unresolved"]:
                result = {"valid":False, "error":"Unresolved requirements: " + "; ".join(result["blueprint"]["unresolved"])}
            out.write(json.dumps({**record, **result}, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path,required=True); p.add_argument("--output",type=Path,required=True)
    p.add_argument("--mode",choices=("benchmark","semantic","lessons"),required=True)
    a=p.parse_args(); replay_run(a.run,a.mode,a.output)
