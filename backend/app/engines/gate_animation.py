"""Local, bounded animation of ideal Boolean signals. Motion is illustrative."""
import math
import subprocess
import tempfile
from bisect import bisect_right
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .common import ExperimentError
from .teaching_visuals import visual_boundaries

SIZE = (960, 540)
BG = "#10182b"
PANEL = "#19243b"
EDGE = "#30415d"
TEXT = "#eef4ff"
MUTED = "#a4b4cf"
LOW = (100, 121, 151)
HIGH = (52, 227, 195)
VIOLET = "#a692ff"
NAMES = {"xor": "Exclusive OR", "xnor": "Exclusive NOR", "and": "AND", "or": "OR",
         "nand": "NAND", "nor": "NOR", "not": "Inverter"}
RULES = {"xor": "Different inputs → 1", "xnor": "Matching inputs → 1",
         "and": "Both inputs high → 1", "or": "At least one high → 1",
         "nand": "Not both high → 1", "nor": "Both inputs low → 1", "not": "Invert the input"}


@lru_cache(maxsize=40)
def face(size, bold=False):
    names = ("Arial Bold.ttf", "DejaVuSans-Bold.ttf") if bold else ("Arial.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    raise ExperimentError("A supported local font is required")


def ease(t):
    t = max(0.0, min(1.0, t))
    return t*t*(3-2*t)


def mix(a, b, t):
    return tuple(round(x + (y-x)*t) for x, y in zip(a, b))


def cue_frame(cues, phrase):
    """Find the cue containing a spoken phrase, including across cue boundaries."""
    text = " ".join(c["text"] for c in cues)
    pos = text.casefold().find(phrase.casefold())
    offset = 0
    for cue in cues:
        if offset <= pos < offset + len(cue["text"]):
            return cue["start"]
        offset += len(cue["text"]) + 1
    return None


def schedule(data, frames, cues):
    """Return (frame, canonical row) pairs; cue anchors take precedence over spacing."""
    mode, rows = data["mode"], data["rows"]
    order = (list(range(len(rows))) if mode == "cycle" else data["order"] if mode == "sequence"
             else [0, 1] if mode == "compare" else [data.get("row", 0)])
    if mode == "compare":
        bounds = visual_boundaries(data, frames, cues)
    else:
        words = ("zero", "one")
        anchors = []
        for index in order:
            row = rows[index]
            phrase = f"A is {words[row[0]]}"
            if len(row) == 3:
                phrase += f" and B is {words[row[1]]}"
            anchors.append(cue_frame(cues, phrase))
        if (len(order) > 1 and all(x is not None for x in anchors)
                and all(a < b for a, b in zip(anchors, anchors[1:])) and anchors[-1] < frames):
            bounds = [0, *anchors[1:], frames]
        else:
            bounds = [round(i*frames/len(order)) for i in range(len(order)+1)]
    return [(start, index) for start, index in zip(bounds, order) if start < frames]


def bezier(a, b, c, d, n=30):
    return [(int((1-t)**3*a[0]+3*(1-t)**2*t*b[0]+3*(1-t)*t*t*c[0]+t**3*d[0]),
             int((1-t)**3*a[1]+3*(1-t)**2*t*b[1]+3*(1-t)*t*t*c[1]+t**3*d[1]))
            for t in (i/n for i in range(n+1))]


def along(points, t):
    # Arc length keeps the pulse speed consistent around bends.
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    distance = max(0, min(1, t))*sum(lengths)
    for a, b, length in zip(points, points[1:], lengths):
        if distance <= length:
            f = distance / length if length else 0
            return (round(a[0]+(b[0]-a[0])*f), round(a[1]+(b[1]-a[1])*f))
        distance -= length
    return points[-1]


@lru_cache(maxsize=1)
def backdrop():
    im = Image.new("RGB", SIZE)
    d = ImageDraw.Draw(im)
    for y in range(SIZE[1]):
        d.line((0, y, SIZE[0], y), fill=mix((19, 29, 51), (10, 18, 34), y/SIZE[1]))
    for x in range(0, SIZE[0], 32):
        d.line((x, 0, x, SIZE[1]), fill="#1a263d")
    for y in range(0, SIZE[1], 32):
        d.line((0, y, SIZE[0], y), fill="#1a263d")
    return im


def label(d, xy, text, size, color=TEXT, bold=False, anchor="lm"):
    d.text(xy, text, font=face(size, bold), fill=color, anchor=anchor)


def gate_shape(d, gate):
    fill, outline = "#243653", VIOLET
    if gate == "not":
        d.polygon([(301, 153), (466, 219), (301, 285)], fill=fill, outline=outline, width=3)
    elif gate in ("and", "nand"):
        d.rectangle((300, 151, 385, 287), fill=fill)
        d.pieslice((317, 151, 466, 287), -90, 90, fill=fill, outline=outline, width=3)
        d.line([(391, 151), (300, 151), (300, 287), (391, 287)], fill=outline, width=3)
    else:
        outline_points = (bezier((292, 151), (392, 137), (447, 170), (477, 219))
            + bezier((477, 219), (447, 268), (392, 301), (292, 287))
            + bezier((292, 287), (331, 240), (331, 198), (292, 151)))
        d.polygon(outline_points, fill=fill)
        d.line(outline_points + [outline_points[0]], fill=outline, width=3, joint="curve")
        if gate in ("xor", "xnor"):
            d.line(bezier((280, 151), (319, 198), (319, 240), (280, 287)), fill=outline, width=3)
    if gate in ("nand", "nor", "xnor", "not"):
        d.ellipse((465, 210, 483, 228), fill=fill, outline=outline, width=3)
    label(d, (384, 219), gate.upper(), 24, TEXT, True, "mm")


def wrap(d, text, size, width, max_lines):
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if current and d.textlength(candidate, font=face(size)) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if len(lines) > max_lines or any(d.textlength(s, font=face(size)) > width for s in lines):
        raise ExperimentError("Animated lesson text exceeds readable bounds")
    return lines


def teaching_note(data, row_index, layers, frame):
    """Keep the visual note whole while the original explanation stays in narration."""
    row = data["rows"][row_index]
    if data["mode"] == "compare":
        return "The bits match." if row[0] == row[1] else "The bits differ."
    if data["mode"] == "cycle":
        full = " ".join(layer["text"].strip() for layer in layers).strip()
        if full.startswith("Y =") and len(full) <= 100:
            return full
        return RULES[data["gate"]] + ". Follow the highlighted row."
    return " ".join(l["text"].strip() for l in layers if l["start"] <= frame < l["end"])


def render_frame(data, row_index, previous_index, phase, note, caption, step, count, pulse=0):
    """Render one frame. A pulse travels input → gate → output before row emphasis."""
    gate, rows = data["gate"], data["rows"]
    row, previous = rows[row_index], rows[previous_index]
    unary = gate == "not"
    im = backdrop().copy()
    d = ImageDraw.Draw(im)
    label(d, (30, 25), "VIZELUNE", 15, VIOLET, True)
    d.line((130, 15, 130, 47), fill=EDGE, width=2)
    label(d, (149, 26), f"{gate.upper()}  /  {NAMES[gate]}", 28, TEXT, True)
    label(d, (930, 26), "DIGITAL LOGIC  •  LAB", 14, MUTED, True, "rm")
    d.rounded_rectangle((28, 62, 932, 66), radius=2, fill=EDGE)
    d.rounded_rectangle((28, 62, 28+904*(step+1)/max(1, count), 66), radius=2, fill=VIOLET)
    d.rounded_rectangle((28, 82, 630, 353), radius=17, fill=PANEL, outline=EDGE, width=2)
    d.rounded_rectangle((648, 82, 932, 353), radius=17, fill=PANEL, outline=EDGE, width=2)
    label(d, (48, 105), "BIT COMPARISON" if data["mode"] == "compare" else "SIGNAL PATH", 14, MUTED, True)
    label(d, (670, 105), "TRUTH TABLE", 14, MUTED, True)
    # Pulses move in two phases; the output changes after the input reaches the gate.
    active = row_index != previous_index and phase < 1
    inp_t, out_t = ease(phase / .42), ease((phase-.42) / .58)
    output_t = out_t if active else 1.0
    inputs = [row[0]] if unary else row[:-1]
    old_inputs = [previous[0]] if unary else previous[:-1]
    ys = [219] if unary else [169, 269]
    for i, (bit, old, y) in enumerate(zip(inputs, old_inputs, ys)):
        color = mix(HIGH if old else LOW, HIGH if bit else LOW, inp_t if active else 1)
        label(d, (52, y-17), ("A" if i == 0 else "B"), 17, MUTED, True)
        d.rounded_rectangle((76, y-19, 119, y+19), radius=10, fill="#263852", outline=color, width=2)
        label(d, (97, y), str(bit), 23, TEXT, True, "mm")
        path = [(122, y), (299 if gate in ("and", "nand", "not") else 310, y)]
        d.line(path, fill=color, width=5)
        if active and phase < .42:
            x, py = along(path, inp_t)
            d.ellipse((x-9, py-9, x+9, py+9), fill="#254b59")
            d.ellipse((x-4, py-4, x+4, py+4), fill="#d6fff6")
        elif bit and phase >= 1:
            # A restrained pulse traces high signals during the reading interval.
            x, py = along(path, pulse % 1)
            d.ellipse((x-3, py-3, x+3, py+3), fill="#b5fff1")
    output_color = mix(HIGH if previous[-1] else LOW, HIGH if row[-1] else LOW, output_t)
    out_path = [(481 if gate in ("nand", "nor", "xnor", "not") else 476, 219), (535, 219)]
    d.line(out_path, fill=output_color, width=5)
    gate_shape(d, gate)
    if active and phase >= .42:
        x, y = along(out_path, out_t)
        d.ellipse((x-8, y-8, x+8, y+8), fill="#254b59")
        d.ellipse((x-4, y-4, x+4, y+4), fill="#d6fff6")
    elif row[-1] and phase >= 1:
        x, y = along(out_path, pulse % 1)
        d.ellipse((x-3, y-3, x+3, y+3), fill="#b5fff1")
    shown_output = row[-1] if output_t >= .5 else previous[-1]
    label(d, (554, 198), "Y", 15, MUTED, True, "mm")
    d.rounded_rectangle((533, 205, 576, 242), radius=10, fill="#263852", outline=output_color, width=2)
    label(d, (554, 223), str(shown_output), 22, TEXT, True, "mm")
    rule = RULES[gate]
    if data["mode"] == "compare":
        rule = "A = B  •  matching bits" if row[0] == row[1] else "A ≠ B  •  different bits"
    label(d, (48, 329), rule, 19, HIGH if shown_output else MUTED, True)
    headers = ("A", "Y") if unary else ("A", "B", "Y")
    xs = [721, 852] if unary else [696, 784, 873]
    for x, h in zip(xs, headers):
        label(d, (x, 141), h, 16, MUTED, True, "mm")
    highlight = row_index if output_t >= .5 else previous_index
    for i, values in enumerate(rows):
        y = 158 + i*42
        selected = i == highlight
        d.rounded_rectangle((665, y, 915, y+36), radius=8,
                            fill="#354b60" if selected else "#202e47",
                            outline="#42d9bf" if selected else "#2c3d57", width=2 if selected else 1)
        for x, value in zip(xs, values):
            label(d, (x, y+18), str(value), 20, HIGH if selected else TEXT, selected, "mm")
    d.rounded_rectangle((28, 365, 932, 454), radius=15, fill="#202c45", outline=EDGE, width=1)
    label(d, (46, 384), "TEACHING NOTE", 12, VIOLET, True)
    lines = wrap(d, note, 19, 860, 2) if note else []
    for i, line in enumerate(lines):
        label(d, (46, 409+i*23), line, 19)
    if caption:
        lines = wrap(d, caption, 23, 850, 2)
        d.rounded_rectangle((28, 466, 932, 532), radius=14, fill="#0b1324", outline=EDGE, width=1)
        for i, line in enumerate(lines):
            label(d, (480, 499+(i-(len(lines)-1)/2)*27), line, 23, TEXT, False, "mm")
    return im


def render_gate(ctx, manifest, audio_key, path):
    data = manifest["structured_visual"]
    fps, frames, cues = manifest["fps"], manifest["frames"], manifest["cues"]
    stages = schedule(data, frames, cues)
    starts = [s[0] for s in stages]
    layers = manifest["layers"]
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{SIZE[0]}x{SIZE[1]}", "-r", str(fps), "-i", "pipe:0",
            "-i", str(ctx.source(audio_key)), "-af", "apad", "-frames:v", str(frames),
            "-t", f"{frames/fps:.9f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-threads", "2", "-c:a", "aac", "-ar", "24000",
            "-movflags", "+faststart", str(path)]
    with tempfile.TemporaryFile() as errors:
        proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for frame in range(frames):
                stage = bisect_right(starts, frame)-1
                start, row = stages[stage]
                end = starts[stage+1] if stage+1 < len(starts) else frames
                # Keep the transition short even for long narration segments.
                phase = min(1, (frame-start) / max(1, min(round(fps*.85), (end-start)*.55)))
                previous = stages[max(0, stage-1)][1]
                shown = row if row == previous or phase >= .71 else previous
                note = teaching_note(data, shown, layers, frame)
                caption = next((c["text"] for c in cues if c["start"] <= frame < c["end"]), "")
                im = render_frame(data, row, previous, phase, note, caption, stage, len(stages),
                                  (frame-start) / (fps*2.4))
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait(timeout=120) != 0:
                raise ExperimentError("Local gate animation failed", "execution_failed")
        except BaseException:
            proc.kill()
            proc.wait()
            path.unlink(missing_ok=True)
            raise
    return path
