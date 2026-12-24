"""Pure frame evaluation shared by the vector and trusted Manim adapters."""
import math

from ..intelligence.cinematic import interpolate
from ..intelligence.gate_lesson import gate_value

LOW, HIGH = "#647897", "#58e2c3"
FIELDS = ("x", "y", "scale", "opacity", "reveal", "morph", "travel", "rotation",
          "stretch_x", "stretch_y", "tint")


def frame_at_animation_alpha(alpha, frames):
    """Map Manim's elapsed-time fraction to the vector renderer's frame clock."""
    if frames < 1 or not math.isfinite(alpha):
        raise ValueError("Invalid frame clock")
    return min(frames - 1, max(0, round(alpha * frames)))


def mix_color(a, b, t):
    if not a or not b:
        return a
    return "#" + "".join(f"{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}" for i in (1,3,5))


def logical_signals(motion, index):
    if not motion.gate:
        return {}
    row = motion.rows[index]
    a, b = row[0], row[1] if len(row) == 3 else 0
    y = gate_value(motion.gate, a, b)
    if y != row[-1]:
        raise ValueError("Storyboard state conflicts with the verified gate")
    terms = ((1-a)&b, a&(1-b)) if motion.gate == "xor" else ((1-a)&(1-b), a&b)
    if motion.gate == "nor":
        terms = (a | b, 0)
    elif motion.gate == "nand":
        terms = (a & b, 0)
    return {"A":a,"B":b,"Y":y,"notA":1-a,"notB":1-b,"term1":terms[0],"term2":terms[1]}


def warp_time(at, anchors):
    if not anchors:
        return at
    points = [(0,0), *anchors, (1,1)]
    for (a,b),(c,d) in zip(points,points[1:]):
        if at <= d:
            return a+(c-a)*(at-b)/max(1e-9,d-b)
    return 1


def partial_path(points, fraction, closed=False):
    if fraction >= .999:
        return [*points, points[0]] if closed else points
    if fraction <= 0:
        return []
    pts = [*points,points[0]] if closed else points
    lengths = [math.dist(a,b) for a,b in zip(pts,pts[1:])]
    left, out = sum(lengths)*fraction, [pts[0]]
    for a,b,n in zip(pts,pts[1:],lengths):
        if left >= n:
            out.append(b)
            left -= n
        else:
            t = left/max(n,1e-9)
            out.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
            break
    return out


def position_on_path(points, t):
    lengths = [math.dist(a,b) for a,b in zip(points,points[1:])]
    left = sum(lengths)*max(0,min(1,t))
    for a,b,n in zip(points,points[1:],lengths):
        if left <= n:
            f = left/max(n,1e-9)
            return (a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f)
        left -= n
    return points[-1]


def boundary_point(item, toward):
    """Intersect a ray from a visual center with its current closed outline."""
    x, y = item["x"], item["y"]
    dx, dy = toward[0]-x, toward[1]-y
    length = math.hypot(dx, dy)
    if length < 1e-6:
        raise ValueError("Connected objects have coincident centers")
    if item["shape"] == "circle":
        r = item["radius"]
        return x+dx*r/length, y+dy*r/length
    if not item["closed"]:
        raise ValueError("Connection requires a closed outline")
    points = item["points"]
    hits = []
    for (ax, ay), (bx, by) in zip(points, [*points[1:], points[0]]):
        ex, ey = bx-ax, by-ay
        cross = dx*ey-dy*ex
        if abs(cross) < 1e-9:
            continue
        t = ((ax-x)*ey-(ay-y)*ex)/cross
        u = ((ax-x)*dy-(ay-y)*dx)/cross
        if t >= 0 and 0 <= u <= 1:
            hits.append(t)
    if not hits:
        raise ValueError("Connection outline has no boundary intersection")
    t = min(hits)
    return x+t*dx, y+t*dy


def evaluate(board, frame, frames, events, anchors=()):
    """Return screen-space primitives. Logical values switch together on event frames."""
    u = warp_time(frame/max(1,frames-1), anchors)
    index = next((i for start,i in reversed(events) if start <= frame), events[0][1])
    stage_start = max(start for start, _ in events if start <= frame)
    stage_end = next((start for start, _ in events if start > frame), frames)
    stage_progress = (frame - stage_start) / max(1, stage_end - stage_start - 1)
    signals = logical_signals(board.motion,index) if board.motion.gate else {}
    camera = interpolate(board.camera,u,("x","y","zoom"))
    zoom = camera["zoom"]
    fade = (min(1, frame/max(1,min(10,frames*.04)),
                (frames-1-frame)/max(1,min(10,frames*.04))) if board.transition == "fade" else 1)
    def project(x,y):
        return (480+(x-camera["x"])*zoom, 240+(y-camera["y"])*zoom)
    result = []
    for obj in sorted(board.objects,key=lambda o:o.layer):
        p = interpolate(obj.poses,u,FIELDS)
        if board.motion.kind == "gate_step" and obj.id == "rule.caption":
            p["opacity"] = 1  # its visibility is controlled by each case below
        if (p["opacity"] < .015 or (obj.row_index is not None and obj.row_index > index)
                or (obj.active_only and obj.row_index != index)):
            continue
        if board.motion.kind == "gate_step" and obj.id in ("signal.y","value.y","label.y","rule.caption"):
            # Each worked case has its own input-to-output propagation interval.
            # The caption's original poses are scene-wide; reveal it per case too.
            p["opacity"] *= max(0,min(1,(stage_progress-.60)/.08))
            if p["opacity"] < .015:
                continue
        signal = signals.get(obj.signal) if obj.signal else None
        position = position_on_path(obj.travel_path,p["travel"]) if obj.travel_path else (p["x"],p["y"])
        x,y = project(*position)
        scale = p["scale"]*zoom
        angle = math.radians(p["rotation"])
        co, si = math.cos(angle), math.sin(angle)
        pts = []
        for j,(px,py) in enumerate(obj.points):
            if obj.target:
                qx,qy = obj.target[j]
                px,py = px+(qx-px)*p["morph"],py+(qy-py)*p["morph"]
            px, py = px*p["stretch_x"], py*p["stretch_y"]
            pts.append((x+scale*(px*co-py*si),y+scale*(px*si+py*co)))
        if obj.shape == "path":
            pts = partial_path(pts,p["reveal"],obj.closed)
            if len(pts) < 2:
                continue
        color = ((HIGH if signal else LOW) if obj.signal and not obj.value_text else
                 mix_color(obj.stroke, obj.alternate_stroke, p["tint"]))
        if board.motion.kind == "gate_step" and obj.id in ("wire.a","wire.b","wire.y"):
            threshold = .60 if obj.id == "wire.y" else .12
            if stage_progress < threshold:
                color = LOW
        if obj.row_index is not None and obj.row_index == index:
            color = HIGH
        item = {"id":obj.id,"shape":obj.shape,"x":x,"y":y,"scale":scale,"points":pts,
                "closed":obj.closed and p["reveal"] >= .999,"opacity":p["opacity"]*fade,
                "stroke":color,"fill":mix_color(obj.fill, obj.alternate_fill, p["tint"]),"width":obj.stroke_width*scale,
                "glow":obj.glow,
                "radius":obj.radius*scale,"font_size":obj.font_size*scale,
                "text":obj.state_labels[index] if obj.state_labels else str(signal) if obj.value_text else obj.text,
                "signal":signal,"role":obj.signal,
                "active":obj.row_index == index if obj.row_index is not None else False}
        result.append(item)
        if (obj.shape == "path" and obj.signal and signal and not obj.closed and len(pts)>1
                and (board.motion.kind != "gate_step" or stage_progress >= (.60 if obj.id == "wire.y" else .12))):
            if obj.pulse_stage is not None:
                if p["reveal"] < .999:
                    continue
                event_start = next(start for start, _ in reversed(events) if start <= frame)
                cycle = obj.pulse_count*.55+.5
                phase = (((frame-event_start)/30) % cycle)/.55-obj.pulse_stage
            else:
                stage = (2 if obj.id.startswith("net.term") else 1 if obj.id.endswith(".out") else
                         3 if obj.id == "wire.y" else 0)
                phase = ((frame/30/2.2) % 1)*4-stage
            if not 0 < phase < 1:
                continue
            sx,sy = position_on_path(pts,phase)
            result.append({"id":obj.id+".pulse","shape":"circle","x":sx,"y":sy,"scale":scale,
                "points":[],"closed":False,"opacity":p["opacity"]*fade*math.sin(math.pi*phase),
                "stroke":HIGH,"fill":"#d5fff3","width":1,"radius":5*scale,
                "font_size":0,"text":"","signal":None,"active":False})
    if board.connections:
        visible = {o["id"]: o for o in result}
        tracks = {o.id: o for o in board.objects}
        for binding in board.connections:
            wire = visible.get(binding.track_id)
            a, b = visible.get(binding.source_id), visible.get(binding.target_id)
            if not wire:
                continue
            if not a or not b:
                wire["opacity"] = 0
                continue
            start = boundary_point(a, (b["x"], b["y"]))
            end = boundary_point(b, (a["x"], a["y"]))
            reveal = interpolate(tracks[binding.track_id].poses, u, ("reveal",))["reveal"]
            wire["points"] = partial_path([start, end], reveal)
            if binding.directed and reveal >= .999:
                dx, dy = end[0]-start[0], end[1]-start[1]
                angle = math.atan2(dy, dx)
                head = lambda t: (end[0]-12*math.cos(t), end[1]-12*math.sin(t))
                wire["points"].extend([head(angle-.5), end, head(angle+.5)])
    return result


def storyboard_events(board, frames, cues):
    """Resolve authored logical state changes against the available speech cues."""
    from .motion import event_schedule
    from .gate_animation import cue_frame
    from .common import ExperimentError
    if not board.state_cues:
        return event_schedule(board.motion,frames,cues)
    starts = [cue_frame(cues,c.phrase) for c in board.state_cues]
    if (any(s is None or not 0 <= s < frames for s in starts)
            or any(a >= b for a,b in zip(starts,starts[1:]))):
        raise ExperimentError("Narration state anchors are unavailable or ambiguous")
    return [(0 if i == 0 else start,c.row) for i,(start,c) in enumerate(zip(starts,board.state_cues))]


def cue_anchors(board, frames, cues):
    from .gate_animation import cue_frame
    resolved = [(a.at, cue_frame(cues,a.phrase)) for a in board.anchors]
    if any(f is None or not 0 < f < frames-1 for _,f in resolved):
        return []
    values = [(a,f/(frames-1)) for a,f in resolved]
    return values if all(b<d for (_,b),(_,d) in zip(values,values[1:])) else []
