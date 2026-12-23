"""Authored engineering controls, never evidence of model planning."""
import argparse
import json
import math
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

from backend.app.engines.cinematic_render import render_cinematic, universal_preview
from backend.app.engines.common import Context
from backend.app.engines.media import probe
from backend.app.intelligence.cinematic import CameraPose
from backend.app.intelligence.universal_visual import UniversalScene, VisualAction, VisualObject, compile_visual
from .controlled_visual import sources


def line(name, points, shape="path", tone="accent"):
    xs, ys = zip(*points)
    x, y = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
    w, h = max(2, max(xs)-min(xs)), max(2, max(ys)-min(ys))
    return VisualObject(id=name, shape=shape, x=x, y=y, width=w, height=h, tone=tone,
        points=[(max(-1,min(1,2*(a-x)/w)), max(-1,min(1,2*(b-y)/h))) for a,b in points])


def label(name, text, x, y, tone="primary", size=24):
    return VisualObject(id=name, shape="text", text=text, x=x, y=y, font_size=size, tone=tone, layer=6)


def action(target, kind, start, end, **kw):
    return VisualAction(target=target, kind=kind, start=start, end=end, **kw)


def control(name, narration):
    if name == "opportunity-cost":
        objects = [label("title", "One afternoon, two choices", 480, 45, size=30),
            VisualObject(id="choice", shape="circle", x=205, y=240, width=70, height=70, tone="accent"),
            label("choice_label", "Choice", 205, 300),
            line("study_path", [(245,225),(390,150),(520,150)], "arrow"),
            line("work_path", [(245,255),(390,330),(520,330)], "arrow", "muted"),
            label("study", "Studying", 625, 150, "accent", 30),
            label("work", "Working for pay", 625, 330, "muted", 28),
            label("cost", "Pay forgone", 800, 330, "warm", 23),
            line("cost_link", [(710,330),(737,330)], "arrow", "warm"),
            label("meaning", "Value of the best alternative", 480, 415, "warm", 24)]
        actions = [action("study_path", "reveal", .05,.25), action("work_path", "reveal", .05,.25),
            action("study", "highlight", .28,.46), action("cost_link", "reveal", .55,.72),
            action("cost", "highlight", .72,.93)]
    elif name == "surface-tension":
        objects = [label("title", "A needle at the water surface", 480, 45, size=30),
            line("water_surface", [(95,275),(290,275),(365,278),(410,294),(450,309),
                 (510,309),(550,294),(595,278),(670,275),(865,275)], tone="accent"),
            VisualObject(id="needle", shape="circle", x=480, y=274, width=70, height=70,
                         tone="primary", filled=True, layer=4),
            line("left_force", [(415,294),(365,215)], "arrow", "warm"),
            line("right_force", [(545,294),(595,215)], "arrow", "warm"),
            line("weight", [(480,315),(480,385)], "arrow", "primary"),
            label("surface_label", "Water surface", 190, 320, "accent"),
            label("force_label", "Surface force", 480, 155, "warm"),
            label("weight_label", "Weight", 570, 382),
            label("scope", "Conceptual cross-section", 480, 435, "muted", 18),
            *[VisualObject(id=f"molecule_{i}", shape="circle", x=x, y=120, width=18, height=18,
                tone="accent", filled=True) for i, x in enumerate((160, 230, 300))],
            line("attract_left", [(178,120),(211,120)], "arrow", "warm"),
            line("attract_right", [(282,120),(249,120)], "arrow", "warm"),
            label("attract_label", "Attraction", 230, 170, "warm", 22),
            label("area_label", "Surface resists expansion", 750, 120, "primary", 20),
            line("inward_left", [(655,155),(718,155)], "arrow", "accent"),
            line("inward_right", [(845,155),(782,155)], "arrow", "accent")]
        actions = [action("water_surface", "reveal", .03,.32), action("needle", "create", .15,.4),
            action("left_force", "reveal", .42,.67), action("right_force", "reveal", .42,.67),
            action("weight", "reveal", .55,.78), action("needle", "highlight", .8,.98),
            action("attract_left", "reveal", .06,.22), action("attract_right", "reveal", .06,.22),
            action("inward_left", "reveal", .23,.4), action("inward_right", "reveal", .23,.4)]
    else:
        raise ValueError("Unknown control")
    return UniversalScene(objects=objects, actions=actions, camera=[CameraPose(at=0,x=480,y=240)],
                          anchors=[])


def render(name, source, root):
    started = time.monotonic()
    narration = " ".join(p.strip() for p in source.split("\n\n")[1:] if p.strip())
    spec = control(name, narration)
    board = compile_visual(spec, narration, ["con_control"], ["obj_control"], "uv.control")
    board, preview = universal_preview(board)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    wav = root / (name + ".wav")
    from backend.app.orchestration.registry import MODEL
    env = {k:v for k,v in os.environ.items() if k != "OPENAI_API_KEY"}
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", VIZELUNE_ENABLE_LIVE_AI="0")
    subprocess.run([sys.executable, "-m", "backend.app.engines.voice_worker"], check=True, timeout=180,
        input=json.dumps({"text":narration, "model_dir":str(MODEL), "output":str(wav.resolve())}),
        text=True, capture_output=True, env=env)
    with wave.open(str(wav)) as f:
        frames = math.ceil(f.getnframes()/f.getframerate()*30)+15
    output = root / (name + ".mp4")
    _, validation = render_cinematic(Context(root, files={"audio":wav}), board,
        {"frames":frames,"fps":30,"cues":[]}, "audio", output)
    streams = probe(output)["streams"]
    media = [{k:s.get(k) for k in ("codec_type","codec_name","width","height","r_frame_rate","duration")} for s in streams]
    return {"kind":"manual_execution_control", "source":source, "narration":narration,
        "spec":spec.model_dump(mode="json"), "preview":preview, "validation":validation,
        "video":str(output.resolve()), "media":media, "seconds":round(time.monotonic()-started,3)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=Path("storage/controlled_visual/controls"))
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = [render(name, source, args.output) for name, _, _, source in sources()]
    (args.output / "controls.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps([{k:r[k] for k in ("kind","video","media","seconds")} for r in result]))


if __name__ == "__main__":
    main()
