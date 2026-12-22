"""Trusted, synthetic trace fixtures for the experimental adapter."""
import argparse
import ast
import json
from pathlib import Path
import subprocess

from .baseline import ROOT
from .trace import Trace, replay
from .trace_render import render, validate
from .trace_adapters import analyze_source, trace_evidence


def build(kind):
    values = [7, 2, 5, 1] if kind == "selection" else [4, 8, 3, 6]
    steps = []
    def add(op, line, **kwargs):
        steps.append({"op": op, "line": line, **kwargs})
    def move(name, pos, line):
        add("move", line, pointer=name, indices=[pos])
    def compare(i, j, line, a):
        result = "less" if a[i] < a[j] else "greater" if a[i] > a[j] else "equal"
        add("compare", line, indices=[i, j], result=result)
    if kind == "scan":
        lines = ["target = 3", "for i in range(len(a)):", "    if a[i] == target:", "        break"]
        pointers = {"i": 0}
        for i in range(len(values)):
            if i: move("i", i, 1)
            # Compare against a visible target element, not a hidden constant.
            compare(i, 2, 2, values)
            if values[i] == values[2]:
                add("highlight", 3)
                break
        title = "Sequential scan: find 3"
        # Target is explicitly specified by the source and fixture title.
    elif kind == "selection":
        lines = ["for i in range(len(a)):", "    m = i", "    for j in range(i + 1, len(a)):",
                 "        if a[j] < a[m]:", "            m = j", "    a[i], a[m] = a[m], a[i]"]
        pointers = {"i": 0, "j": 0, "m": 0}
        a = values.copy()
        for i in range(len(a)):
            move("i", i, 0); move("m", i, 1)
            add("range", 2, bounds=[i, len(a)])
            m = i
            for j in range(i+1, len(a)):
                move("j", j, 2); compare(j, m, 3, a)
                if a[j] < a[m]:
                    m = j; move("m", m, 4)
            if m != i:
                add("swap", 5, indices=[i, m]); a[i], a[m] = a[m], a[i]
        assert a == sorted(values)
        title = "Selection sort: grow the sorted prefix"
    elif kind == "queue":
        lines = ["front = 0", "while front < len(a):", "    item = a[front]", "    front += 1"]
        pointers = {"front": 0}
        for i in range(len(values)):
            add("highlight", 2)
            add("range", 3, bounds=[i+1, len(values)])
            move("front", i+1, 3)
        title = "Queue: consume items in arrival order"
    else:
        raise ValueError("Unknown trusted fixture")
    # Syntax inspection only. The displayed source is never executed.
    ast.parse("\n".join(lines))
    return Trace(title=title, elements=[{"id": f"item_{i}", "value": v} for i, v in enumerate(values)],
                 pointers=pointers, source_lines=lines, steps=steps)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output-dir", type=Path, default=ROOT / "storage/veim/trace_demos_v3")
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    report = {"scope": "trusted synthetic fixtures; no source execution", "demos": {}}
    for kind in ("scan", "selection", "queue"):
        trace = build(kind)
        syntax = analyze_source(trace)
        if syntax["syntax_errors"]:
            raise ValueError("Displayed source has syntax errors")
        evidence = trace_evidence(trace)
        path = args.output_dir / (kind + ".mp4")
        timing = render(trace, path)
        checked = validate(trace, path)
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                               check=True, capture_output=True, text=True)
        media = json.loads(probe.stdout)
        report["demos"][kind] = {"path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
            "render": timing, "validation": checked, "syntax_evidence": syntax,
            "final_counts": evidence["states"][-1]["counts"],
            "media": [{k: s.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "duration")}
                      for s in media["streams"]], "trace": trace.model_dump()}
    args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
