"""Bounded E22 placement correction for authored visual primitives."""
import math
import re

from ..engines.cinematic_render import font
from .cinematic import blend
from .creative_contract import CreativeDirection, TeachingBeat


def bounds(node, x, y):
    s = node.scale
    if node.kind == "bit":
        return x-34*s,y-64*s,x+34*s,y+34*s
    if node.kind == "gate":
        return x-101*s,y-78*s,x+110*s,y+78*s
    if node.kind == "table":
        return x-80*s,y-110*s,x+80*s,y+110*s
    text = "Y = A′B + AB′" if node.kind == "formula" else node.label
    size = (40 if node.kind == "formula" else 30)*s
    box = font(size).getbbox(text,anchor="mm")
    return x+box[0]/2-3,y+box[1]/2-3,x+box[2]/2+3,y+box[3]/2+3


def issues(scene):
    """Sample visible object envelopes; wires intentionally connect objects."""
    found, penalty = set(), 0.0
    for t in (0.1, .2, .3, .4, .5, .6, .7, .8, 1):
        boxes = []
        for n in scene.nodes:
            if t < n.enter + (n.settle-n.enter)*.72:
                continue
            u = blend(0,1,(t-n.enter)/(n.settle-n.enter))
            x,y = n.from_x+(n.x-n.from_x)*u,n.from_y+(n.y-n.from_y)*u
            x0,y0,x1,y1 = bounds(n,x,y)
            z = scene.zoom
            box = (480+(x0-scene.camera_x)*z,240+(y0-scene.camera_y)*z,
                   480+(x1-scene.camera_x)*z,240+(y1-scene.camera_y)*z)
            a,b,c,d = box
            overflow = max(0,18-a)+max(0,12-b)+max(0,c-942)+max(0,d-450)
            if overflow:
                found.add("bounds:"+n.id)
                penalty += overflow
            for other,(e,f,g,h) in boxes:
                overlap = max(0,min(c,g)-max(a,e))*max(0,min(d,h)-max(b,f))
                area = min((c-a)*(d-b),(g-e)*(h-f))
                if area and overlap/area > .08:
                    found.add("overlap:"+other+":"+n.id)
                    penalty += 100*overlap/area
            boxes.append((n.id,box))
    return sorted(found),penalty


def correct(direction):
    """Try small translations only; retain identities, bindings and narration."""
    data = CreativeDirection.model_validate(direction).model_copy(deep=True)
    changes = []
    offsets = sorted(((dx,dy) for dx in range(-120,121,15) for dy in range(-120,121,15)
                      if 0 < math.hypot(dx,dy) <= 120),key=lambda p:math.hypot(*p))
    for i,scene in enumerate(data.scenes):
        if "circuit" in scene.topics:
            # Leave routing channels between the authored logic stages.
            slots = {"A":(75,170),"B":(75,300),"notA_gate":(245,90),
                     "notB_gate":(245,340),"and1_gate":(465,135),
                     "and2_gate":(465,285),"or_gate":(685,210),"Y":(865,210)}
            for n in scene.nodes:
                if n.binding in slots:
                    x,y = slots[n.binding]
                    n.x,n.y,n.from_x,n.from_y = x,y,x,y
                    n.scale = .78 if n.kind == "gate" else .9
            if any(n.kind == "formula" for n in scene.nodes):
                scene.nodes = [n for n in scene.nodes if not
                               (n.kind == "label" and n.label.lower() == "boolean rule")
                               or any(e.source == n.id or e.target == n.id for e in scene.edges)]
            if len(scene.beats) == 1 and scene.beats[0].row == 0:
                # Demonstrate which product term fires, then the case where
                # neither fires. All values come from the same verified table.
                examples = [
                    "Set A to zero and B to one. NOT flips A, so the first AND gives one. OR passes that one to Y.",
                    "Now set A to one and B to zero. NOT flips B, so the second AND gives one. Y stays one.",
                    "With both inputs one, both NOT outputs are zero. Neither AND passes a one, so Y is zero.",
                ]
                for row,script in enumerate(examples,1):
                    scene.beats.append(TeachingBeat(row=row,narration=script,cue=" ".join(script.split()[:4])))
                changes.append({"scene":i+1,"type":"demonstrate_circuit_branches"})
            changes.append({"scene":i+1,"type":"route_circuit_stages"})
        if "application" in scene.topics:
            # Bind the drawn gate directly to the comparison rather than showing
            # a second, disconnected copy of the same three signals.
            bits = {n.binding:n for n in scene.nodes if n.kind == "bit"}
            if {"A","B","Y","expected","observed","mismatch"} <= bits.keys():
                duplicates = {bits[k].id for k in ("expected","observed","mismatch")}
                if not any(e.source in duplicates or e.target in duplicates for e in scene.edges):
                    for old,new,x,y in (("A","expected",200,160),("B","observed",200,310),
                                        ("Y","mismatch",760,235)):
                        n = bits[old]
                        n.binding,n.x,n.y,n.from_x,n.from_y = new,x,y,x,y
                    scene.nodes = [n for n in scene.nodes if n.id not in duplicates and not
                        (n.kind == "label" and n.label.lower() in ("expected","observed","mismatch"))]
                    changes.append({"scene":i+1,"type":"bind_comparison_to_gate"})
            if [b.row for b in scene.beats] == [0,1]:
                scripts = [
                    "Imagine checking a sensor against a stored zero. When the sensor also reads zero, the mismatch flag stays off.",
                    "If the sensor reads one instead, the bits differ. The XOR output turns on, flagging the mismatch.",
                ]
                for beat,script in zip(scene.beats,scripts):
                    beat.narration = script
                    beat.cue = " ".join(script.split()[:4])
                changes.append({"scene":i+1,"type":"concrete_comparison_example"})
        for _ in range(3):
            bad,score = issues(scene)
            if not bad:
                break
            changed = False
            involved = {part for issue in bad for part in issue.split(":")[1:]}
            for n in scene.nodes:
                if n.id not in involved:
                    continue
                original = n.model_copy()
                best, best_score = None, score
                for dx,dy in offsets:
                    vals = {"x":original.x+dx,"y":original.y+dy,"from_x":original.from_x+dx,
                            "from_y":original.from_y+dy}
                    if any(not 45 <= vals[k] <= 915 for k in ("x","from_x")) or any(
                            not 45 <= vals[k] <= 410 for k in ("y","from_y")):
                        continue
                    for k,v in vals.items():
                        setattr(n,k,v)
                    _,candidate = issues(scene)
                    candidate += math.hypot(dx,dy)*.03
                    if candidate < best_score:
                        best, best_score = vals,candidate
                for k in ("x","y","from_x","from_y"):
                    setattr(n,k,(best or original.model_dump())[k])
                if best:
                    changes.append({"scene":i+1,"node":n.id,"from":[original.x,original.y],
                                    "to":[n.x,n.y]})
                    changed = True
            if not changed:
                break
    return data,changes


def stage_flat_choreography(direction):
    """Add bounded motion when every object was authored with the same fade."""
    data = CreativeDirection.model_validate(direction).model_copy(deep=True)
    changes = []
    for i,scene in enumerate(data.scenes):
        words = {"00":"zero zero","01":"zero one","10":"one zero","11":"one one","0":"zero","1":"one"}
        def spoken(text):
            return re.sub(r"(?<!\w)(00|01|10|11|0|1)(?!\w)",lambda m:words[m.group()],text)
        for beat in scene.beats:
            narration, cue = spoken(beat.narration), spoken(beat.cue)
            if narration != beat.narration:
                beat.narration, beat.cue = narration, cue
                changes.append({"scene":i+1,"type":"spoken_binary_digits"})
        timing = {(n.enter,n.settle) for n in scene.nodes}
        if len(timing) != 1 or any(abs(n.x-n.from_x)+abs(n.y-n.from_y) > 1 for n in scene.nodes):
            continue
        by_id = {n.id:n for n in scene.nodes}
        depth = {n.id:0 for n in scene.nodes}
        # Reject cycles instead of creating an ambiguous signal sequence.
        for _ in range(len(by_id)):
            changed = False
            for e in scene.edges:
                if depth[e.target] < depth[e.source]+1:
                    depth[e.target] = depth[e.source]+1
                    changed = True
            if not changed:
                break
        else:
            raise ValueError("Creative connections contain a cycle")
        for n in scene.nodes:
            if n.kind == "table" and n.scale > 1.45:
                changes.append({"scene":i+1,"type":"fit_table","node":n.id,"from":n.scale,"to":1.45})
                n.scale = 1.45
            if n.kind in ("formula","label","table"):
                enter,settle = ((.66,.77) if n.kind == "formula" else (.01,.14))
            else:
                level = depth[n.id]
                if set(scene.topics) & {"definition","changes","application"} and "circuit" not in scene.topics:
                    # Finish the introductory build before the next narrated state.
                    enter,settle = .005+level*.018, .055+level*.018
                else:
                    enter,settle = .02+level*.13, min(.78,.16+level*.13)
            n.enter,n.settle = enter,settle
            n.from_x = max(45,n.x-30) if n.kind in ("bit","gate") else n.x
            n.from_y = min(410,n.y+12) if n.kind in ("label","formula","table") else n.y
        for e in scene.edges:
            start = max(by_id[e.source].settle,by_id[e.target].settle)+.01
            brief = bool(set(scene.topics) & {"definition","changes","application"}) and "circuit" not in scene.topics
            e.start,e.finish = start,min(.95,start+(.035 if brief else .11))
        changes.append({"scene":i+1,"type":"topology_staging"})
        if "circuit" in scene.topics:
            last = scene.beats[-1]
            extra = " A prime means NOT: it flips the bit."
            if "not" not in last.narration.lower() and len(last.narration+extra) <= 180:
                last.narration += extra
                changes.append({"scene":i+1,"type":"clarify_not_narration"})
    return data,changes
