"""Vector teaching shots for independently replayed bounded array traces."""
from .cinematic import Anchor, CameraPose, Storyboard, path, pose, track, txt
from .array_teaching import WORDS
from ..veim.trace import replay


def array_story(motion, narration, concept_ids, objective_ids):
    trace = motion.trace
    states = replay(trace)
    compares = [s for s in states if s["op"] == "compare"]
    if not compares:
        raise ValueError("A search demonstration needs comparisons")
    n = len(trace.elements)
    objects = []
    still = lambda x, y: [pose(0, x, y), pose(1, x, y)]

    def window(x, y, lo, hi):
        if lo == 0 and hi == 1:
            return still(x, y)
        keys = [pose(0, x, y, opacity=1 if lo == 0 else 0)]
        if lo:
            keys += [pose(lo-.002, x, y, opacity=0), pose(lo, x, y)]
        if hi < 1:
            keys += [pose(hi-.002, x, y), pose(hi, x, y, opacity=0)]
        keys.append(pose(1, x, y, opacity=1 if hi == 1 else 0))
        return keys

    def label(id_, text, x, y, size=22, color="#edf4ff", poses=None):
        objects.append(txt(id_, text, poses or still(x, y), font_size=size, stroke=color, layer=6))

    label("title", "Linear search", 480, 43, 29, "#c7bbff")
    if motion.trace_mode == "cost":
        # A worst case scan compares every element once, including an absent target.
        label("cost.title", "Worst case: one comparison per item", 480, 95, 24)
        for i in range(1, 7):
            y = 130+i*45
            label(f"cost.n.{i}", f"n = {i}", 150, y, 19, "#aabbd0")
            objects.append(path(f"cost.bar.{i}", [(220, y), (220+i*86, y)], still(0, 0),
                                stroke="#58e2c3", stroke_width=9, layer=3))
            label(f"cost.v.{i}", str(i), 250+i*86, y, 18)
    else:
        width = min(125, 730/n)
        xs = [480+(i-(n-1)/2)*width for i in range(n)]
        label("target", f"Target: {trace.target}", 480, 82, 21, "#58e2c3")
        for i, (x, element) in enumerate(zip(xs, trace.elements)):
            objects.append(track(f"cell.{i}", "circle", still(x, 144), radius=34,
                                 fill="#202c48", stroke="#647897", layer=2))
            label(f"value.{i}", str(element.value), x, 144, 26)
            label(f"index.{i}", str(i), x, 193, 16, "#aabbd0")
        count = len(compares)
        # Reserve a final hold for the result; pointer movement occurs between comparisons.
        times = [.08 + i*.72/max(1, count) for i in range(count)]
        pointer = [pose(0, xs[0], 218)]
        for i, t in enumerate(times):
            x = xs[i]
            if i:
                pointer += [pose(t-.035, xs[i-1], 218), pose(t, x, 218)]
            lo, hi = t, times[i+1]-.035 if i+1 < count else .88
            objects.append(track(f"focus.{i}", "circle", window(x, 144, lo, hi),
                                 radius=37, stroke="#58e2c3", stroke_width=3, layer=3))
            value = trace.elements[i].value
            relation = "matches" if value == trace.target else "does not match"
            label(f"decision.{i}", f"{value} {relation} {trace.target}", 480, 266, 24,
                  "#58e2c3", window(480, 266, lo, hi))
            if motion.trace_mode == "code":
                line_y = 325 + compares[i]["line"]*30
                objects.append(path(f"code.focus.{i}", [(120, line_y+12), (840, line_y+12)],
                                    window(0, 0, lo, hi), stroke="#58e2c3", stroke_width=5, layer=3))
        pointer.append(pose(1, xs[count-1], 218))
        objects.append(txt("pointer", "i", pointer, font_size=19, stroke="#58e2c3", layer=6))
        found = states[-1]["found"]
        result = f"Return index {found}" if found is not None else "Return no result"
        label("result", result, 480, 266, 24, "#58e2c3", window(480, 266, .88, 1))
        if motion.trace_mode == "code":
            from ..engines.cinematic_render import font
            code_font = font(21)
            for i, line in enumerate(trace.source_lines):
                # Text is center-anchored by the renderer; use measured width to
                # align each line to the same left edge, preserving indentation.
                x = 130 + code_font.getlength(line)/4
                label(f"code.line.{i}", line, x, 325+i*30, 21, "#edf4ff")
    anchors = []
    if motion.trace_mode == "walk":
        for i in range(len(compares)):
            phrase = f"At index {WORDS[i]}"
            if phrase in narration:
                anchors.append(Anchor(at=.08+i*.72/max(1, len(compares)), phrase=phrase))
    return Storyboard(motion=motion, objective="Explain the checked search states",
        relationships=["A comparison either finds the target or advances the index"],
        strategy="trace", focus="signals", continuity="array.search", narration=narration,
        concept_ids=list(concept_ids), objective_ids=list(objective_ids), anchors=anchors,
        objects=objects, camera=[CameraPose(at=0, x=480, y=240), CameraPose(at=1, x=480, y=240)])
