"""Local raster panels for bounded tables and ideal Boolean gate demonstrations."""
import math
import textwrap
from typing import Literal

from pydantic import Field

from ..contracts.common import Model
from ..intelligence.gate_lesson import expected_rows
from .common import ExperimentError


class GateVisual(Model):
    mode: Literal["cycle", "row", "sequence", "compare"]
    gate: Literal["and", "or", "nand", "nor", "xor", "xnor", "not"]
    rows: list[list[int]]
    row: int = Field(default=0, ge=0, le=3)
    order: list[int] = Field(default_factory=list, max_length=4)


class TableVisual(Model):
    mode: Literal["table"]
    headers: list[str] = Field(min_length=1, max_length=12)
    rows: list[list[str]] = Field(min_length=1, max_length=100)


def validate_visual(data):
    if data is None:
        return None
    if data.get("mode") == "table":
        v = TableVisual.model_validate(data)
        if len(v.headers) > 4 or any(len(row) != len(v.headers) for row in v.rows) or any(
            len(s) > 80 for row in [v.headers, *v.rows] for s in row
        ):
            raise ExperimentError("Table exceeds readable bounds")
    else:
        v = GateVisual.model_validate(data)
        if (any(type(x) is not int for row in v.rows for x in row)
                or sorted(map(tuple, v.rows)) != expected_rows(v.gate)
                or v.row >= len(v.rows)
                or (v.mode == "compare" and v.gate not in ("xor", "xnor"))
                or (v.mode == "sequence" and (not v.order or len(set(v.order)) != len(v.order)
                    or any(type(i) is not int or not 0 <= i < len(v.rows) for i in v.order)))):
            raise ExperimentError("Gate visual differs from the ideal truth table")
        # Row references use canonical input order, even if an adapter returns
        # the same valid table in a different order.
        v.rows = sorted(v.rows)
    return v.model_dump()


def visual_steps(data):
    if not data:
        return 1
    if data["mode"] == "cycle":
        return len(data["rows"])
    if data["mode"] == "sequence":
        return len(data["order"])
    if data["mode"] == "compare":
        return 2
    if data["mode"] == "table":
        return max(1, math.ceil(len(data["rows"]) / 8))
    return 1


def visual_boundaries(data, frames, cues):
    """Prefer the caption cue for the second comparison when timing is available."""
    if data["mode"] == "compare":
        words = " ".join(c["text"] for c in cues)
        position = words.casefold().find("compare zero with one")
        offset = 0
        for cue in cues:
            if offset <= position < offset + len(cue["text"]) and 0 < cue["start"] < frames:
                return [0, cue["start"], frames]
            offset += len(cue["text"]) + 1
    steps = visual_steps(data)
    return sorted({0, frames, *(math.ceil(i * frames / steps) for i in range(1, steps))})


def panel(data, step):
    from PIL import Image, ImageDraw
    from .text_render import font
    image = Image.new("RGB", (310, 270), "#ffffff")
    d = ImageDraw.Draw(image)
    ink, accent, muted = "#282039", "#6948c5", "#64748b"
    d.rounded_rectangle((1, 1, 308, 268), radius=12, fill="#ffffff", outline="#e2daf5", width=2)
    if data["mode"] == "table":
        headers, rows = data["headers"], data["rows"][step*8:(step+1)*8]
        cols = len(headers)
        if cols > 4:
            raise ExperimentError("Visual tables support up to four readable columns")
        width = 290 / cols
        for i, row in enumerate([headers, *rows]):
            y = 12 + 29*i
            d.rectangle((10, y, 300, y+27), fill="#eee7ff" if i == 0 else "#f8f6ff")
            for j, value in enumerate(row):
                if d.textlength(value, font=font(15)) > width-8:
                    raise ExperimentError("Table cell exceeds readable width")
                d.text((10+width*(j+.5), y+13), value, font=font(15), anchor="mm", fill=ink)
        return image
    rows = data["rows"]
    index = (step if data["mode"] in ("cycle", "compare") else data["order"][step] if data["mode"] == "sequence"
             else data.get("row", 0))
    row = rows[index]
    gate = data["gate"]
    unary = gate == "not"
    a, b, out = (row[0], 0, row[-1]) if unary else row
    def wire(points, bit):
        d.line(points, fill="#6948c5" if bit else "#94a3b8", width=4, joint="curve")
    wire([(25, 70 if unary else 48), (99, 70 if unary else 48)], a)
    if not unary:
        wire([(25, 91), (99, 91)], b)
    wire([(208, 70), (286, 70)], out)
    # Standard gate silhouettes: flat input for AND, curved input for OR/XOR.
    if unary:
        d.polygon([(99, 28), (197, 70), (99, 112)], fill="#f1ebff", outline=accent, width=3)
    elif gate in ("and", "nand"):
        d.rectangle((99, 27, 150, 113), fill="#f1ebff")
        d.pieslice((107, 27, 207, 113), -90, 90, fill="#f1ebff", outline=accent, width=3)
        d.line([(150, 27), (99, 27), (99, 113), (150, 113)], fill=accent, width=3)
    else:
        # Sample quadratic curves to draw a smooth OR outline.
        def curve(p0, p1, p2):
            return [((1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0],
                     (1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1])
                    for t in (i/20 for i in range(21))]
        outline = (curve((96, 27), (169, 18), (205, 70))
                   + curve((205, 70), (169, 122), (96, 113))
                   + curve((96, 113), (130, 70), (96, 27)))
        d.polygon(outline, fill="#f1ebff")
        d.line(outline + [outline[0]], fill=accent, width=3)
        if gate in ("xor", "xnor"):
            d.line(curve((85, 27), (119, 70), (85, 113)), fill=accent, width=3)
    if gate in ("nand", "nor", "xnor", "not"):
        d.ellipse((198, 62, 213, 77), fill="white", outline=accent, width=3)
    d.text((153, 70), gate.upper(), font=font(16), anchor="mm", fill=ink)
    for label, bit, y in ([("A", a, 70)] if unary else [("A", a, 48), ("B", b, 91)]):
        d.text((12, y-13), f"{label}={bit}", font=font(15), anchor="lm", fill=ink)
    d.text((296, 55), f"Y={out}", font=font(15), anchor="rm", fill=ink)
    headers = ("A", "Y") if unary else ("A", "B", "Y")
    title = ("Bit comparison: equal" if a == b else "Bit comparison: different") if data["mode"] == "compare" else "Ideal truth table"
    d.text((155, 130), title, font=font(15), anchor="mm", fill=muted)
    for i, values in enumerate([headers, *rows]):
        y = 145 + i*23
        if i == index+1:
            d.rounded_rectangle((58, y, 252, y+22), radius=5, fill="#e4d7ff")
        for j, value in enumerate(values):
            d.text((310*(j+1)/(len(values)+1), y+11), str(value), font=font(16), anchor="mm", fill=ink)
    return image


def caption_lines(text, face, max_width=560):
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lines, current = [], ""
    for word in text.split():
        if d.textlength(word, font=face) > max_width:
            raise ExperimentError("Caption word exceeds readable width")
        candidate = (current + " " + word).strip()
        if current and d.textlength(candidate, font=face) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines
