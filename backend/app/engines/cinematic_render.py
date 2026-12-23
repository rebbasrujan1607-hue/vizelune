"""Native vector composition and bounded encoding for validated storyboards."""
import io
import math
import json
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont
from resvg_py import svg_to_bytes

from ..intelligence.cinematic import Storyboard
from .cinematic_state import cue_anchors, evaluate, storyboard_events
from .common import ExperimentError
from .motion import FPS, H, W, caption_lines, event_schedule, font_config


@lru_cache(maxsize=2)
def background(scale=2):
    if scale not in (.5, 2):
        raise ValueError("Unsupported render scale")
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 960 540">
    <defs>
      <linearGradient id="base" x2="0.8" y2="1"><stop stop-color="#192743"/><stop offset="1" stop-color="#090f20"/></linearGradient>
      <radialGradient id="light" cx=".47" cy=".40" r=".60"><stop stop-color="#384d71" stop-opacity=".5"/><stop offset="1" stop-color="#18243a" stop-opacity="0"/></radialGradient>
      <pattern id="dots" width="32" height="32" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".7" fill="#7690b6" opacity=".26"/></pattern>
    </defs><rect width="960" height="540" fill="url(#base)"/><rect width="960" height="540" fill="url(#light)"/>
    <rect width="960" height="465" fill="url(#dots)"/></svg>'''
    svg = svg.replace('width="1920" height="1080"',
                      f'width="{round(960*scale)}" height="{round(540*scale)}"', 1)
    raw = svg_to_bytes(svg_string=svg, skip_system_fonts=True)
    with Image.open(io.BytesIO(raw)) as image:
        return image.convert("RGB")


@lru_cache(maxsize=128)
def font(size):
    return ImageFont.truetype(font_config()[0], max(12, round(size*2)))


def rgba(color, opacity):
    return (*ImageColor.getrgb(color), max(0,min(255,round(255*opacity))))


def draw_items(image, items, scale=2):
    d = ImageDraw.Draw(image, "RGBA")
    for obj in items:
        alpha = obj["opacity"]
        stroke = rgba(obj["stroke"],alpha)
        fill = rgba(obj["fill"],alpha) if obj["fill"] else None
        w = max(1,round(obj["width"]*scale))
        xy = (obj["x"]*scale,obj["y"]*scale)
        if obj["shape"] == "text":
            d.text(xy,obj["text"],font=font(obj["font_size"]*scale/2),fill=stroke,anchor="mm",
                   stroke_width=1,stroke_fill=rgba("#101a2b",alpha*.75))
        elif obj["shape"] == "circle":
            r = obj["radius"]*scale
            box = (xy[0]-r,xy[1]-r,xy[0]+r,xy[1]+r)
            if obj["signal"] and alpha > .1:
                d.ellipse((box[0]-7,box[1]-7,box[2]+7,box[3]+7),
                          outline=rgba(obj["stroke"],alpha*.24),width=4)
            d.ellipse(box,fill=fill,outline=stroke,width=w)
        elif obj["shape"] == "path":
            points = [(x*scale,y*scale) for x,y in obj["points"]]
            if obj.get("glow") and obj.get("signal") == 1 and len(points) > 1:
                d.line(points,fill=rgba("#58e2c3",alpha*.16),width=w+9,joint="curve")
            if obj["closed"] and fill:
                d.polygon(points,fill=fill)
            if len(points)>1:
                d.line(points,fill=stroke,width=w,joint="curve")


def draw_caption(image, text, scale=2):
    if not text:
        return
    lines = caption_lines(text)
    d = ImageDraw.Draw(image, "RGBA")
    # The caption safe area stays in screen space while the camera moves.
    s = scale/2
    d.rectangle((0,930*s,W*s,H*s),fill=(8,14,29,225))
    d.line((72*s,930*s,(W-72)*s,930*s),fill=(155,143,255,85),width=max(1,round(2*s)))
    for i,line in enumerate(lines):
        d.text((W/2*s,(1003+(i-(len(lines)-1)/2)*49)*s),line,font=font(24*s),
               fill="#edf4ff",anchor="mm")


def render_frame(board, frame, frames, events, anchors, cues, scale=2):
    image = background(scale).copy()
    items = evaluate(board,frame,frames,events,anchors)
    draw_items(image,items,scale)
    caption = next((c["text"] for c in cues if c["start"] <= frame < c["end"]), "")
    draw_caption(image,caption,scale)
    return image


def layout_report(board, frames, events, anchors=()):
    """Sample text bounds and overlap. Intentional shapes and wires are excluded."""
    problems = set()
    for frame in sorted({round(i*(frames-1)/40) for i in range(41)}):
        items = evaluate(board,frame,frames,events,anchors)
        boxes = []
        for o in items:
            if o["shape"] != "text" or o["opacity"] < .7 or not o["text"]:
                continue
            f = font(o["font_size"])
            box = f.getbbox(o["text"],anchor="mm")
            x,y = o["x"]*2,o["y"]*2
            box = (x+box[0],y+box[1],x+box[2],y+box[3])
            if box[0]<24 or box[2]>W-24 or box[1]<12 or box[3]>930:
                problems.add("bounds:"+o["id"])
            for other, r in boxes:
                overlap = max(0,min(box[2],r[2])-max(box[0],r[0])) * max(0,min(box[3],r[3])-max(box[1],r[1]))
                area = min((box[2]-box[0])*(box[3]-box[1]),(r[2]-r[0])*(r[3]-r[1]))
                if area and overlap/area > .30:
                    problems.add("overlap:"+other+":"+o["id"])
            boxes.append((o["id"],box))
    return sorted(problems)


def universal_preview(board):
    """Render a bounded low-resolution contact preview and check geometric bounds.

    This checks geometry and text layout, not the meaning of the drawing.
    One conservative text-size correction is allowed before final rendering.
    """
    frames = 121
    events = storyboard_events(board, frames, [])

    def inspect(candidate):
        issues = set(layout_report(candidate, frames, events))
        for frame in (12, 36, 60, 84, 108):
            for obj in evaluate(candidate, frame, frames, events):
                if obj["opacity"] < .7 or obj["shape"] == "text":
                    continue
                if obj["shape"] == "circle":
                    x, y, r = obj["x"], obj["y"], obj["radius"]
                    pts = [(x-r,y-r),(x+r,y+r)]
                else:
                    pts = obj["points"]
                if any(x < 12 or x > 948 or y < 6 or y > 460 for x,y in pts):
                    issues.add("bounds:" + obj["id"])
            # Exercise the same trusted drawing path at review resolution.
            render_frame(candidate, frame, frames, events, [], [], scale=.5)
        return sorted(issues)

    issues = inspect(board)
    corrections = 0
    if issues:
        board = board.model_copy(update={"objects": [
            o.model_copy(update={"font_size": max(16, o.font_size*.9)}) if o.shape == "text" else o
            for o in board.objects]})
        corrections = 1
        issues = inspect(board)
    if issues:
        raise ExperimentError("Universal visual preview failed layout validation")
    return board, {"preview_samples": 5, "preview_size": [480, 270],
                   "preview_corrections": corrections, "preview_issues": [],
                   "preview_scope": "geometry_only"}


def render_cinematic(ctx, board, manifest, audio_key, path):
    board = Storyboard.model_validate(board)
    preview = {}
    if board.universal_evidence:
        board, preview = universal_preview(board)
    frames, cues = manifest["frames"], manifest["cues"]
    if manifest["fps"] != FPS:
        raise ExperimentError("Cinematic rendering requires 30 fps")
    events = storyboard_events(board,frames,cues)
    anchors = cue_anchors(board,frames,cues)
    issues = layout_report(board,frames,events,anchors)
    # One deterministic correction: use an unwarped clock if cue warping causes overlap.
    if issues and anchors:
        anchors = []
        issues = layout_report(board,frames,events,anchors)
    if issues:
        raise ExperimentError("Cinematic text layout failed validation")
    if board.backend == "manim":
        render_manim(ctx,board,manifest,audio_key,path,events,anchors)
        return path, {**preview,"layout_samples":41,"layout_issues":issues,"cue_anchors_used":len(anchors),
                      "cue_anchors":anchors,"logical_events":len(events),
                      "alignment":"segment_estimate","backend":"manim"}
    args = ["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
            "-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0"]
    if audio_key:
        args += ["-i",str(ctx.source(audio_key)),"-af","apad","-c:a","aac","-ar","24000"]
    args += ["-frames:v",str(frames),"-t",f"{frames/FPS:.9f}","-c:v","libx264","-preset",
             "veryfast","-crf","18","-pix_fmt","yuv420p","-threads","2","-movflags","+faststart",str(path)]
    with tempfile.TemporaryFile() as errors:
        proc = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=errors)
        try:
            for frame in range(frames):
                proc.stdin.write(render_frame(board,frame,frames,events,anchors,cues).tobytes())
            proc.stdin.close()
            if proc.wait(timeout=120):
                raise ExperimentError("Cinematic encoding failed","execution_failed")
        except BaseException:
            proc.kill()
            proc.wait()
            path.unlink(missing_ok=True)
            raise
    return path, {**preview,"layout_samples":41,"layout_issues":issues,"cue_anchors_used":len(anchors),
                  "cue_anchors":anchors,"logical_events":len(events),"alignment":"segment_estimate","backend":"vector"}


def render_manim(ctx, board, manifest, audio_key, path, events, anchors):
    """Invoke only our trusted worker in an explicitly configured local environment."""
    python = os.getenv("VIZELUNE_MANIM_PYTHON")
    if not python or not Path(python).is_absolute() or not Path(python).is_file():
        raise ExperimentError("The local Manim environment is unavailable","missing_dependency")
    with tempfile.TemporaryDirectory(prefix="vizelune-cinema-") as temp:
        root = Path(temp)
        bg, silent, request = root/"background.png",root/"silent.mp4",root/"request.json"
        background().save(bg)
        request.write_text(json.dumps({"board":board.model_dump(),"frames":manifest["frames"],
            "events":events,"anchors":anchors,"cues":manifest["cues"],"background":str(bg),
            "output":str(silent)}))
        env = {k:v for k,v in os.environ.items() if k != "OPENAI_API_KEY"}
        env["VIZELUNE_ENABLE_LIVE_AI"] = "0"
        try:
            result = subprocess.run([python,"-m","backend.app.engines.manim_worker",str(request)],
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,timeout=480)
            if result.returncode or not silent.is_file():
                raise ExperimentError("Local Manim rendering failed","execution_failed")
            args = ["ffmpeg","-v","error","-y","-i",str(silent)]
            if audio_key:
                args += ["-i",str(ctx.source(audio_key)),"-map","0:v","-map","1:a","-af","apad","-c:a","aac","-ar","24000"]
            args += ["-c:v","copy","-t",f"{manifest['frames']/FPS:.9f}","-movflags","+faststart",str(path)]
            subprocess.run(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120,check=True)
        except (OSError,subprocess.SubprocessError):
            path.unlink(missing_ok=True)
            raise ExperimentError("Local Manim rendering failed","execution_failed") from None
