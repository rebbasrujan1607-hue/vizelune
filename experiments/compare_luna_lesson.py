"""Compare corresponding decoded scenes from baseline and directed local videos."""
import argparse
import io
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def samples(report_path, video):
    report = json.loads(report_path.read_text())
    scenes = report.get("generation",report)["quality"]["audiovisual"]
    offset, result = 0, []
    for scene in scenes:
        duration = scene["frames"]/scene["fps"]
        kind = scene["motion_kind"]
        fraction = .85 if kind in ("gate_step","gate_table") else .50
        at = offset + duration*fraction
        raw = subprocess.run(["ffmpeg","-v","error","-ss",str(at),"-i",str(video),
            "-frames:v","1","-f","image2pipe","-vcodec","png","-"],
            capture_output=True,check=True,timeout=30).stdout
        with Image.open(io.BytesIO(raw)) as image:
            result.append((kind,at,image.convert("RGB").resize((640,360))))
        offset += duration
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("baseline_report",type=Path)
    p.add_argument("baseline_video",type=Path)
    p.add_argument("luna_report",type=Path)
    p.add_argument("luna_video",type=Path)
    p.add_argument("--output",required=True,type=Path)
    args = p.parse_args()
    a,b = samples(args.baseline_report,args.baseline_video),samples(args.luna_report,args.luna_video)
    if [x[0] for x in a] != [x[0] for x in b]:
        raise ValueError("Scene sequences differ")
    sheet = Image.new("RGB",(1280,len(a)*385),"#10182b")
    draw, font = ImageDraw.Draw(sheet), ImageFont.load_default()
    for row, pair in enumerate(zip(a,b)):
        for col,(kind,at,image) in enumerate(pair):
            x,y = col*640,row*385
            sheet.paste(image,(x,y))
            draw.text((x+8,y+365),f"{'Baseline' if col == 0 else 'Luna'} · {kind} · {at:.2f}s",
                      fill="white",font=font)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    sheet.save(args.output)


if __name__ == "__main__":
    main()
