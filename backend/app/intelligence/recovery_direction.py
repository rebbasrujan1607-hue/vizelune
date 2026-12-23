"""Source-linked continuity for checked affine teaching scenes.

Only a previously checked affine formula can supply graph states. The source
must explicitly refer to the same kind of relationship; unrelated sections
and new equations end the link. This does not validate prose claims.
"""
import re

from .cinematic import Storyboard, path, pose, track, txt


def continuation(text, previous, remaining, allow_generic=False):
    if not previous or previous.kind != "linear" or remaining <= 0:
        return None
    if (re.search(r"(?im)^\s*[a-z]\s*=", text) or
            re.search(r"(?i)\b(?:another|different|new)\s+(?:line|equation|function)\b", text)):
        return None
    if not re.search(r"(?i)\b(?:line|slope|intercept)\b", text):
        return None
    # Check only explicit numeric point claims in this limited source form.
    for x, y in re.findall(r"(?i)\bat\s+x\s*=\s*(-?\d+(?:\.\d+)?)\s+(?:the value|it)\s+is\s+(-?\d+(?:\.\d+)?)", text):
        if abs(previous.slope * float(x) + previous.intercept - float(y)) > 1e-8:
            raise ValueError("A stated point conflicts with the checked linear equation.")
    if (previous.slope < 0 and previous.intercept > 0
            and 0 < -previous.intercept / previous.slope <= 2
            and re.search(r"(?i)\bx\s*=\s*0\b", text)
            and re.search(r"(?i)\b(?:until|stops? at)\b.*\b(?:zero|empty)\b", text)):
        return previous, "bounded"
    # In the normal path require an explicit link, not just a generic mention.
    if not allow_generic and not re.search(r"(?i)\b(?:at x|slope|intercept)\b", text):
        return None
    role = "change" if re.search(r"(?i)\bslope\b", text) else "points"
    return previous, role


def continue_linear(board, role):
    """Keep the checked graph in place; reveal points or a rise/run triangle."""
    m, b = board.motion.slope, board.motion.intercept
    if board.motion.kind != "linear" or role not in ("points", "change", "bounded"):
        raise ValueError("A verified linear storyboard is required.")
    lo = min(-2*m+b, 2*m+b, 0)-1
    hi = max(-2*m+b, 2*m+b, 0)+1
    px = lambda x: 180+(x+2)*145
    py = lambda y: 395-(y-lo)*280/(hi-lo)
    objects = []
    for obj in board.objects:
        if obj.id == "function.line":
            obj = obj.model_copy(update={"poses": [pose(0, 0, 0), pose(1, 0, 0)]})
        elif obj.id == "function.point" or obj.id == "formula.general":
            continue
        objects.append(obj)
    def visible(x, y, start):
        if start == 0:
            return [pose(0, x, y), pose(1, x, y)]
        return [pose(0, x, y, opacity=0), pose(start, x, y, opacity=0),
                pose(min(start+.12, .95), x, y), pose(1, x, y)]
    if role == "points":
        for i, x in enumerate((0, 1, 2)):
            y = m*x+b
            start = .08+i*.22
            objects.append(track(f"sample.{i}", "circle", visible(px(x), py(y), start),
                                 radius=8, fill="#58e2c3", stroke="#58e2c3", layer=5))
            lx, ly = (px(x)+40, py(y)+18) if i == 2 else (px(x), py(y)-19)
            objects.append(txt(f"sample.label.{i}", f"({x}, {y:g})",
                visible(lx, ly, start), font_size=16, stroke="#58e2c3", layer=6))
    elif role == "bounded" and m < 0 and b > 0 and -b/m <= 2:
        end = -b/m
        objects.append(path("domain.segment", [(px(0), py(b)), (px(end), py(0))],
            [pose(0, 0, 0, reveal=0), pose(.15, 0, 0, reveal=0), pose(.8, 0, 0), pose(1, 0, 0)],
            stroke="#58e2c3", stroke_width=7, layer=5))
        objects.append(txt("domain.label", f"0 ≤ x ≤ {end:g}", visible(855, 370, .4),
                           font_size=22, stroke="#58e2c3", layer=6))
    elif m != 0:
        points = [(px(0), py(b)), (px(1), py(b)), (px(1), py(m+b))]
        objects.append(path("slope.steps", points,
            [pose(0, 0, 0, reveal=0), pose(.15, 0, 0, reveal=0),
             pose(.75, 0, 0), pose(1, 0, 0)], stroke="#58e2c3", stroke_width=4, layer=5))
        objects.append(txt("slope.run", "Δx = 1", visible((px(0)+px(1))/2, py(b)+20, .15),
                           font_size=16, stroke="#58e2c3", layer=6))
        objects.append(txt("slope.rise", f"Δy = {m:g}", visible(px(1)+42, (py(b)+py(m+b))/2, .4),
                           font_size=16, stroke="#58e2c3", layer=6))
    return Storyboard.model_validate({**board.model_dump(), "objects": objects,
        "continuity": "linear.graph", "strategy": "trace"})
