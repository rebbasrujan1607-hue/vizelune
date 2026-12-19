"""E23 local source-text renderer. No shell, uploaded media or executable content."""
import subprocess
import tempfile
import textwrap
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .common import ExperimentError


def font(size, mono=False):
    for name in (("Menlo.ttc", "DejaVuSansMono.ttf") if mono else ("Arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise ExperimentError("A supported local font is required")


def render_text(ctx, manifest, audio_key, image_key=None):
    if not audio_key or any(l["kind"] not in ("text", "code", "formula") for l in manifest["layers"]):
        raise ExperimentError("Text renderer requires narration and source text layers")
    path = ctx.destination("mp4")
    panel = None
    if image_key:
        if image_key not in ctx.published or ctx.source(image_key).suffix.lower() != ".png":
            raise ExperimentError("Only validated E15 image assets may be displayed")
        from .inputs import open_image
        with open_image(ctx.source(image_key)) as source:
            panel = source.convert("RGB")
            panel.thumbnail((280, 240))
    fps, frames = manifest["fps"], manifest["frames"]
    boundaries = sorted({0, frames, *(l[k] for l in manifest["layers"] for k in ("start", "end")),
                         *(c[k] for c in manifest["cues"] for k in ("start", "end"))})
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
                image.paste(panel, (480 - panel.width//2, 150 - panel.height//2))
            for layer in manifest["layers"]:
                if layer["start"] <= start < layer["end"]:
                    value = layer.get("text", "")
                    size = 20
                    face = font(size, layer["kind"] == "code")
                    width = 280 if panel else 590
                    while draw.textlength(value, font=face) > width and size > 12:
                        size -= 1
                        face = font(size, layer["kind"] == "code")
                    if draw.textlength(value, font=face) > width:
                        raise ExperimentError("Text exceeds readable width")
                    if layer["kind"] == "code":
                        x = layer["x"] - draw.textlength(value, font=face)/2
                        for token in re.findall(r"\w+|[^\w]", value):
                            color = "#6948c5" if token in {"class", "public", "void", "return", "new", "int", "for", "if", "def", "import"} else "#282039"
                            draw.text((x, layer["y"]), token, font=face, anchor="lm", fill=color)
                            x += draw.textlength(token, font=face)
                    else:
                        draw.text((layer["x"], layer["y"]), value, font=face, anchor="mm", fill="#282039")
            for cue in manifest["cues"]:
                if cue["start"] <= start < cue["end"]:
                    caption = "\n".join(textwrap.wrap(cue["text"], width=42))
                    draw.rectangle((12, 292, 628, 354), fill="#eee7ff")
                    draw.multiline_text((320, 323), caption, font=font(16), anchor="mm", align="center", fill="#282039")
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
