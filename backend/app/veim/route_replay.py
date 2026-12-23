"""Replay the preflight routing decision against a frozen synthetic model run."""
import argparse
import json
from pathlib import Path
from .pretrained import benchmark_rows
from .preflight import abstain_without_content


def replay_run(previous, output):
    rows=benchmark_rows()
    records=[json.loads(s) for s in previous.read_text().splitlines()]
    if [r["id"] for r in rows] != [r["id"] for r in records]:
        raise ValueError("Incomplete benchmark")
    with output.open("x") as out:
        for row, record in zip(rows,records):
            abstention=abstain_without_content(row["source"])
            if abstention is not None:
                # No model output is used as evidence. Preserve the raw run separately.
                record={"id":row["id"], "planner":"preflight-v1", "seconds":0,
                        "generation_tokens":0, "attempts":[], "output":json.dumps(abstention["plan"]), **abstention}
            else:
                record["generation_source"]="local_qwen"
            out.write(json.dumps(record,ensure_ascii=False)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser(); p.add_argument("--previous",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True); a=p.parse_args(); replay_run(a.previous,a.output)
