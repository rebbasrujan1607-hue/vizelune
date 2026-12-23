"""Experimental narrated lessons from explicit bounded operations and semantic plans.

Only fixed local tools are invoked. Source and model text are never executed.
"""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
import wave
from PIL import Image, ImageDraw, ImageFont

from .lesson_inputs import LESSONS, lesson_instructions, introduction
from .operations import compile_operation
from .semantic import SemanticPlan, compile_plan, checks
from .trace import replay

W, H, FPS, RATE = 1280, 720, 15, 24000
BG, PANEL, INK, MUTED = (14, 23, 39), (27, 40, 60), (238, 244, 255), (161, 181, 207)
ACTIVE, INACTIVE, SORTED, CONSUMED, POINTER, FOUND = (50, 204, 179), (65, 78, 101), (92, 147, 239), (139, 115, 203), (246, 185, 76), (76, 222, 145)
IDENTITY = [(94,170,245),(210,135,232),(241,161,83),(95,205,181),(220,111,151),(147,158,255),(225,199,94),(117,205,225)]


def font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def code_font(size):
    for path in ("/System/Library/Fonts/Menlo.ttc", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return font(size)


def wrap(draw, text, face, width):
    lines, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=face) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + ([line] if line else [])


def clean_speech(text):
    # Prevent speech synthesizer control sequences; pass text on stdin, never as a command.
    text = text.replace("→", " to ").replace("+", " plus ").replace("*", " times ").replace("=", " equals ")
    if len(text) > 4000:
        raise ValueError("Narration exceeds the bounded speech limit")
    return re.sub(r"[^a-zA-Z0-9 .,;:!?'-]", " ", text).strip()


def frame(trace, state, title, objective, concise=False, conclusion=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    title_font, body, small, code = font(30), font(21), font(17), code_font(17)
    d.text((48, 24), title, font=title_font, fill=INK)
    for i, line in enumerate(wrap(d, objective, small, 900)[:2]):
        d.text((48, 64+i*19), line, font=small, fill=MUTED)
    if state["target"] is not None:
        d.rounded_rectangle((1000, 22, 1232, 82), 12, fill=PANEL, outline=POINTER)
        d.text((1018, 40), f"Target value: {state['target']}", font=body, fill=POINTER)
    n = len(state["ids"])
    width = min(145, 1160 // n)
    left = (W - width*n)//2
    identity = {e.id: IDENTITY[i] for i,e in enumerate(trace.elements)}
    for i,(id_,value) in enumerate(zip(state["ids"],state["values"])):
        x = left+i*width
        d.rounded_rectangle((x+3, 112, x+width-4, 218), 10, fill=PANEL,
                            outline=FOUND if state["found"] == i else MUTED, width=3)
        d.rectangle((x+12, 120, x+24, 132), fill=identity[id_])
        d.text((x+width/2, 166), str(value) if id_ in state["defined_ids"] else "—", font=title_font,
               fill=INK if id_ in state["defined_ids"] else MUTED, anchor="mm")
        d.text((x+width/2, 199), f"index {i}", font=small, fill=MUTED, anchor="mm")
        lo,hi = state["active"]
        color = ACTIVE if lo <= i < hi else (SORTED if state["inactive_state"] == "sorted" and i < lo
                 else CONSUMED if state["inactive_state"] == "consumed" and i < lo else INACTIVE)
        d.rectangle((x+5, 225, x+width-5, 235), fill=color)
        if state["op"] == "compare" and i in state["indices"]:
            d.rectangle((x+5, 239, x+width-5, 246), fill=POINTER)
    for j,(name,pos) in enumerate(sorted(state["pointers"].items())):
        y = 252+j*28
        x = min(1210, left+pos*width+width//2)
        d.text((x,y+18), name + (" (end)" if pos == n else ""), font=small, fill=POINTER, anchor="mt")
        if pos < n:
            d.polygon(((x-7,y+4),(x+7,y+4),(x,y+15)), fill=POINTER)
    d.text((48, 342), "Active", font=small, fill=ACTIVE)
    d.text((160, 342), state["inactive_state"].title(), font=small,
           fill={"sorted": SORTED, "consumed": CONSUMED, "inactive": INACTIVE}[state["inactive_state"]])
    d.text((340, 342), "Compared", font=small, fill=POINTER)
    d.text((510, 342), "Found", font=small, fill=FOUND)
    d.rounded_rectangle((32, 380, 628, 687), 14, fill=PANEL)
    d.rounded_rectangle((644, 380, 1248, 687), 14, fill=PANEL)
    d.text((52, 395), "Source reference  /  display only", font=small, fill=MUTED)
    for i,line in enumerate(trace.source_lines):
        y = 425+i*27
        if i == state["line"]:
            d.rounded_rectangle((48,y-2,614,y+24), 4, fill=(48,60,88))
            d.rectangle((50,y+2,53,y+20), fill=POINTER)
        d.text((58,y), f"{i+1:2}  {line}", font=code, fill=INK if i == state["line"] else MUTED)
    label = ("Result" if conclusion else "State decision") if concise else "Why this step?"
    d.text((668, 395), label, font=body, fill=FOUND if conclusion else ACTIVE)
    reason = conclusion or state["reason"]
    reason_font = font(25) if concise else body
    for i,line in enumerate(wrap(d,reason,reason_font,545)[:5]):
        d.text((668, 433+i*(30 if concise else 27)), line, font=reason_font, fill=INK)
    if concise:
        counts = state["counts"]
        d.text((668, 610), "  ·  ".join(f"{k}: {v}" for k,v in sorted(counts.items()))[:48],
               font=small, fill=MUTED)
    d.text((668, 650 if concise else 638), "State checked against the typed trace", font=small, fill=MUTED)
    return im


def speech(text, directory, number):
    parts = []
    for i, chunk in enumerate(textwrap.wrap(clean_speech(text), width=450, break_long_words=True)):
        aiff = directory / f"speech_{number:03}_{i:02}.aiff"
        subprocess.run(["/usr/bin/say", "-o", str(aiff)], input=chunk.encode(),
                       check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(aiff), "-f", "s16le",
            "-ar", str(RATE), "-ac", "1", "pipe:1"], check=True, capture_output=True, timeout=30).stdout
        samples = array("h", raw)
        if not samples or max(map(abs, samples)) < 32:
            raise ValueError("Local speech synthesis returned silent audio")
        parts.append(raw)
    return (b"\0" * (RATE//10*2)).join(parts)


def validate_video(path, trace, states, offsets):
    # Decode one frame at every event boundary. Marker checks do not verify teaching quality.
    select = "+".join(f"eq(n\\,{n})" for n in offsets)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "select=" + select,
        "-fps_mode", "vfr", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    count = 0
    try:
        for state in states:
            raw = proc.stdout.read(W*H*3)
            if len(raw) != W*H*3:
                raise ValueError("Missing decoded event frame")
            image = Image.frombytes("RGB", (W,H), raw)
            n = len(state["ids"]); width = min(145,1160//n); left = (W-width*n)//2
            identity = {e.id: IDENTITY[i] for i,e in enumerate(trace.elements)}
            for i,id_ in enumerate(state["ids"]):
                expected = identity[id_]; actual = image.getpixel((left+i*width+17,126))
                if sum((a-b)**2 for a,b in zip(actual,expected)) > 45**2:
                    raise ValueError("Decoded identity differs")
                count += 1
                lo,hi=state["active"]
                expected = ACTIVE if lo <= i < hi else (SORTED if state["inactive_state"] == "sorted" and i < lo
                    else CONSUMED if state["inactive_state"] == "consumed" and i < lo else INACTIVE)
                actual=image.getpixel((left+i*width+10,230))
                if sum((a-b)**2 for a,b in zip(actual,expected)) > 45**2:
                    raise ValueError("Decoded active range differs")
                count += 1
            marker = image.getpixel((51, 425 + state["line"]*27 + 10))
            if sum((a-b)**2 for a,b in zip(marker,POINTER)) > 45**2:
                raise ValueError("Decoded source highlight differs")
            count += 1
            for i in state["indices"] if state["op"] == "compare" else []:
                actual = image.getpixel((left+i*width+width//2,242))
                if sum((a-b)**2 for a,b in zip(actual,POINTER)) > 65**2:
                    raise ValueError("Decoded comparison marker differs")
                count += 1
            for j,(_,pos) in enumerate(sorted(state["pointers"].items())):
                if pos < n:
                    actual = image.getpixel((left+pos*width+width//2,259+j*28))
                    if sum((a-b)**2 for a,b in zip(actual,POINTER)) > 85**2:
                        raise ValueError("Decoded pointer differs")
                    count += 1
            if state["found"] is not None:
                actual = image.getpixel((left+state["found"]*width+width//2,113))
                if sum((a-b)**2 for a,b in zip(actual,FOUND)) > 85**2:
                    raise ValueError("Decoded found marker differs")
                count += 1
        if proc.stdout.read(1) or proc.wait(timeout=30):
            raise ValueError("Unexpected decoded frames")
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait()
        proc.stdout.close(); proc.stderr.close()
    return {"states_checked": len(states), "pixel_checks": count,
            "scope": "identity, active range, source highlight, pointer, comparison and found markers"}


def generate(lesson, record, output, concise=False):
    from scripts.veim_fetch_model import MIN_FREE
    if shutil.disk_usage(output.parent).free < MIN_FREE + 128 * 1024**2:
        raise ValueError("12 GiB free storage floor plus render reserve required")
    if record["id"] != lesson["id"]:
        raise ValueError("A matching local semantic result is required")
    if not record.get("valid"):
        raise ValueError(record.get("error", "Local semantic validation failed"))
    plan = SemanticPlan.model_validate(record["plan"])
    blueprint = compile_plan(lesson["source"], plan, lesson_instructions(lesson))
    if blueprint.unresolved or not blueprint.objectives:
        raise ValueError("Unresolved educational requirements prevent rendering")
    if not any(d.method == "sequence" and d.visual == "sequence" for d in plan.pedagogy):
        raise ValueError("The requested state sequence is not present in the semantic plan")
    trace = compile_operation(lesson["operation"])
    states = replay(trace)
    # Only the explicitly prepared operation and screen content are available here.
    available = {"screen_content", "code_analysis", "code_trace", "animation_specification"}
    if concise and lesson["operation"].kind in ("additive_sequence", "multiplicative_sequence"):
        # The bounded operation above computes and validates these arithmetic states.
        available.add("math_calculation")
    required = set(blueprint.requested_capabilities) | {c for o in blueprint.objectives for c in o.required_capabilities}
    if required - available:
        raise ValueError("Unprepared capability: " + ", ".join(sorted(required-available)))
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    title = trace.title
    intro = introduction(plan)
    narration = [intro + " " + states[0]["reason"]] + [s["reason"] for s in states[1:]]
    if concise:
        # Keep meaningful decisions audible; pointer/range bookkeeping remains visual.
        for i, state in enumerate(states[1:], 1):
            if state["op"] in ("move", "range", "highlight"):
                narration[i] = ""
    # A conclusion is derived from checked final state, not model-generated code.
    final = states[-1]
    conclusion = ("The matching position is " + str(final["found"]) + "." if final["found"] is not None
                  else "The target was not found." if trace.target is not None
                  else "The final values are " + ", ".join(map(str, final["values"])) + ".")
    narration[-1] = (narration[-1] + " " + conclusion).strip()
    offsets, frames = [], 0
    with tempfile.TemporaryDirectory(prefix="veim-lesson-") as tmp:
        tmp = Path(tmp)
        with wave.open(str(tmp/"audio.wav"), "wb") as wav:
            wav.setparams((1,2,RATE,0,"NONE","not compressed"))
            for i,(state,words) in enumerate(zip(states,narration)):
                offsets.append(frames)
                raw = speech(words, tmp, i) if words else b""
                samples = len(raw)//2
                duration = max(1, math.ceil((samples/RATE + .35)*FPS))
                padding = duration*(RATE//FPS)*2-len(raw)
                wav.writeframes(raw + b"\0"*padding)
                frame(trace,state,title,plan.understanding.concepts[plan.pedagogy[0].concept],
                      concise=concise, conclusion=conclusion if concise and i == len(states)-1 else None
                      ).save(tmp/f"frame_{i:03}.png")
                frames += duration
        concat = []
        for i,start in enumerate(offsets):
            end = offsets[i+1] if i+1 < len(offsets) else frames
            concat += [f"file 'frame_{i:03}.png'", f"option framerate {FPS}", f"duration {(end-start)/FPS:.9f}"]
        concat += [f"file 'frame_{len(states)-1:03}.png'", f"option framerate {FPS}"]
        (tmp/"frames.txt").write_text("\n".join(concat)+"\n")
        subprocess.run(["ffmpeg","-v","error","-f","concat","-safe","0","-i",str(tmp/"frames.txt"),
            "-i",str(tmp/"audio.wav"),"-vf",f"fps={FPS}","-frames:v",str(frames),"-c:v","libx264",
            "-threads","2","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart",
            "-n",str(tmp/"out.mp4")],check=True,timeout=300)
        import os
        os.link(tmp/"out.mp4", output)
    try:
        checked = validate_video(output, trace, states, offsets)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    return {"id": lesson["id"], "frames": frames, "fps": FPS, "seconds": frames/FPS,
            "sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "validation": checked,
            "semantic_plan": plan.model_dump(), "semantic_checks": checks(plan, blueprint),
            "objective_evidence": [o.model_dump() for o in blueprint.objectives],
            "objective_coverage": [{"objective":o.id, "method":o.method,
                "sequence_state_evidence":bool(o.method == "sequence" and o.visualization == "sequence"),
                "event_boundaries_checked":len(states) if o.method == "sequence" and o.visualization == "sequence" else 0,
                "semantic_outcome_verified":False} for o in blueprint.objectives],
            "narration": narration, "trace": trace.model_dump(), "offset_frames": offsets}


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path,required=True); p.add_argument("--output-dir",type=Path,required=True)
    a=p.parse_args()
    records=[json.loads(line) for line in a.run.read_text().splitlines()]
    if [r["id"] for r in records] != [r["id"] for r in LESSONS]:
        raise ValueError("Incomplete lesson generation")
    a.output_dir.mkdir(parents=True,exist_ok=True)
    report={}
    for lesson,record in zip(LESSONS,records):
        try:
            report[lesson["id"]]=generate(lesson,record,a.output_dir/(lesson["id"]+".mp4"))
        except ValueError as exc:
            report[lesson["id"]]={"unresolved": str(exc)}
    (a.output_dir/"report.json").write_text(json.dumps(report,indent=2)+"\n")
