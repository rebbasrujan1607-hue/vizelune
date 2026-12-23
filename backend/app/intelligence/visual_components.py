"""Trusted, bounded constructors for reusable visual groups.

Inputs are data, never expressions or code to execute. Coordinates and numeric
samples must be supplied by a checked source or explicitly conceptual plan.
"""
import math

from .universal_visual import VisualObject


def _group(name, x, y):
    return VisualObject(id=name, shape="group", x=x, y=y)


def table(name, rows, *, x, y, cell_width=140, cell_height=48):
    """A small table in group-local coordinates, centered on its origin."""
    if not 1 <= len(rows) <= 5 or not 1 <= len(rows[0]) <= 5:
        raise ValueError("Table exceeds the visual budget")
    cols = len(rows[0])
    if any(len(row) != cols for row in rows) or not 80 <= cell_width <= 160 or not 36 <= cell_height <= 65:
        raise ValueError("Invalid table dimensions")
    objects = [_group(name, x, y)]
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if not isinstance(value, str) or not value.strip() or len(value) > min(12, int(cell_width/12)):
                raise ValueError("Table label cannot fit legibly")
            cx, cy = (c-(cols-1)/2)*cell_width, (r-(len(rows)-1)/2)*cell_height
            objects.append(VisualObject(id=f"{name}_b{r}_{c}", parent=name, shape="rectangle",
                x=cx, y=cy, width=cell_width-2, height=cell_height-2, tone="muted", layer=1))
            objects.append(VisualObject(id=f"{name}_t{r}_{c}", parent=name, shape="text",
                x=cx, y=cy, text=value, font_size=18, layer=5))
    return objects


def code_display(name, lines, *, x, y):
    """Display bounded source lines as inert text; this never evaluates code."""
    if not 1 <= len(lines) <= 6 or any(not isinstance(s, str) or not s.strip() or len(s) > 36
                                      or "\n" in s or "\r" in s for s in lines):
        raise ValueError("Code display exceeds the visual budget")
    from ..engines.cinematic_render import font
    objects = [_group(name, x, y)]
    for i, line in enumerate(lines):
        # The renderer centers text; offset each line to share a left edge.
        half = font(18).getlength(line)/4
        objects.append(VisualObject(id=f"{name}_l{i}", parent=name, shape="text",
            x=-220+half, y=(i-(len(lines)-1)/2)*27, text=line, font_size=18, layer=5))
    return objects


def graph(name, points, *, x, y):
    """Plot provided numeric samples on explicit min/max axes, without evaluating a formula."""
    if not 2 <= len(points) <= 24 or any(len(p) != 2 or not all(math.isfinite(v) for v in p) for p in points):
        raise ValueError("Graph needs bounded finite samples")
    xs, ys = zip(*points)
    if min(xs) == max(xs) or min(ys) == max(ys) or any(a >= b for a,b in zip(xs, xs[1:])):
        raise ValueError("Graph requires increasing x and nonconstant ranges")
    objects = [_group(name, x, y)]
    def path(suffix, coords, tone):
        cx = (min(a for a,b in coords)+max(a for a,b in coords))/2
        cy = (min(b for a,b in coords)+max(b for a,b in coords))/2
        w = max(2, max(a for a,b in coords)-min(a for a,b in coords))
        h = max(2, max(b for a,b in coords)-min(b for a,b in coords))
        objects.append(VisualObject(id=f"{name}_{suffix}", parent=name, shape="path", x=cx, y=cy,
            width=w, height=h, points=[((a-cx)*2/w, (b-cy)*2/h) for a,b in coords], tone=tone, layer=2))
    path("axes", [(-180,-110),(-180,110),(180,110)], "muted")
    path("curve", [(-180+360*(a-min(xs))/(max(xs)-min(xs)),
                     110-220*(b-min(ys))/(max(ys)-min(ys))) for a,b in points], "accent")
    for i, (label, px, py) in enumerate([
        (f"{min(xs):g}",-180,133), (f"{max(xs):g}",180,133),
        (f"{min(ys):g}",-212,110), (f"{max(ys):g}",-212,-110)]):
        objects.append(VisualObject(id=f"{name}_n{i}", parent=name, shape="text",
            x=px, y=py, text=label, font_size=16, layer=5))
    return objects


def collection(name, labels, *, x, y):
    """An ordered collection, using the same composable table primitives."""
    return table(name, [labels], x=x, y=y)
