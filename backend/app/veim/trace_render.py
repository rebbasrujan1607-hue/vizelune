"""Experimental E12/E20/E21 adapter for bounded declarative traces."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from .baseline import ROOT
from .trace import Trace, replay

W, H, FPS, HOLD = 1280, 720, 15, 9
BG, INK, MUTED = (16, 24, 43), (235, 242, 255), (155, 172, 200)
ACTIVE, INACTIVE, POINTER, EMPTY, LINE = (45, 213, 177), (68, 79, 103), (238, 182, 76), (45, 57, 77), (170, 137, 255)
COLORS = [(240,80,80), (240,160,50), (220,220,50), (110,220,50), (50,220,110), (50,220,200),
          (50,150,240), (80,80,240), (150,60,230), (230,60,180), (170,110,60), (220,140,160)]


def geometry(n):
    width = min(110, 1120 // n)
    return 80, width


def font(size):
    for name in ("Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def line_height(trace):
    return min(26, 260 // len(trace.source_lines))


def frame(trace, state):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    title, body, small = font(32), font(20), font(15)
    d.text((60, 30), trace.title, font=title, fill=INK)
    d.text((60, 90), "Ordered state  /  stable identities", font=small, fill=MUTED)
    original = {e.id: i for i, e in enumerate(trace.elements)}
    x0, w = geometry(len(state["ids"]))
    for i, (id_, value) in enumerate(zip(state["ids"], state["values"])):
        x = x0 + i*w
        d.rounded_rectangle((x+2, 125, x+w-4, 221), radius=8, fill=(32, 46, 67), outline=MUTED)
        if state["op"] == "compare" and i in state["indices"]:
            d.rounded_rectangle((x+2, 125, x+w-4, 221), radius=8, outline=POINTER, width=3)
        d.rectangle((x+9, 133, x+19, 143), fill=COLORS[original[id_]])
        d.text((x+w/2, 168), str(value), font=body, anchor="mm", fill=INK)
        d.text((x+w/2, 199), str(i), font=small, anchor="mm", fill=MUTED)
        lo, hi = state["active"]
        d.rectangle((x+3, 226, x+w-5, 237), fill=ACTIVE if lo <= i < hi else INACTIVE)
    for j, (name, pos) in enumerate(sorted(state["pointers"].items())):
        y = 254 + j*30
        d.text((12, y), name + (": end" if pos == len(state["ids"]) else ""), font=small, fill=POINTER)
        for i in range(len(state["ids"])):
            x = x0+i*w+w//2
            d.rectangle((x-7, y+3, x+7, y+17), fill=POINTER if i == pos else EMPTY)
    d.text((60, 365), "Source lines (display only)", font=body, fill=INK)
    h = line_height(trace)
    for i, text in enumerate(trace.source_lines):
        y = 402+i*h
        d.rectangle((62, y, 70, y+max(5, h-3)), fill=LINE if i == state["line"] else EMPTY)
        d.text((80, y), f"{i+1:2}  {text}", font=small, fill=INK if i == state["line"] else MUTED)
    d.text((890, 365), "Operation evidence", font=body, fill=INK)
    d.text((890, 403), state["op"] + ("  " + state["result"] if state["result"] else ""), font=body, fill=LINE)
    for i, (op, count) in enumerate(sorted(state["counts"].items())):
        d.text((890, 445+i*26), f"{op}: {count}", font=small, fill=MUTED)
    d.text((60, 685), "Counts describe this trace only; they do not establish asymptotic complexity.", font=small, fill=MUTED)
    return im


def render(trace, path):
    """E20: one atomic snapshot per HOLD frames, no interpolation of logical state."""
    trace = Trace.model_validate(trace)
    states = replay(trace)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError("Output already exists")
    fd, temporary = tempfile.mkstemp(suffix=".mp4", dir=path.parent)
    os.close(fd)
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
            "-r", str(FPS), "-i", "pipe:0", "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", temporary]
    started = time.perf_counter()
    proc = subprocess.Popen(args, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for index, state in enumerate(states):
            image = frame(trace, state)
            previous = states[index-1]["pointers"] if index else state["pointers"]
            moving = [(previous[k], v) for k, v in state["pointers"].items() if previous[k] != v]
            if not moving:
                data = image.tobytes()
            for tick in range(HOLD):
                if moving:
                    animated = image.copy()
                    d = ImageDraw.Draw(animated)
                    x0, w = geometry(len(state["ids"]))
                    for a, b in moving:
                        x = x0 + (a + (b-a)*tick/(HOLD-1))*w + w/2
                        d.ellipse((x-5, 338, x+5, 348), fill=POINTER)
                    data = animated.tobytes()
                proc.stdin.write(data)
        proc.stdin.close()
        if proc.wait(timeout=120):
            raise RuntimeError("Local encoding failed")
        os.link(temporary, path)  # Exclusive publication; never replace an existing file.
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    finally:
        proc.stderr.close()
        Path(temporary).unlink(missing_ok=True)
    return {"seconds": time.perf_counter()-started, "frames": len(states)*HOLD, "fps": FPS,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def near(actual, expected):
    return sum((a-b)**2 for a, b in zip(actual, expected)) ** .5 < 38


def validate(trace, path):
    """E21: decode one frame per event and check identity, range, pointers and line."""
    trace = Trace.model_validate(trace)
    states = replay(trace)
    args = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"select=not(mod(n\\,{HOLD}))",
            "-fps_mode", "vfr", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    original = {e.id: i for i, e in enumerate(trace.elements)}
    checks = 0
    try:
        for state in states:
            raw = proc.stdout.read(W*H*3)
            if len(raw) != W*H*3:
                raise ValueError("Decoded frame missing")
            im = Image.frombytes("RGB", (W, H), raw)
            x0, w = geometry(len(state["ids"]))
            def check(x, y, color):
                nonlocal checks
                checks += 1
                if not near(im.getpixel((x, y)), color):
                    raise ValueError("Decoded state marker differs from trace")
            for i, id_ in enumerate(state["ids"]):
                x = x0+i*w
                check(x+14, 138, COLORS[original[id_]])
                lo, hi = state["active"]
                check(x+10, 231, ACTIVE if lo <= i < hi else INACTIVE)
            for j, (_, pos) in enumerate(sorted(state["pointers"].items())):
                for i in range(len(state["ids"])):
                    check(x0+i*w+w//2, 264+j*30, POINTER if i == pos else EMPTY)
            check(66, 405+state["line"]*line_height(trace), LINE)
        if proc.stdout.read(1) or proc.wait(timeout=30):
            raise ValueError("Unexpected decoded frames or decoder failure")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdout.close()
        proc.stderr.close()
    return {"states_checked": len(states), "pixel_checks": checks, "state": "passed",
            "scope": "marker pixels at event boundaries; text and between-frame semantics not verified"}
