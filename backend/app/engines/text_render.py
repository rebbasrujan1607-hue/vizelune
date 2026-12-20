"""E23 local source-text renderer. No shell, uploaded media or executable content."""
import subprocess
import tempfile
import textwrap
import re
import math
from bisect import bisect_right
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .common import ExperimentError

CODE_LEX = re.compile(r'''("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//.*|\#.*|\b\w+\b|.)''')
KEYWORDS = set("class public private protected static void return new int for if else while def import from "
               "as struct const auto double float bool break continue try except async await".split())


def code_tokens(value):
    for token in CODE_LEX.findall(value):
        color = ("#64748b" if token.startswith(("//", "#")) else
                 "#166534" if token.startswith(('"', "'")) else
                 "#6948c5" if token in KEYWORDS else "#282039")
        yield token, color


def font(size, mono=False):
    for name in (("Menlo.ttc", "DejaVuSansMono.ttf") if mono else ("Arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise ExperimentError("A supported local font is required")


def diagram_panel(data, progress=1.0):
    """Rasterize bounded E13/E14 results without launching a browser per scene."""
    panel = Image.new("RGB", (310, 264), "white")
    draw = ImageDraw.Draw(panel)
    small = font(12)
    if "points" in data:
        points = data["points"]
        if not 2 <= len(points) <= 1000 or any(len(p) != 2 for p in points):
            raise ExperimentError("Invalid graph points")
        xs, ys = zip(*points)
        if min(xs) == max(xs) or min(ys) == max(ys):
            raise ExperimentError("Invalid graph range")
        def coord(x, y):
            return (48 + 244*(x-min(xs))/(max(xs)-min(xs)), 218 - 182*(y-min(ys))/(max(ys)-min(ys)))
        draw.line([(48, 25), (48, 218), (292, 218)], fill="#423950", width=2)
        visible = points[:max(1, min(len(points), math.ceil(len(points) * progress)))]
        if len(visible) > 1:
            draw.line([coord(x, y) for x, y in visible], fill="#6948c5", width=3)
        for x, y in visible:
            px, py = coord(x, y)
            draw.ellipse((px-3, py-3, px+3, py+3), fill="#6948c5")
        for x in (min(xs), max(xs)):
            px, _ = coord(x, min(ys))
            draw.text((px, 232), f"{x:g}", font=small, anchor="mm", fill="#282039")
        for y in (min(ys), max(ys)):
            _, py = coord(min(xs), y)
            draw.text((43, py), f"{y:g}", font=small, anchor="rm", fill="#282039")
        draw.text((170, 251), "x", font=small, anchor="mm", fill="#282039")
        draw.text((12, 12), "y", font=small, fill="#282039")
        return panel
    nodes, edges = data.get("nodes"), data.get("edges")
    if not isinstance(nodes, dict) or not isinstance(edges, list) or not 1 <= len(nodes) <= 8:
        raise ExperimentError("Unsupported diagram size")
    if len(edges) > 8 or any(len(e) != 3 or e[0] not in nodes or e[1] not in nodes for e in edges):
        raise ExperimentError("Invalid diagram edges")
    # The application currently compiles prerequisite trees. Reject larger shapes
    # instead of clipping labels or inventing relationships.
    if len(nodes) > 2 or len(edges) > 1:
        raise ExperimentError("Only two-node prerequisite diagrams are supported")
    positions = {key: (155, 60 + i*150) for i, key in enumerate(nodes)}
    for a, b, label in edges:
        x1, y1 = positions[a]
        x2, y2 = positions[b]
        if y2 <= y1:
            raise ExperimentError("Diagram order is invalid")
        draw.line((x1, y1+26, x2, y2-26), fill="#6948c5", width=3)
        draw.polygon([(x2, y2-26), (x2-5, y2-36), (x2+5, y2-36)], fill="#6948c5")
        if label:
            draw.text((x1+8, (y1+y2)//2), label, font=small, anchor="lm", fill="#423950")
    for key, label in nodes.items():
        x, y = positions[key]
        lines = textwrap.wrap(label, width=25)
        if not 1 <= len(lines) <= 3:
            raise ExperimentError("Diagram label exceeds readable bounds")
        draw.rounded_rectangle((25, y-26, 285, y+26), radius=8, fill="#eee7ff", outline="#6948c5", width=2)
        draw.multiline_text((x, y), "\n".join(lines), font=font(15), anchor="mm", align="center", fill="#282039")
    return panel


def render_text(ctx, manifest, audio_key, image_key=None, diagram_data=None):
    if not audio_key or any(l["kind"] not in ("text", "code", "formula") for l in manifest["layers"]):
        raise ExperimentError("Text renderer requires narration and source text layers")
    path = ctx.destination("mp4")
    structured = manifest.get("structured_visual")
    if structured and structured.get("gate"):
        if image_key or diagram_data:
            raise ExperimentError("Gate animation requires an independent visual panel")
        from .gate_animation import render_gate
        return render_gate(ctx, manifest, audio_key, path)
    panel = None
    if image_key and diagram_data:
        raise ExperimentError("Only one visual panel is supported")
    if diagram_data:
        panel = diagram_panel(diagram_data)
    if image_key:
        if image_key not in ctx.published or ctx.source(image_key).suffix.lower() != ".png":
            raise ExperimentError("Only validated E15 image assets may be displayed")
        from .inputs import open_image
        with open_image(ctx.source(image_key)) as source:
            panel = source.convert("RGB")
            panel.thumbnail((280, 240))
    fps, frames = manifest["fps"], manifest["frames"]
    if structured and panel:
        raise ExperimentError("Only one visual panel is supported")
    if structured:
        from .teaching_visuals import visual_boundaries
        steps = visual_boundaries(structured, frames, manifest["cues"])
    else:
        steps = [0, frames]
    reveal = bool(diagram_data and "points" in diagram_data and frames >= 3)
    boundaries = sorted({0, frames, *(l[k] for l in manifest["layers"] for k in ("start", "end")),
                         *(c[k] for c in manifest["cues"] for k in ("start", "end")),
                         *steps,
                         *([frames//3, 2*frames//3] if reveal else [])})
    if len(boundaries) > 240 or boundaries[0] != 0 or boundaries[-1] != frames:
        raise ExperimentError("Text scene exceeds frame bounds")
    with tempfile.TemporaryDirectory(prefix="frames-", dir=ctx.root) as temp:
        root = Path(temp)
        entries = []
        for i, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
            image = Image.new("RGB", (640, 360), "#faf8ff")
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, 0, 640, 7), fill="#7956c8")
            if panel:
                shown = diagram_panel(diagram_data, (start+1)/frames) if reveal else panel
                image.paste(shown, (480 - shown.width//2, 150 - shown.height//2))
            if structured:
                from .teaching_visuals import panel as teaching_panel
                step = bisect_right(steps, start) - 1
                image.paste(teaching_panel(structured, step), (325, 15))
            for layer in manifest["layers"]:
                if layer["start"] <= start < layer["end"]:
                    value = layer.get("text", "")
                    size = 20
                    face = font(size, layer["kind"] == "code")
                    width = 280 if panel or structured else 590
                    while draw.textlength(value, font=face) > width and size > 12:
                        size -= 1
                        face = font(size, layer["kind"] == "code")
                    if draw.textlength(value, font=face) > width:
                        raise ExperimentError("Text exceeds readable width")
                    if layer["kind"] == "code":
                        x = layer["x"] - draw.textlength(value, font=face)/2
                        for token, color in code_tokens(value):
                            draw.text((x, layer["y"]), token, font=face, anchor="lm", fill=color)
                            x += draw.textlength(token, font=face)
                    else:
                        draw.text((layer["x"], layer["y"]), value, font=face, anchor="mm", fill="#282039")
            for cue in manifest["cues"]:
                if cue["start"] <= start < cue["end"]:
                    from .teaching_visuals import caption_lines
                    size = 21
                    caption = caption_lines(cue["text"], font(size))
                    while len(caption) > 2 and size > 18:
                        size -= 1
                        caption = caption_lines(cue["text"], font(size))
                    if len(caption) > 2:
                        raise ExperimentError("Caption exceeds readable safe area")
                    draw.rounded_rectangle((18, 291, 622, 356), radius=10, fill="#eee7ff")
                    draw.multiline_text((320, 323), "\n".join(caption), font=font(size), anchor="mm",
                                        align="center", spacing=3, fill="#282039")
            name = f"frame_{i:03d}.png"
            image.save(root / name)
            entries.extend([f"file '{name}'", f"duration {(end-start)/fps:.9f}"])
        entries.append(f"file 'frame_{len(boundaries)-2:03d}.png'")
        (root / "frames.txt").write_text("\n".join(entries) + "\n")
        result = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", "frames.txt",
            "-i", str(ctx.source(audio_key)), "-vf", f"fps={fps},tpad=stop_mode=clone:stop_duration=1",
            "-af", "apad", "-frames:v", str(frames), "-t", f"{frames/fps:.9f}", "-c:v", "libx264", "-preset", "ultrafast",
            "-pix_fmt", "yuv420p", "-threads", "2", "-c:a", "aac", "-ar", "24000", "-movflags", "+faststart", str(path)],
            cwd=root, capture_output=True, timeout=120)
        if result.returncode or not path.is_file():
            path.unlink(missing_ok=True)
            raise ExperimentError("Local FFmpeg text render failed", "execution_failed")
    return path
