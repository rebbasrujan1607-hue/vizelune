"""Render local storyboard previews without inference or audio synthesis."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from backend.app.engines.cinematic_render import render_frame
from backend.app.engines.cinematic_state import storyboard_events
from backend.app.intelligence.creative_contract import compile_scene
from experiments.creative_luna_director import ROOT, load


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source-job",required=True)
    args = p.parse_args()
    _,saved,_ = load(args.source_job)
    sheet = Image.new("RGB",(1440,len(saved.direction.scenes)*300),"#10182b")
    draw = ImageDraw.Draw(sheet)
    for i,scene in enumerate(saved.direction.scenes):
        board = compile_scene(scene,scene.concept_ids,[])
        frames = 240
        cues = [{"start":round(j*frames/len(scene.beats)),"end":round((j+1)*frames/len(scene.beats)),
                 "text":b.narration} for j,b in enumerate(scene.beats)]
        events = storyboard_events(board,frames,cues)
        for j,fraction in enumerate((.25,.55,.92)):
            frame = round(fraction*(frames-1))
            image = render_frame(board,frame,frames,events,[],cues).resize((480,270))
            x,y = j*480,i*300
            sheet.paste(image,(x,y))
            draw.text((x+8,y+278),f"Preview scene {i+1} / {fraction:.2f}",fill="white",
                      font=ImageFont.load_default())
    sheet.save(ROOT/"preview.png")


if __name__ == "__main__":
    main()
