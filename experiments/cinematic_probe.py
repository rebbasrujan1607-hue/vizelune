"""Compare the same trusted storyboard on vector and Manim backends."""
import argparse
import json
import resource
import time
from pathlib import Path

from backend.app.engines.cinematic_render import render_cinematic
from backend.app.engines.common import Context
from backend.app.intelligence.cinematic import storyboard
from backend.app.intelligence.director import MotionPlan, direct_scene
from backend.app.intelligence.gate_lesson import expected_rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--case", choices=("circuit","and","linear","stack"), required=True)
    p.add_argument("--backend", choices=("vector","manim"), required=True)
    p.add_argument("--output", type=Path, default=Path("storage/cinematic_review/probes"))
    args = p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.case in ("circuit","and"):
        gate = "xor" if args.case == "circuit" else "and"
        motion = MotionPlan(kind="gate_circuit",title=gate.upper()+" gate",gate=gate,rows=expected_rows(gate))
    else:
        motion = direct_scene("y = 2x + 1" if args.case == "linear" else
                              "stack = []\nstack.append(2)\nstack.append(5)\nstack.pop()",code=args.case=="stack")
    board = storyboard(motion).model_copy(update={"backend":args.backend})
    output = args.output.resolve() / f"{args.case}_{args.backend}.mp4"
    start = time.monotonic()
    _, validation = render_cinematic(Context(args.output),board,{"frames":90,"fps":30,"cues":[]},None,output)
    print(json.dumps({"video":str(output),"seconds":round(time.monotonic()-start,3),"validation":validation,
        "self_peak_rss_raw":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "child_peak_rss_raw":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss},indent=2))


if __name__ == "__main__":
    main()
