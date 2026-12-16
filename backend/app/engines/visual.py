"""E12–E16: explicitly specified visual experiments, without active input content."""
import html
import json
import re
import subprocess
from pathlib import Path

from .common import ExperimentError, run

NODE = Path(__file__).resolve().parents[3] / "experiments/node"


def node_visual(data):
    result = subprocess.run(["node", str(NODE / "visual.mjs")], input=json.dumps(data),
                            text=True, capture_output=True, timeout=30)
    if result.returncode or len(result.stdout) > 5_000_000:
        raise ExperimentError("Local visual renderer failed", "execution_failed")
    return result.stdout


def label(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 120 or any(ord(c) < 32 for c in value):
        raise ExperimentError("Invalid visual label")
    return value


def diagram_svg(nodes, edges, mind_map=False):
    if not 1 <= len(nodes) <= 100 or len(edges) > 200:
        raise ExperimentError("Diagram exceeds limits")
    ids = list(nodes)
    index = {key: "n" + str(i) for i, key in enumerate(ids)}
    lines = ["digraph G {", "graph [rankdir=LR];", 'node [shape=box, style="rounded,filled", fillcolor="#eee9ff", fontsize=18];',
             "edge [fontsize=14];"]
    for key, value in nodes.items():
        text = label(value).replace("\\", "\\\\").replace('"', '\\"')
        lines.append(index[key] + ' [label="' + text + '"];')
    incoming = {key: 0 for key in ids}
    adjacency = {key: [] for key in ids}
    for a, b, caption in edges:
        if a not in index or b not in index:
            raise ExperimentError("Unknown diagram endpoint")
        incoming[b] += 1
        adjacency[a].append(b)
        text = label(caption).replace("\\", "\\\\").replace('"', '\\"') if caption else ""
        lines.append(index[a] + " -> " + index[b] + (' [label="' + text + '"]' if text else "") + ";")
    if mind_map:
        roots = [key for key in ids if incoming[key] == 0]
        if len(roots) != 1 or any(n > 1 for n in incoming.values()):
            raise ExperimentError("Mind map must be a rooted tree")
        seen, stack = set(), roots[:]
        while stack:
            key = stack.pop()
            if key in seen:
                raise ExperimentError("Mind map contains a cycle")
            seen.add(key)
            stack.extend(adjacency[key])
        if len(seen) != len(ids):
            raise ExperimentError("Mind map is disconnected")
    return node_visual({"kind": "dot", "dot": "\n".join(lines + ["}"])})


def mind_map(request, context, nodes, edges):
    def operation(req, ctx, publish):
        svg = diagram_svg(nodes, edges, True)
        path = ctx.destination("svg")
        path.write_text(svg)
        publish(path, "mind_map", "svg", "image/svg+xml")
        return {"nodes": nodes, "edges": edges}
    return run(request, context, "mind_map_specification", operation)


def diagram(request, context, nodes, edges):
    def operation(req, ctx, publish):
        path = ctx.destination("svg")
        path.write_text(diagram_svg(nodes, edges))
        publish(path, "diagram", "svg", "image/svg+xml")
        return {"nodes": nodes, "edges": edges}
    return run(request, context, "diagram_specification", operation)


def graph(request, context, points, x_label, y_label):
    def operation(req, ctx, publish):
        import math
        if not 2 <= len(points) <= 1000 or any(
            len(p) != 2 or any(type(v) not in (float, int) or not math.isfinite(v) or abs(v) > 1e9 for v in p)
            for p in points
        ):
            raise ExperimentError("Invalid graph data")
        xs, ys = zip(*points)
        if min(xs) == max(xs) or min(ys) == max(ys):
            raise ExperimentError("Graph axes require nonzero ranges")
        coords = " ".join(f"{50+500*(x-min(xs))/(max(xs)-min(xs)):.2f},{260-210*(y-min(ys))/(max(ys)-min(ys)):.2f}" for x,y in points)
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="600" height="320" viewBox="0 0 600 320">'
               '<rect width="600" height="320" fill="white"/><path d="M50 35 V260 H555" fill="none" stroke="#333"/>'
               '<polyline fill="none" stroke="#6948c5" stroke-width="3" points="' + coords + '"/>'
               '<text x="300" y="305" text-anchor="middle">' + html.escape(label(x_label)) + '</text>'
               '<text x="50" y="22">' + html.escape(label(y_label)) + '</text></svg>')
        path = ctx.destination("svg")
        path.write_text(svg)
        publish(path, "graph", "svg", "image/svg+xml")
        return {"points": points, "x_range": [min(xs), max(xs)], "y_range": [min(ys), max(ys)]}
    return run(request, context, "graph_specification", operation)


def screen(request, context, heading, text, code="", language="text", lines=(), math="", table=()):
    def operation(req, ctx, publish):
        if (language not in {"python", "javascript", "java", "c", "cpp", "text"}
                or len(code) > 12000 or len(text) > 4000 or len(math) > 1000
                or len(table) > 20 or any(len(row) > 8 for row in table)
                or any(type(n) is not int or not 1 <= n <= 1000 for n in lines)):
            raise ExperimentError("Screen content exceeds limits")
        rendered = json.loads(node_visual({"kind": "screen", "code": code, "language": language,
                                         "lines": list(lines), "math": math}))
        rows = "".join("<tr>" + "".join("<td>" + html.escape(str(cell)[:256]) + "</td>" for cell in row) + "</tr>" for row in table)
        page = ('<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
                'content="default-src \'none\'; style-src \'unsafe-inline\'"><style>'
                'body{font:18px system-ui;max-width:900px;margin:24px;color:#222;overflow-wrap:anywhere}'
                'pre{white-space:pre-wrap;padding:12px;background:#f6f6fa}.selected{background:#e4dbff}'
                'td{border:1px solid #aaa;padding:6px}table{border-collapse:collapse}</style><h1>'
                + html.escape(label(heading)) + '</h1><p>' + html.escape(text) + '</p>'
                + rendered["code"] + rendered["math"] + "<table>" + rows + "</table>")
        path = ctx.destination("html")
        path.write_text(page)
        publish(path, "code_display", "html", "text/html")
        return {"heading": heading, "highlighted_lines": list(lines)}
    return run(request, context, "screen_content", operation)
