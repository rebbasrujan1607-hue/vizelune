"""Make a local, timestamped comparison of corresponding teaching moments."""
import argparse
import io
import json
import subprocess
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageDraw, ImageFont

from experiments.creative_luna_director import ROOT

BASE = Path("storage/cinematic_review")
BASELINE = BASE / "a9e01c9c-06bc-41e9-a198-2928dc26f722.json"
LUNA = BASE / "luna/e17b322b-871a-474a-9035-43ae555e2683.json"


def scene_time(scenes, index, fraction):
    return sum(s["frames"]/s["fps"] for s in scenes[:index]) + (
        scenes[index]["frames"]/scenes[index]["fps"])*fraction


def frame(video, at):
    raw = subprocess.run(["ffmpeg","-v","error","-ss",str(at),"-i",str(video),
                          "-frames:v","1","-f","image2pipe","-vcodec","png","-"],
                         check=True,capture_output=True,timeout=30).stdout
    with Image.open(io.BytesIO(raw)) as img:
        return img.convert("RGB")


def run(job):
    job = str(UUID(job))
    reports = [BASELINE,LUNA,ROOT/(job+".json")]
    videos = [BASE/"videos"/BASELINE.stem/"video.mp4",
              BASE/"luna/videos"/LUNA.stem/"video.mp4",ROOT/"videos"/job/"video.mp4"]
    scenes = []
    for report in reports:
        data = json.loads(report.read_text())
        scenes.append(data.get("generation",data)["quality"]["audiovisual"])
    # Source-equivalent moments, not equal timestamps. Sample completed visual states.
    mapping = [(1,1,0,.85),(3,3,1,.92),(4,4,2,.90),(7,7,3,.88),(9,9,4,.88)]
    sheet = Image.new("RGB",(1440,len(mapping)*300),"#10182b")
    draw, font = ImageDraw.Draw(sheet), ImageFont.load_default()
    for row,indices in enumerate(mapping):
        for col,index in enumerate(indices[:3]):
            at = scene_time(scenes[col],index,indices[3])
            img = frame(videos[col],at).resize((480,270))
            x,y = col*480,row*300
            sheet.paste(img,(x,y))
            label = ("Cinematic","Previous Luna","Creative Luna")[col]
            draw.text((x+8,y+278),f"{label} / {at:.2f}s",fill="white",font=font)
    sheet.save(ROOT/"comparison.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--job",required=True)
    run(parser.parse_args().job)
