"""Extract representative decoded frames for each narrated logical state."""
import argparse
import json
from uuid import UUID

from PIL import Image, ImageDraw, ImageFont

from experiments.compare_creative_direction import frame
from experiments.creative_luna_director import ROOT


def make_sheet(job):
    job = str(UUID(job))
    report = json.loads((ROOT/(job+".json")).read_text())["generation"]
    video = ROOT/"videos"/job/"video.mp4"
    samples, offset = [], 0
    for i, scene in enumerate(report["quality"]["audiovisual"]):
        events, frames, fps = scene["motion_events"],scene["frames"],scene["fps"]
        for j,event in enumerate(events):
            start = event["frame"]
            end = events[j+1]["frame"] if j+1 < len(events) else frames
            # Late enough for constructed objects to settle, before the next state.
            local = round(start+(end-start)*.82)
            at = (offset+min(frames-1,local))/fps
            samples.append((i+1,event["state_index"],at,frame(video,at).resize((480,270))))
        offset += frames
    sheet = Image.new("RGB",(1440,((len(samples)+2)//3)*300),"#10182b")
    draw, font = ImageDraw.Draw(sheet), ImageFont.load_default()
    for i,(scene,state,at,img) in enumerate(samples):
        x,y = (i%3)*480,(i//3)*300
        sheet.paste(img,(x,y))
        draw.text((x+8,y+278),f"Scene {scene} / state {state} / {at:.2f}s",fill="white",font=font)
    sheet.save(ROOT/"contact_sheet.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--job",required=True)
    make_sheet(parser.parse_args().job)
