"""Native vector motion renderer. All geometry is authored here; inputs are typed data."""
import io
import math
import re
import subprocess
import tempfile
from functools import lru_cache
from html import escape

from PIL import Image, ImageDraw, ImageFont
from resvg_py import svg_to_bytes

from ..intelligence.director import MotionPlan
from .common import ExperimentError
from .gate_animation import cue_frame, ease, schedule

W, H, FPS = 1920, 1080, 30
INK, MUTED, BG = "#edf4ff", "#a9b9d2", "#10182b"
PANEL, EDGE, VIOLET, ON, OFF = "#19263e", "#31435f", "#aa96ff", "#40e1c2", "#667b9b"


@lru_cache(maxsize=1)
def font_config():
    for name in ("Arial.ttf", "DejaVuSans.ttf"):
        try:
            f = ImageFont.truetype(name, 22)
            return str(f.path), f.getname()[0]
        except OSError:
            pass
    raise ExperimentError("A supported local font is required")


@lru_cache(maxsize=1)
def caption_font():
    return ImageFont.truetype(font_config()[0], 42)


def caption_lines(text):
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and caption_font().getlength(candidate) > 1680:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if len(lines) > 2 or any(caption_font().getlength(s) > 1680 for s in lines):
        raise ExperimentError("Motion caption exceeds safe bounds")
    return lines


class Canvas:
    def __init__(self, static=False):
        self.parts = []
        self.static = static
        self.wires = []
        self.transform = (0, 0, 1)

    def raw(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill=PANEL, stroke="none", r=0):
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')

    def text(self, x, y, value, size=20, color=INK, anchor="start", weight=400):
        family = font_config()[1]
        self.raw(f'<text x="{x}" y="{y}" font-family="{escape(family)}" font-size="{size}" '
                 f'font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')

    def path(self, d, color=EDGE, width=3, fill="none", extra=""):
        self.raw(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linecap="round" stroke-linejoin="round" {extra}/>')

    def circle(self, x, y, r, fill, stroke="none"):
        self.raw(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')

    def wire(self, points, high, progress=0, phase=0):
        color = ON if high else OFF
        self.path("M" + " L".join(f"{x},{y}" for x, y in points), color, 3)
        if self.static:
            if high:
                dx, dy, scale = self.transform
                self.wires.append(([(dx+x*scale, dy+y*scale) for x, y in points], phase))
            return
        if high:
            lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
            distance = (progress % 1) * sum(lengths)
            for (a, b, length) in zip(points, points[1:], lengths):
                if distance <= length:
                    t = distance / length if length else 0
                    self.circle(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, 4, "#d4fff5")
                    break
                distance -= length


def base(plan, frame, frames, caption, static=False):
    c = Canvas(static)
    c.raw('<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 960 540">'
          '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#1c2944"/>'
          '<stop offset="1" stop-color="#0b1324"/></linearGradient>'
          '<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
          '<path d="M32 0H0V32" fill="none" stroke="#273651" stroke-width="0.7"/></pattern></defs>')
    c.rect(0, 0, 960, 540, "url(#bg)")
    c.rect(0, 0, 960, 540, "url(#grid)")
    c.text(36, 26, "VIZELUNE  /  VISUAL LAB", 13, VIOLET, weight=700)
    labels = {"gate_intro": "OVERVIEW", "gate_rule": "LOGIC RULE", "gate_circuit": "SIGNAL PATH",
              "gate_table": "TRUTH TABLE", "gate_step": "WORKED CASE", "gate_compare": "APPLICATION",
              "linear": "MATHEMATICS", "stack": "CODE TRACE"}
    titles = {"gate_intro": f"Meet the {plan.gate.upper()} gate" if plan.gate else plan.title,
              "gate_rule": "How the inputs determine the output",
              "gate_circuit": f"Inside the {plan.gate.upper()} gate" if plan.gate else plan.title,
              "gate_table": "Build the truth table", "gate_step": "Trace an input pair",
              "gate_compare": "Compare two signals"}
    c.text(924, 26, labels[plan.kind], 13, MUTED, "end", 700)
    c.text(36, 60, titles.get(plan.kind, plan.title), 29, INK, weight=700)
    c.rect(36, 74, 888, 3, EDGE, r=1)
    if not static:
        c.rect(36, 74, max(3, 888*frame/max(1, frames-1)), 3, VIOLET, r=1)
    if caption:
        lines = caption_lines(caption)
        c.rect(36, 465, 888, 65, "#0b1324", EDGE, 13)
        for i, line in enumerate(lines):
            c.text(480, 502 + (i-(len(lines)-1)/2)*25, line, 21, INK, "middle")
    return c


def gate_state(plan, index):
    row = plan.rows[index]
    a, b = row[0], row[1] if len(row) == 3 else 0
    if plan.gate in ("xor", "xnor"):
        terms = ((1-a) & b, a & (1-b)) if plan.gate == "xor" else ((1-a) & (1-b), a & b)
        out = int(any(terms))
    else:
        terms = ()
        out = {"and": a & b, "or": a | b, "nand": 1-(a & b), "nor": 1-(a | b),
               "not": 1-a}[plan.gate]
    if out != row[-1]:
        raise ExperimentError("Motion state differs from the verified gate table")
    return a, b, terms, out


def bit(c, x, y, name, value, radius=24):
    c.circle(x, y, radius, "#21483f" if value else PANEL, ON if value else OFF)
    c.text(x, y+8, value, 25, ON if value else MUTED, "middle", 700)
    c.text(x, y-radius-8, name, 14, MUTED, "middle", 700)


def block(c, x, y, name, value, w=82):
    c.rect(x-w/2, y-25, w, 50, "#21483f" if value else PANEL, ON if value else EDGE, 13)
    c.text(x, y+6, name, 17, ON if value else INK, "middle", 700)


def simple_gate(c, plan, state, t):
    a, b, _, out = state
    unary = plan.gate == "not"
    ys = [265] if unary else [205, 325]
    for name, value, y in zip(("A", "B"), (a, b), ys):
        c.wire([(155, y), (320, y)], value, t)
        bit(c, 130, y, name, value)
    if plan.gate in ("and", "nand"):
        shape = "M320 160 H400 Q500 160 500 265 Q500 370 400 370 H320 Z"
    elif unary:
        shape = "M320 160 L500 265 L320 370 Z"
    else:
        shape = "M320 160 Q430 150 500 265 Q430 380 320 370 Q365 265 320 160 Z"
    c.path(shape, VIOLET, 3, "#273753")
    if plan.gate in ("xor", "xnor"):
        c.path("M308 160 Q353 265 308 370", VIOLET, 3)
    c.text(412, 272, plan.gate.upper(), 25, INK, "middle", 700)
    end = 514 if plan.gate in ("nand", "nor", "xnor", "not") else 500
    if end == 514:
        c.circle(507, 265, 7, PANEL, VIOLET)
    c.wire([(end, 265), (740, 265)], out, t, phase=2)
    bit(c, 770, 265, "Y", out, 32)


def circuit(c, plan, state, t):
    a, b, terms, out = state
    expression = {"xor": "Y = A′B + AB′", "xnor": "Y = A′B′ + AB", "and": "Y = A · B",
                  "or": "Y = A + B", "nand": "Y = NOT (A · B)", "nor": "Y = NOT (A + B)",
                  "not": "Y = NOT A"}[plan.gate]
    c.text(480, 103, expression, 20, VIOLET, "middle", 700)
    if plan.gate not in ("xor", "xnor"):
        simple_gate(c, plan, state, t)
        return
    # Separate term lanes make complemented inputs explicit without crossing wires.
    pairs = ((1-a, b), (a, 1-b)) if plan.gate == "xor" else ((1-a, 1-b), (a, b))
    labels = ("A′B", "AB′") if plan.gate == "xor" else ("A′B′", "AB")
    inverted = ((True, False), (False, True)) if plan.gate == "xor" else ((True, True), (False, False))
    for lane, y in enumerate((175, 355)):
        for j, (name, val, raw, inv) in enumerate(zip(("A", "B"), pairs[lane], (a, b), inverted[lane])):
            py = y - 32 + j*64
            c.wire([(116, py), (235, py)], raw, t)
            bit(c, 98, py, name, raw, 17)
            if inv:
                block(c, 273, py, "NOT", val, 64)
                c.wire([(305, py), (398, py), (420, y)], val, t, phase=1)
            else:
                c.wire([(235, py), (398, py), (420, y)], val, t)
        block(c, 460, y, "AND", terms[lane])
        c.text(460, y-38, labels[lane], 19, VIOLET, "middle", 700)
        c.wire([(501, y), (590, y), (635, 265)], terms[lane], t, phase=2)
    block(c, 677, 265, "OR", out)
    c.wire([(718, 265), (790, 265)], out, t, phase=3)
    bit(c, 824, 265, "Y", out, 30)


def table(c, plan, index, state, t):
    c.raw('<g transform="translate(4 68) scale(.66)">')
    simple_gate(c, plan, state, t)
    c.raw('</g>')
    c.rect(615, 110, 309, 325, PANEL, EDGE, 18)
    headers = ("A", "Y") if plan.gate == "not" else ("A", "B", "Y")
    xs = [710, 830] if len(headers) == 2 else [668, 768, 868]
    for x, h in zip(xs, headers):
        c.text(x, 146, h, 18, MUTED, "middle", 700)
    for i, row in enumerate(plan.rows):
        y = 158+i*63
        c.rect(630, y, 279, 54, "#23483f" if i == index else PANEL, ON if i == index else EDGE, 10)
        for x, value in zip(xs, row):
            c.text(x, y+35, value if i <= index else "·", 23, ON if i == index else MUTED, "middle", 700)


def compare(c, plan, index, state, t):
    a, b, _, out = state
    c.text(480, 118, "Compare two signals", 22, MUTED, "middle", 700)
    for x, name, val in ((255, "A", a), (405, "B", b)):
        c.rect(x-48, 175, 96, 112, PANEL, ON if val else EDGE, 18)
        c.text(x, 207, name, 18, MUTED, "middle", 700)
        c.text(x, 260, val, 44, ON if val else INK, "middle", 700)
        c.text(x, 311, "Expected" if name == "A" else "Observed", 15, MUTED, "middle")
    c.text(330, 243, "=" if a == b else "≠", 30, VIOLET, "middle", 700)
    c.wire([(460, 230), (575, 230)], out, t, phase=1)
    block(c, 619, 230, plan.gate.upper(), out)
    c.wire([(660, 230), (747, 230)], out, t, phase=2)
    bit(c, 783, 230, "Y", out, 34)
    c.rect(205, 341, 550, 84, PANEL, EDGE, 16)
    c.text(480, 373, "Matching bits" if a == b else "Different bits", 24, INK, "middle", 700)
    c.text(480, 405, ("Mismatch flag" if plan.gate == "xor" else "Match flag") + f" = {out}",
           17, ON if out else MUTED, "middle", 700)


def rule_view(c, plan, index):
    """Group verified input combinations by their teaching rule."""
    paired = plan.gate in ("xor", "xnor")
    groups = ([[i for i, r in enumerate(plan.rows) if (r[0] == r[1]) == same]
               for same in (True, False)] if paired else
              [[i for i, r in enumerate(plan.rows) if r[-1] == value] for value in (0, 1)])
    labels = ("Matching inputs", "Different inputs") if paired else ("Low output", "High output")
    for x, title, rows in zip((44, 492), labels, groups):
        selected = index in rows
        c.rect(x, 111, 424, 316, PANEL, ON if selected else EDGE, 18)
        c.text(x+22, 150, title, 23, INK, weight=700)
        c.text(x+22, 178, "A B  →  Y" if plan.gate != "not" else "A  →  Y", 15, MUTED)
        for j, i in enumerate(rows):
            row = plan.rows[i]
            y = 204+j*65
            active = i == index
            c.rect(x+22, y, 380, 53, "#29463f" if active else "#202e47", ON if active else EDGE, 10)
            c.text(x+45, y+35, "   ".join(str(n) for n in row[:-1]), 22, INK, weight=700)
            c.text(x+238, y+35, "→", 21, MUTED, "middle")
            c.text(x+365, y+35, f"Y = {row[-1]}", 21, ON if row[-1] else MUTED, "end", 700)


def worked_case(c, plan, state, t):
    a, b, _, out = state
    c.raw('<g transform="translate(0 66) scale(.72)">')
    simple_gate(c, plan, state, t)
    c.raw('</g>')
    c.rect(590, 120, 334, 307, PANEL, EDGE, 18)
    c.text(614, 155, "WORKED CASE", 15, VIOLET, weight=700)
    c.text(614, 205, f"A = {a}" + (f"   B = {b}" if plan.gate != "not" else ""), 23, INK, weight=700)
    if plan.gate in ("xor", "xnor"):
        reason = "Bits match" if a == b else "Bits differ"
    elif plan.gate == "not":
        reason = "Invert A"
    else:
        reason = "Both inputs high" if a and b else "Both inputs low" if not (a or b) else "Inputs differ"
    c.text(614, 252, reason, 20, MUTED)
    c.path("M615 276 H898", EDGE, 2)
    c.text(614, 326, f"Y = {out}", 32, ON if out else MUTED, weight=700)
    c.text(614, 375, "Output high" if out else "Output low", 19, MUTED)


def linear(c, plan, t):
    m, b = plan.slope, plan.intercept
    lo, hi = min(-2*m+b, 2*m+b, 0)-1, max(-2*m+b, 2*m+b, 0)+1
    px = lambda x: 110+(x+2)*130
    py = lambda y: 410-(y-lo)*270/(hi-lo)
    c.rect(44, 105, 620, 326, PANEL, EDGE, 18)
    for tick in (-2, -1, 0, 1, 2):
        x = px(tick)
        c.path(f"M{x} 140 V410", EDGE, 1)
        c.text(x, 425, tick, 12, MUTED, "middle")
    for tick in (lo+(hi-lo)*i/4 for i in range(5)):
        y = py(tick)
        c.path(f"M110 {y} H630", EDGE, 1)
        c.text(101, y+4, f"{tick:g}", 12, MUTED, "end")
    c.path(f"M{px(-2)} {py(0)} H{px(2)} M{px(0)} 140 V410", OFF, 2)
    # Compute the graph and readout from the same displayed input.
    x = round(2*ease(t), 2)
    y = m*x+b
    c.path(f"M{px(-2)} {py(-2*m+b)} L{px(2)} {py(2*m+b)}", OFF, 2)
    c.path(f"M{px(0)} {py(b)} L{px(x)} {py(y)}", VIOLET, 4)
    c.path(f"M{px(0)} {py(b)} H{px(x)} V{py(y)}", ON, 2, extra='stroke-dasharray="5 5"')
    c.circle(px(0), py(b), 5, VIOLET)
    c.circle(px(x), py(y), 7, ON)
    c.text(85, 135, "y", 18, MUTED)
    c.text(630, py(0)-8, "x", 18, MUTED)
    c.rect(684, 105, 240, 326, PANEL, EDGE, 18)
    c.text(804, 151, "BUILD THE FORMULA", 13, VIOLET, "middle", 700)
    formula = ("y = mx + b" if t < .25 else
               f"y = {m:g}x {'+' if b >= 0 else '−'} {abs(b):g}")
    c.text(804, 192, formula, 22, INK, "middle", 700)
    c.text(804, 229, f"Slope  m = {m:g}", 18, VIOLET, "middle", 700)
    c.text(804, 258, f"Intercept  b = {b:g}", 18, MUTED, "middle")
    c.path("M710 274 H898", EDGE, 2)
    c.text(804, 313, f"x = {x:.2f}", 20, MUTED, "middle")
    value = f"{y:.4f}".rstrip("0").rstrip(".")
    c.text(804, 352, f"y = {value}", 24, ON, "middle", 700)


def stack(c, plan, stage, t):
    c.rect(44, 105, 460, 326, PANEL, EDGE, 18)
    c.rect(525, 105, 399, 326, PANEL, EDGE, 18)
    c.text(67, 135, "SOURCE", 15, VIOLET, weight=700)
    for i, line in enumerate(plan.code_lines):
        y = 168+i*35
        if i == stage+1:
            c.rect(60, y-23, 428, 31, "#29463f", ON, 6)
        c.text(72, y, line, 17, INK, weight=700 if i == stage+1 else 400)
    c.text(550, 135, "STACK  /  TOP FIRST", 15, VIOLET, weight=700)
    values = plan.stacks[stage] if stage >= 0 else []
    for i, value in enumerate(values):
        y = 399-i*38
        if i == len(values)-1 and stage >= 0 and plan.operations[stage].startswith("push "):
            y -= 18*(1-ease(min(1, t*4)))
        c.rect(605, y-25, 190, 32, "#29463f", ON if i == len(plan.stacks[stage])-1 else EDGE, 7)
        c.text(700, y-3, value, 18, INK, "middle", 700)
    if not values:
        c.text(724, 280, "Empty", 24, MUTED, "middle")


def event_schedule(plan, frames, cues):
    if plan.kind == "stack":
        anchors = [cue_frame(cues, op if op.startswith("push ") else "Pop the top value")
                   for op in plan.operations]
        if (all(a is not None and 0 < a < frames for a in anchors)
                and all(a < b for a, b in zip(anchors, anchors[1:]))):
            return [(0, -1), *zip(anchors, range(len(anchors)))]
        count = len(plan.operations)+1
        return [(round(i*frames/count), i-1) for i in range(count)]
    if plan.kind in ("linear", "concept", "array_trace"):
        return [(0, 0)]
    if plan.kind == "gate_rule":
        # Match the narrated condition, rather than cycling through unrelated
        # rows while the speaker describes a particular condition.
        text = " ".join(c["text"] for c in cues)
        patterns = [(r"both (?:inputs|bits) (?:are )?(?:one|high)", lambda r: r[0] == r[1] == 1),
                    (r"both (?:inputs|bits) (?:are )?(?:zero|low)", lambda r: r[0] == r[1] == 0),
                    (r"at least one (?:input|bit)(?: is)? (?:one|high)", lambda r: any(r[:-1]))]
        if plan.gate in ("xor", "xnor"):
            patterns += [(r"matching (?:bits|inputs)|(?:bits|inputs) (?:are )?(?:equal|match)",
                          lambda r: r[0] == r[1]),
                         (r"different (?:bits|inputs)|(?:bits|inputs) (?:are )?(?:different|differ)",
                          lambda r: r[0] != r[1])]
        matches = []
        for pattern, predicate in patterns:
            for match in re.finditer(pattern, text, re.I):
                row = next((i for i, r in enumerate(plan.rows) if predicate(r)), None)
                frame = cue_frame(cues, match.group())
                if row is not None and frame is not None:
                    matches.append((frame, row))
        if matches:
            events = [(0, sorted(matches)[0][1])]
            for frame, row in sorted(matches):
                if 0 < frame < frames and frame > events[-1][0] and row != events[-1][1]:
                    events.append((frame, row))
            return events
    mode = ("compare" if plan.kind == "gate_compare" else "row" if plan.kind == "gate_intro" or
            (plan.kind == "gate_step" and len(plan.order) <= 1)
            else "sequence" if plan.order else "cycle")
    data = {"mode": mode, "rows": plan.rows, "order": plan.order,
            "row": plan.order[0] if plan.order else 0}
    return schedule(data, frames, cues)


def frame_svg(plan, frame, frames, cues, events=None, static=False):
    events = events or event_schedule(plan, frames, cues)
    stage = max(i for i, (start, _) in enumerate(events) if start <= frame)
    start, index = events[stage]
    end = events[stage+1][0] if stage+1 < len(events) else frames
    t = (frame-start)/max(1, end-start-1)
    caption = next((q["text"] for q in cues if q["start"] <= frame < q["end"]), "")
    c = base(plan, frame, frames, caption, static)
    if not static and plan.kind in ("gate_circuit", "gate_step"):
        zoom = .98 + .02*ease(min(1, t*4))
        c.raw(f'<g transform="translate(480 265) scale({zoom:.5f}) translate(-480 -265)">')
    if plan.kind.startswith("gate_"):
        state = gate_state(plan, index)
        if plan.kind == "gate_circuit":
            circuit(c, plan, state, t)
        elif plan.kind == "gate_table":
            c.transform = (4, 68, .66)
            table(c, plan, index, state, t)
        elif plan.kind == "gate_compare":
            compare(c, plan, index, state, t)
        elif plan.kind == "gate_rule":
            rule_view(c, plan, index)
        elif plan.kind == "gate_step":
            c.transform = (0, 66, .72)
            worked_case(c, plan, state, t)
        else:
            simple_gate(c, plan, state, t)
            c.text(480, 411, "INPUTS    →    LOGIC    →    OUTPUT", 18, VIOLET, "middle", 700)
            c.text(480, 440, "Y is high" if state[-1] else "Y is low", 19, ON if state[-1] else MUTED, "middle", 700)
    elif plan.kind == "linear":
        linear(c, plan, t)
    elif plan.kind == "stack":
        stack(c, plan, index, t)
    if not static and plan.kind in ("gate_circuit", "gate_step"):
        c.raw("</g>")
    c.raw("</svg>")
    svg = "".join(c.parts)
    return (svg, c.wires) if static else svg


def raster(svg):
    path, _ = font_config()
    return svg_to_bytes(svg_string=svg, skip_system_fonts=True, font_files=[path])


def pulse_position(points, progress):
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    distance = (progress % 1) * sum(lengths)
    for a, b, length in zip(points, points[1:], lengths):
        if distance <= length:
            t = distance / length if length else 0
            return a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t
        distance -= length
    return points[-1]


def gate_frames(plan, frames, cues, events):
    """Cache native vector backgrounds; animate only the native signal overlay.

    The cache is local to a scene and bounded. Every layer uses the same event
    index, so labels, wires, table rows and output change in the same frame.
    """
    @lru_cache(maxsize=8)
    def background(index, caption):
        cue = [{"start": 0, "end": frames, "text": caption}] if caption else []
        svg, wires = frame_svg(plan, index, frames, cue, events, static=True)
        with Image.open(io.BytesIO(raster(svg))) as image:
            return image.convert("RGB"), wires

    stage = 0
    for frame in range(frames):
        while stage+1 < len(events) and events[stage+1][0] <= frame:
            stage += 1
        start = events[stage][0]
        cue = next((q for q in cues if q["start"] <= frame < q["end"]), None)
        image, wires = background(start, cue["text"] if cue else None)
        # The cache key includes the caption; static SVG itself is evaluated at
        # the event start, so supply an interval covering that frame.
        image = image.copy()
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rounded_rectangle((72, 148, 72+max(6, 1776*frame/max(1, frames-1)), 154),
                               radius=2, fill=VIOLET)
        # A pulse travels through input, inversion, terms and output in order.
        # Its glow fades at segment boundaries; the underlying state stays atomic.
        cycle = ((frame-start) / (FPS*2.4)) % 1
        for points, phase in wires:
            part = cycle*4-phase
            if 0 < part < 1:
                x, y = pulse_position(points, ease(part))
                alpha = round(150*math.sin(math.pi*part))
                x, y = 2*x, 2*y
                draw.ellipse((x-17, y-17, x+17, y+17), fill=(64, 225, 194, alpha//3))
                draw.ellipse((x-8, y-8, x+8, y+8), fill=(64, 225, 194, alpha))
                draw.ellipse((x-4, y-4, x+4, y+4), fill="#d4fff5")
        yield image


def render_motion(ctx, plan, manifest, audio_key, path):
    plan = MotionPlan.model_validate(plan)
    frames, cues = manifest["frames"], manifest["cues"]
    events = event_schedule(plan, frames, cues)
    # Render SVG at the target size; there is no low resolution image to upscale.
    if manifest["fps"] != FPS:
        raise ExperimentError("Vector motion requires 30 frames per second")
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
            "-r", str(FPS), "-i", "pipe:0"]
    if audio_key:
        args += ["-i", str(ctx.source(audio_key)), "-af", "apad", "-c:a", "aac", "-ar", "24000"]
    args += ["-frames:v", str(frames), "-t", f"{frames/FPS:.9f}", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2", "-movflags", "+faststart", str(path)]
    with tempfile.TemporaryFile() as errors:
        proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            if plan.kind.startswith("gate_"):
                for image in gate_frames(plan, frames, cues, events):
                    proc.stdin.write(image.tobytes())
            else:
                for frame in range(frames):
                    png = raster(frame_svg(plan, frame, frames, cues, events))
                    with Image.open(io.BytesIO(png)) as im:
                        proc.stdin.write(im.convert("RGB").tobytes())
            proc.stdin.close()
            if proc.wait(timeout=120):
                raise ExperimentError("Local vector encoding failed", "execution_failed")
        except BaseException:
            proc.kill()
            proc.wait()
            path.unlink(missing_ok=True)
            raise
    return path
