"""Check decoded signal rings against independent Boolean rules (not a full visual review)."""
import argparse
import json
import math
import statistics
import subprocess
from pathlib import Path

from PIL import Image


def expected(gate, index, role):
    if gate == "not":
        a, b = index, 0
    else:
        a, b = divmod(index, 2)
    values = {"and": a & b, "or": a | b, "nand": 1 ^ (a & b),
              "nor": 1 ^ (a | b), "xor": a ^ b, "xnor": 1 ^ a ^ b, "not": 1 ^ a}
    terms = ((1-a) & b, a & (1-b)) if gate == "xor" else ((1-a) & (1-b), a & b)
    return {"A": a, "B": b, "Y": values[gate], "notA": 1-a, "notB": 1-b,
            "term1": terms[0], "term2": terms[1]}[role]


def ring_state(image, check):
    # Decode at logical canvas size. Sample the outline away from the central numeral.
    r = check["radius"] - check["stroke"]/2
    samples = []
    for angle in (45, 135, 225, 315):
        t = math.radians(angle)
        x, y = round(check["x"]+r*math.cos(t)), round(check["y"]+r*math.sin(t))
        if 2 <= x < image.width-2 and 2 <= y < image.height-2:
            for dx,dy in ((0,0),(1,0),(-1,0),(0,1),(0,-1)):
                red,green,_ = image.getpixel((x+dx,y+dy))
                samples.append(green-red)
    if not samples:
        raise ValueError("Signal outside frame")
    return int(statistics.median(samples) > 70)


def verify(report, video, gate):
    report = report.get("generation", report)
    checks, offset = {}, 0
    for scene in report["quality"]["audiovisual"]:
        if scene["fps"] != 30:
            raise ValueError("Expected 30 fps")
        for check in scene.get("decoded_frame_checks", []):
            checks.setdefault(offset+check["frame"], []).append(check)
        offset += scene["frames"]
    if not checks:
        raise ValueError("No decoded-frame checks in report")
    indices = sorted(checks)
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    command = ["ffmpeg","-v","error","-i",str(video),"-vf",f"select={select},scale=960:540",
               "-fps_mode","passthrough","-f","rawvideo","-pix_fmt","rgb24","-"]
    failures, count = [], 0
    with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
        for index in indices:
            data = proc.stdout.read(960*540*3)
            if len(data) != 960*540*3:
                raise ValueError("Decoded frames missing")
            image = Image.frombytes("RGB",(960,540),data)
            for check in checks[index]:
                truth = expected(gate,check["state_index"],check["role"])
                observed = ring_state(image,check)
                count += 1
                if check["value"] != truth or observed != truth:
                    failures.append({"frame":index,"role":check["role"],"expected":truth,
                                     "declared":check["value"],"decoded":observed})
        if proc.wait(timeout=30):
            raise ValueError("Video decoding failed")
    return {"frames_sampled":len(indices),"signal_checks":count,"failures":failures}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report",type=Path)
    parser.add_argument("video",type=Path)
    parser.add_argument("--gate",choices=("and","or","nand","nor","xor","xnor","not"),required=True)
    args = parser.parse_args()
    result = verify(json.loads(args.report.read_text()),args.video,args.gate)
    print(json.dumps(result,indent=2))
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
