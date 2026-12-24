"""Run a manually scripted tool interaction, not an autonomous agent.

All graphics are compiled by the existing trusted semantic visual compiler.
The optional video is a silent engineering preview, not a teaching assessment.
"""
import argparse
import json
import resource
import time
from pathlib import Path

from PIL import Image

from backend.app.engines.cinematic_render import render_cinematic, render_frame
from backend.app.engines.cinematic_state import storyboard_events
from backend.app.engines.common import Context
from backend.app.engines.media import probe
from backend.app.intelligence.semantic_visual_intent import passages_for
from .agent import FeasibilitySession, ToolDenied
from .research import example_research

SOURCE = "Heat causes expansion."


def run_control():
    session = FeasibilitySession(SOURCE, example_research())
    passage = passages_for(SOURCE, "v4_control")[0].id
    call = session.call
    call("researcher", "research_lookup", {"source_ids": ["fixture_heat"]})
    for eid, term, kind, role in (("heat", "Heat", "process", "subject"),
                                    ("exp", "expansion", "state", "result")):
        call("director", "add_entity", {"id": eid, "kind": kind, "role": role,
             "term": {"passage_id": passage, "quote": term}, "label": term})
    call("director", "add_relation", {"id": "cause", "source": "heat", "target": "exp",
                                       "kind": "cause", "passages": [passage]})
    for oid, entity, shape in (("hot", "heat", "circle"), ("out", "exp", "rectangle")):
        call("director", "add_object", {"id": oid, "entity": entity, "shape": shape,
                                         "placement": {"zone": "left"}})
    call("director", "add_action", {"target": "out", "kind": "highlight", "start": .2, "end": .8})
    call("director", "set_teaching", {
        "objectives": [{"id": "learn", "description": "Identify the causal relationship",
                        "passages": [passage], "objects": ["hot", "out"]}],
        "narration": SOURCE, "narration_evidence": [passage]})
    try:
        call("director", "preview", {})
    except ToolDenied as exc:
        if str(exc) != "geometry:objects_overlap":
            raise
    else:
        raise AssertionError("Expected overlapping control to be rejected")
    call("director", "revise_placement", {"object_id": "out",
         "placement": {"relative_to": "hot", "side": "right", "gap": 90}})
    call("director", "add_connection", {"id": "edge", "relation": "cause", "source": "hot",
                                          "target": "out", "directed": True})
    call("reviewer", "preview", {})
    call("reviewer", "finalize", {})
    return session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("storage/v4_feasibility"))
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    started = time.monotonic()
    session = run_control()
    planned = time.monotonic()
    board = session.board
    frames = 60
    events = storyboard_events(board, frames, [])
    sheet = Image.new("RGB", (960, 540))
    for i, frame in enumerate((0, 19, 39, 59)):
        tile = render_frame(board, frame, frames, events, [], [], scale=.5)
        sheet.paste(tile, ((i % 2)*480, (i // 2)*270))
    sheet.save(root / "control_contact.png")
    result = {"kind": "manual_tool_control_not_model_output", "trace": session.trace,
              "state": session.state, "preview_scope": "geometry_only",
              "plan_seconds": round(planned-started, 3),
              "contact_sheet": "control_contact.png", "video": None}
    if args.video:
        output = root / "control_vector.mp4"
        _, validation = render_cinematic(Context(root), board,
            {"frames": frames, "fps": 30, "cues": []}, None, output)
        streams = probe(output)["streams"]
        result["video"] = {"file": output.name, "streams": [
            {k: s.get(k) for k in ("codec_type", "codec_name", "width", "height", "r_frame_rate", "duration")}
            for s in streams], "validation": validation}
    result.update(seconds=round(time.monotonic()-started, 3),
                  self_peak_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  child_peak_rss_raw=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    (root / "control_report.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("state", "plan_seconds", "seconds", "video")}))


if __name__ == "__main__":
    main()
