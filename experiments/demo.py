"""Run the developer-controlled Phase 4 experiments and save real outputs locally."""
import argparse
import json
import resource
import time
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from pptx import Presentation

from backend.app.contracts.consistency import ContractBundle, validate_bundle
from backend.app.contracts.timelines import TimelineSpec
from backend.app.engines import inputs, media, quality, technical, visual
from backend.app.engines.common import Context
from experiments.fixtures import code, layers, request, timeline, visual as visual_request

ROOT = Path(__file__).resolve().parents[1]


def pdf_fixture(path):
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 16 Tf 30 100 Td (A counter advances on a clock edge.) Tj ET")
    page[NameObject("/Contents")] = content
    writer.write(path)


def timed_timeline(duration, bundle, cues, audio_key):
    data = timeline().model_dump(mode="json")
    data["scene_plan_id"] = bundle.scene_plan.plan_id
    data["scene_bounds"][0]["scene_id"] = bundle.scene_plan.scenes[0].scene_id
    data["tracks"][0]["events"][0]["scene_id"] = bundle.scene_plan.scenes[0].scene_id
    data["scene_bounds"][0]["end_us"] = duration
    data["tracks"][0]["events"][0]["end"]["time_us"] = duration
    scene = bundle.scene_plan.scenes[0].scene_id
    def event(key, kind, start, end, asset=None, text=None):
        return {"event_id": "event_" + key, "scene_id": scene,
                "content": {"kind": kind, "description": kind, "text": text}, "asset_id": asset,
                "start": {"kind": "absolute", "time_us": start}, "end": {"kind": "absolute", "time_us": end}}
    if cues:
        data["tracks"].append({"track_id": "track_subtitles", "kind": "subtitle",
                               "events": [event("cue_" + str(i), "subtitle", c["start_us"], c["end_us"],
                                                text=c["text"]) for i, c in enumerate(cues)]})
    if audio_key:
        data["tracks"].append({"track_id": "track_voice", "kind": "narration",
                               "events": [event("voice", "narration", 0, duration, audio_key)]})
    return TimelineSpec.model_validate(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()
    root = ROOT / "storage/experiments" / ("run_" + uuid4().hex)
    ctx = Context(root)
    records = {}

    def record(engine, fn):
        start = time.perf_counter()
        result = fn()
        records[engine] = {
            "status": result.response.status, "elapsed_s": round(time.perf_counter()-start, 4),
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "children_peak_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "response": result.response.model_dump(mode="json"),
            "data": result.data, "assets": [a.model_dump(mode="json") for a in result.assets],
            "files": {key: str(path.relative_to(root)) for key, path in result.paths.items()},
        }
        print(engine, result.response.status, records[engine]["elapsed_s"], flush=True)
        return result

    pdf = root / "counter.pdf"
    pdf_fixture(pdf)
    image = root / "counter.png"
    raster = Image.new("RGB", (640, 120), "white")
    ImageDraw.Draw(raster).text((20, 25), "Counter 0 1 2 3", fill="black",
                                font=ImageFont.load_default(size=48))
    raster.save(image)
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Two bit counter"
    slide.placeholders[1].text = "The state wraps after three."
    ppt = root / "counter.pptx"
    deck.save(ppt)
    notes = root / "counter.md"
    notes.write_text("# Counter\nA counter advances on a clock edge.\n# Wrap\nAfter three it returns to zero.\n")
    ctx.files.update(src_pdf=pdf, src_image=image, src_deck=ppt, src_notes=notes)

    extracted = record("E02", lambda: inputs.multimodal(
        request("source_inventory", source_ids=["src_pdf", "src_deck", "src_notes", "src_image"]),
        ctx, ocr_scans=True))
    bundle = ContractBundle.model_validate_json((ROOT / "examples/contracts/digital-counter.json").read_text())
    assert not validate_bundle(bundle)
    if extracted.data:
        record("E03", lambda: inputs.knowledge(
            request("knowledge_index", source_ids=["src_pdf", "src_deck", "src_notes", "src_image"]),
            ctx, bundle.concepts, extracted.data["blocks"], "counter"))
    record("E15", lambda: inputs.source_asset(
        request("source_asset_specification", source_ids=["src_image"]), ctx, "src_image", (320, 120)))
    record("E08", lambda: technical.code_analysis(code("code_analysis"), ctx))
    record("E09", lambda: technical.code_trace(code("code_trace"), ctx))
    simulation = record("E10", lambda: technical.simulation(
        request("simulation_specification", states=[f"state_{i}" for i in range(4)]),
        ctx, gate="and", bits=2, ticks=3))
    record("E11", lambda: technical.mathematics(
        request("math_calculation", expressions=[{"expression_id": "expr", "notation": "text",
                                                  "expression": "x^2"}],
                requested_operations=["differentiate"]), ctx, ["pow", ["symbol", "x"], 2], "differentiate"))
    nodes = {"zero": "00", "one": "01", "two": "10", "three": "11"}
    edges = [("zero", "one", "clock"), ("one", "two", "clock"),
             ("two", "three", "clock"), ("three", "zero", "clock")]
    record("E13", lambda: visual.mind_map(visual_request("mind_map_specification", "mind_map"),
                                         ctx, {"counter": "Counter", "state": "State", "clock": "Clock"},
                                         [("counter", "state", ""), ("counter", "clock", "")]))
    diagram = record("E14", lambda: visual.diagram(visual_request("diagram_specification", "diagram"),
                                                  ctx, nodes, edges))
    record("E14_graph", lambda: visual.graph(visual_request("graph_specification", "graph"),
                                             ctx, [(0, 0), (1, 1), (2, 4), (3, 9)], "x", "x squared"))
    record("E16", lambda: visual.screen(visual_request("screen_content", "screen_content"), ctx,
                                       "Two bit counter", "Each clock edge advances the state.",
                                       "state = (state + 1) % 4", "python", [1], "2^2"))
    if args.render:
        record("E12", lambda: media.animation(visual_request("animation_specification", "animation"),
                                               ctx, layers(), 1000000))
    narration = "A two bit counter advances on each clock edge and wraps back to zero after three."
    voice = None
    if args.model:
        voice = record("E17", lambda: media.voiceover(
            request("narration_specification", language="en-US", content=narration), ctx, args.model.resolve()))
    audio_key = None
    duration = 4_000_000
    if voice and voice.data:
        audio_key, audio_path = next(iter(voice.paths.items()))
        ctx.files[audio_key] = audio_path
        duration = voice.data["duration_us"]
    subs = record("E18", lambda: media.subtitles(
        request("subtitle_specification", language="en-US", text=narration), ctx, duration))
    cues = subs.data["cues"] if subs.data else []
    t = timed_timeline(duration, bundle, cues, audio_key)
    states = [row["state"] for row in simulation.data["counter"]]
    scene_layers = [{"kind": "text", "text": "Two bit counter", "x": 320, "y": 50,
                     "start_us": 0, "end_us": duration}]
    for i, state in enumerate(states):
        start, end = round(i*duration/len(states)), round((i+1)*duration/len(states))
        scene_layers.append({"kind": "box", "text": format(state, "02b"), "x": 160, "y": 160,
                             "start_us": start, "end_us": end, "highlight": True})
    scene_layers.append({"kind": "signal", "x": 20, "y": 20, "start_us": duration//2,
                         "end_us": duration, "highlight": True})
    diagram_key = None
    if diagram.data:
        diagram_key, diagram_path = next(iter(diagram.paths.items()))
        ctx.files[diagram_key] = diagram_path
    record("E19", lambda: media.composition(request("composition_specification", timeline_id=t.timeline_id),
                                            ctx, t, scene_layers, cues, duration,
                                            audio_key=audio_key, diagram_key=diagram_key))
    rendered = None
    if args.render:
        rendered = record("E23", lambda: media.render(
            request("render_manifest", timeline_id=t.timeline_id), ctx, t, scene_layers, cues,
            duration, audio_key, diagram_key=diagram_key))
        if rendered.data:
            key, path = next(iter(rendered.paths.items()))
            ctx.files[key] = path
            marker = (key, 20, 20, duration//2)
        else:
            marker = None
    else:
        marker = None
    record("E20", lambda: media.synchronization(
        request("timeline_specification", timeline_id=t.timeline_id), ctx, t, audio_key, cues, marker=marker))
    checks = [("counter", [2, states], 0), ("gate_table", simulation.data["truth_table"], "and"),
              ("source_refs", [b["source"] for b in extracted.data["blocks"]], list(ctx.files)),
              ("subtitle_intervals", cues, duration)]
    if rendered and rendered.data:
        checks.append(("media_stream", next(iter(rendered.paths)), "video"))
        checks.append(("signature", next(iter(rendered.paths)), "mp4"))
    record("E21", lambda: quality.validate(
        request("validation_report", target={"kind": "concept", "id": "con_digital_counter"},
                criteria=[{"category": "simulation_correctness", "criterion": "Counter states"}]),
        ctx, checks, "simulation_correctness"))
    (root / "report.json").write_text(json.dumps({
        "measurement": "RSS is cumulative Python process high water mark; excludes child processes",
        "synthetic_bundle": bundle.bundle_id, "records": records}, indent=2))
    print("Report:", root / "report.json")


if __name__ == "__main__":
    main()
