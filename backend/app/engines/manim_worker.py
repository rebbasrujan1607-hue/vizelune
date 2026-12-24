"""Trusted Manim adapter. Its input is validated data, never Python source."""
import json
import shutil
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from manim import (Circle, Group, ImageMobject, ManimColor, Rectangle, Scene, Text,
                   UpdateFromAlphaFunc, VGroup, VMobject, config, linear, tempconfig)
import numpy as np

from ..intelligence.cinematic import Storyboard
from .cinematic_state import evaluate, frame_at_animation_alpha


def point(x, y):
    return np.array([(x-480)/60, (270-y)/60, 0])


@lru_cache(maxsize=512)
def text_shape(text):
    mob = Text(text or " ", font="Arial", font_size=48, disable_ligatures=True)
    return mob


def object_for(item):
    alpha = item["opacity"]
    if item["shape"] == "text":
        mob = text_shape(item["text"]).copy()
        if mob.height:
            mob.scale((item["font_size"]*.78/60)/mob.height)
        return mob.set_color(item["stroke"]).set_opacity(alpha).move_to(point(item["x"],item["y"]))
    if item["shape"] == "circle":
        mob = Circle(radius=max(.001,item["radius"]/60))
        mob.move_to(point(item["x"],item["y"]))
    else:
        mob = VMobject()
        mob.set_points_as_corners([point(x,y) for x,y in item["points"]])
    mob.set_stroke(item["stroke"],width=item["width"]*1.5,opacity=alpha)
    if item["fill"] and (item["closed"] or item["shape"] == "circle"):
        mob.set_fill(item["fill"],opacity=alpha)
    return mob


def main():
    data = json.loads(Path(sys.argv[1]).read_text())
    board = Storyboard.model_validate(data["board"])
    frames, events, anchors, cues = (data[k] for k in ("frames","events","anchors","cues"))
    if not 1 <= frames <= 900:
        raise ValueError("Invalid scene duration")
    class TrustedScene(Scene):
        def get_moving_and_static_mobjects(self, animations):
            # The child set changes each frame. Keep the parent in the moving
            # list so Cairo traverses its current children, not the initial ones.
            return [self.visuals], [self.backdrop]

        def construct(self):
            bg = ImageMobject(data["background"]).scale_to_fit_width(16).stretch_to_fit_height(9)
            group = VGroup()
            self.backdrop, self.visuals = bg, group
            self.add(bg,group)
            def update(mob, alpha):
                frame = frame_at_animation_alpha(alpha, frames)
                parts = [object_for(i) for i in evaluate(board,frame,frames,events,anchors)]
                caption = next((c["text"] for c in cues if c["start"] <= frame < c["end"]), "")
                if caption:
                    band = Rectangle(width=16,height=1.25,stroke_width=0,fill_color="#080e1d",
                                     fill_opacity=.94).move_to(point(480,508.5))
                    label = text_shape(caption).copy()
                    label.scale_to_fit_width(min(14.5,label.width)) if label.width else None
                    label.set_height(min(.38,label.height)).move_to(point(480,503)).set_color("#edf4ff")
                    parts.extend([band,label])
                # Replace the moving group's children. Morphing the group itself
                # aligns unequal glyph trees and can hide labels during changes.
                mob.submobjects = parts
            update(group,0)
            self.play(UpdateFromAlphaFunc(group,update),run_time=frames/30,rate_func=linear)

    with tempfile.TemporaryDirectory(prefix="vizelune-manim-") as temp:
        with tempconfig({"pixel_width":1920,"pixel_height":1080,"frame_rate":30,
                         "frame_width":16,"frame_height":9,"media_dir":temp,
                         "disable_caching":True,"write_to_movie":True,"format":"mp4",
                         "verbosity":"ERROR","output_file":"render","progress_bar":"none"}):
            scene = TrustedScene()
            scene.render()
            shutil.copyfile(scene.renderer.file_writer.movie_file_path,data["output"])


if __name__ == "__main__":
    main()
