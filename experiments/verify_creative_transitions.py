"""Decode sampled frames around authored state changes and check signal rings.

This checks visible signal colors, not speech, visual quality, or every pixel.
"""
import argparse
import json
import subprocess
from uuid import UUID

from PIL import Image

from backend.app.engines.cinematic_state import evaluate
from backend.app.intelligence.creative_contract import compile_scene
from experiments.creative_luna_director import ROOT, load
from experiments.verify_cinematic_video import expected, ring_state


def verify(source_job, render_job):
    _,saved,_ = load(source_job)
    job = str(UUID(render_job))
    report = json.loads((ROOT/(job+".json")).read_text())["generation"]["quality"]
    video = ROOT/"videos"/job/"video.mp4"
    checks, offset = {}, 0
    for scene, av, validation in zip(saved.direction.scenes,report["audiovisual"],
                                      report["domain_checks"],strict=True):
        board = compile_scene(scene,scene.concept_ids,[])
        events = [(e["frame"],e["state_index"]) for e in av["motion_events"]]
        frames = av["frames"]
        anchors = validation.get("cue_anchors",())
        samples = {max(0,min(frames-1,start+delta)) for start,_ in events
                   for delta in (-5,-1,1,5,12)}
        samples.update(round(frames*f) for f in (.35,.65,.85))
        for frame in sorted(samples):
            for obj in evaluate(board,frame,frames,events,anchors):
                if obj.get("role") and obj["shape"] == "circle" and obj["opacity"] > .95:
                    checks.setdefault(offset+frame,[]).append({
                        "role":obj["role"],"value":obj["signal"],
                        "expected":expected("xor",next(row for start,row in reversed(events) if start <= frame),
                                            obj["role"]),
                        "x":obj["x"],"y":obj["y"],"radius":obj["radius"],"stroke":obj["width"]})
        offset += frames
    if not checks:
        raise ValueError("No visible signal samples")
    indices = sorted(checks)
    selection = "+".join(f"eq(n\\,{n})" for n in indices)
    cmd = ["ffmpeg","-v","error","-i",str(video),"-vf",f"select={selection},scale=960:540",
           "-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgb24","-"]
    failures, count = [], 0
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
        for frame in indices:
            data = proc.stdout.read(960*540*3)
            if len(data) != 960*540*3:
                raise ValueError("Decoded frame missing")
            image = Image.frombytes("RGB",(960,540),data)
            for check in checks[frame]:
                count += 1
                observed = ring_state(image,check)
                if check["value"] != check["expected"] or observed != check["expected"]:
                    failures.append({"frame":frame,"role":check["role"],"expected":check["expected"],
                                     "decoded":observed})
        if proc.wait(timeout=30):
            raise ValueError("Video decoding failed")
    return {"frames_sampled":len(indices),"signal_checks":count,"failures":failures}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-job",required=True)
    parser.add_argument("--job",required=True)
    args = parser.parse_args()
    result = verify(args.source_job,args.job)
    print(json.dumps(result,indent=2))
    if result["failures"]:
        raise SystemExit(1)
