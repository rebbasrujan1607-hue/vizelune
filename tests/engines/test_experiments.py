"""Behavioral tests for the independently callable Phase 4 experiments."""
import json
import os
import shutil
from pathlib import Path

import pytest
from PIL import Image

from backend.app.engines.common import Context
from backend.app.engines import inputs, technical, visual, media, quality
from experiments.fixtures import code, layers, request, timeline, visual as visual_request


@pytest.fixture
def ctx(tmp_path):
    return Context(tmp_path)


def success(result):
    assert result.response.status == "succeeded", result.response.error
    return result.data


def test_e02_e03_text_provenance(ctx):
    path = ctx.root / "source.md"
    path.write_text("# Gate\nAND requires both inputs.\n# Output\nOne bit.")
    ctx.files["src_doc"] = path
    req = request("source_inventory", source_ids=["src_doc"])
    data = success(inputs.multimodal(req, ctx))
    assert data["blocks"][0]["text"] == path.read_text()
    k = success(inputs.knowledge(request("knowledge_index", source_ids=["src_doc"]), ctx, [], data["blocks"], "both"))
    assert len(k["sections"]) == 2 and len(k["matches"]) == 1
    assert k["matches"][0]["source"]["source_id"] == "src_doc"
    assert inputs.multimodal(request("source_inventory", source_ids=["src_bad"]), ctx).response.status == "invalid_request"


@pytest.mark.parametrize("name", [
    "digital-counter", "java-multithreading", "mathematical-function",
    "scientific-process", "mixed-resources",
])
def test_e03_cross_domain_contract_inputs(ctx, name):
    from backend.app.contracts.consistency import ContractBundle
    root = Path(__file__).resolve().parents[2]
    bundle = ContractBundle.model_validate_json((root / "examples/contracts" / (name + ".json")).read_text())
    source = bundle.sources[0].source_id
    blocks = [{"text": "# Notes\nStructured notes.", "source": {"source_id": source}}]
    result = success(inputs.knowledge(request("knowledge_index", source_ids=[source]),
                                      ctx, bundle.concepts, blocks, "notes"))
    assert len(result["concepts"]) == len(bundle.concepts) and result["matches"]


def test_e02_pptx_and_e15_image(ctx):
    from pptx import Presentation
    from pptx.util import Inches
    image = ctx.root / "image.png"
    Image.new("RGB", (120, 60), "white").save(image)
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Gate"
    slide.shapes.add_picture(str(image), Inches(1), Inches(1))
    ppt = ctx.root / "deck.pptx"
    deck.save(ppt)
    ctx.files.update(src_deck=ppt, src_img=image)
    result = inputs.multimodal(request("source_inventory", source_ids=["src_deck"]), ctx)
    data = success(result)
    assert "Gate" in data["blocks"][0]["text"] and len(result.assets) == 1
    image_result = inputs.source_asset(request("source_asset_specification", source_ids=["src_img"]),
                                       ctx, "src_img", size=(30, 30), crop=(0, 0, 100, 50))
    assert success(image_result)["height"] == 15
    assert Image.open(image).size == (120, 60)
    assert inputs.source_asset(request("source_asset_specification", source_ids=["src_img"]),
                               ctx, "src_img", crop=(-1, 0, 2, 2)).response.status == "invalid_request"


@pytest.mark.parametrize("language,source", [
    ("python", "class A:\n def f(self, x):\n  if x:\n   for i in x: pass\n"),
    ("java", "class A { int f(int x) { if (x > 0) return x; return 0; } }"),
    ("c", "int f(int x) { while (x) { x--; } return x; }"),
    ("cpp", "class A { public: int f(int x) { return x; } };"),
])
def test_e08_parsers(ctx, language, source):
    result = success(technical.code_analysis(code("code_analysis", source, language), ctx))
    assert result["nodes"] and not result["syntax_errors"]


def test_e09_trusted_trace_only(ctx):
    result = success(technical.code_trace(code("code_trace"), ctx))
    assert result["stdout"] == ["threshold", "4"] and len(result["events"]) > 10
    assert technical.code_trace(code("code_trace", "print('unsafe')"), ctx).response.status == "unsupported_capability"


@pytest.mark.parametrize("gate,expected", [
    ("and", [0, 0, 0, 1]), ("or", [0, 1, 1, 1]), ("nand", [1, 1, 1, 0]),
    ("nor", [1, 0, 0, 0]), ("xor", [0, 1, 1, 0]), ("xnor", [1, 0, 0, 1]),
])
def test_e10_gates(ctx, gate, expected):
    req = request("simulation_specification", states=[f"state_{i}" for i in range(4)])
    result = success(technical.simulation(req, ctx, gate=gate, bits=2, ticks=5, ripple=True))
    assert [row[-1] for row in result["truth_table"]] == expected
    assert result["counter"][-1]["state"] == 1
    assert technical.DigitalAdapter().truth_table("not") == [[0, 1], [1, 0]]


def test_e11_exact_and_reject(ctx):
    req = request("math_calculation", expressions=[{"expression_id": "expr", "notation": "text",
                                                    "expression": "x^2"}],
                  requested_operations=["differentiate"])
    result = technical.mathematics(req, ctx, ["pow", ["symbol", "x"], 2], "differentiate")
    assert success(result)["exact"] == "2*x"
    assert technical.mathematics(req, ctx, ["eval", "bad"], "evaluate", 1).response.status == "invalid_request"


def test_e13_e14_e16_real_assets(ctx):
    nodes = {"a": "AND", "b": "Inputs"}
    edges = [("a", "b", "uses")]
    m = visual.mind_map(visual_request("mind_map_specification", "mind_map"), ctx, nodes, edges)
    success(m)
    assert "<svg" in next(iter(m.paths.values())).read_text()
    success(visual.diagram(visual_request("diagram_specification", "diagram"), ctx, nodes, edges))
    graph = visual.graph(visual_request("graph_specification", "graph"), ctx, [(0, 0), (1, 2)], "x", "y")
    success(graph)
    screen = visual.screen(visual_request("screen_content", "screen_content"), ctx,
                           "Code", "<script>alert(1)</script>", "x = 1", "python", [1], "x^2")
    success(screen)
    page = next(iter(screen.paths.values())).read_text()
    assert "&lt;script&gt;" in page and "<math" in page and 'class="line selected"' in page
    assert visual.mind_map(visual_request("mind_map_specification", "mind_map"), ctx,
                           nodes, edges + [("b", "a", "")]).response.status == "invalid_request"


def test_e18_e19_e20(ctx):
    req = request("subtitle_specification", language="en", text="Both inputs must be high.")
    result = media.subtitles(req, ctx, 2000000)
    assert success(result)["timing"].startswith("estimated")
    assert {p.suffix for p in result.paths.values()} == {".srt", ".vtt"}
    t = timeline()
    comp = media.composition(request("composition_specification", timeline_id=t.timeline_id),
                             ctx, t, layers(), [], 1000000)
    assert success(comp)["manifest"]["frames"] == 24
    sync = media.synchronization(request("timeline_specification", timeline_id=t.timeline_id), ctx, t)
    assert success(sync)["timing"] == "resolved"
    with pytest.raises(ValueError):
        media.subtitle_cues("word", 0)


def test_e21_reports_evidence(ctx):
    req = request("validation_report", target={"kind": "concept", "id": "con_gate"},
                  criteria=[{"category": "mathematical_correctness", "criterion": "Equal result"}])
    good = success(quality.validate(req, ctx, [("equal", 4, 4)], "mathematical_correctness"))
    bad = success(quality.validate(req, ctx, [("equal", 4, 5)], "mathematical_correctness"))
    unknown = success(quality.validate(req, ctx, [("factual", 1, 1)], "mathematical_correctness"))
    assert (good["report"]["state"], bad["report"]["state"], unknown["report"]["state"]) == (
        "passed", "failed", "inconclusive")


def test_e02_pdf_text_and_local_ocr(ctx):
    from experiments.demo import pdf_fixture
    from PIL import ImageDraw, ImageFont
    pdf = ctx.root / "text.pdf"
    pdf_fixture(pdf)
    image = Image.new("RGB", (700, 130), "white")
    ImageDraw.Draw(image).text((20, 20), "Counter 0 1 2 3", fill="black",
                               font=ImageFont.load_default(size=48))
    scan = ctx.root / "scan.pdf"
    image.save(scan, "PDF", resolution=150)
    ctx.files.update(src_text=pdf, src_scan=scan)
    result = success(inputs.multimodal(request("source_inventory", source_ids=["src_text", "src_scan"]),
                                       ctx, ocr_scans=True))
    assert "counter advances" in result["blocks"][0]["text"]
    assert result["blocks"][0]["source"]["locator"] == {"kind": "page", "number": 1}
    assert "Counter" in result["blocks"][1]["text"]


def test_paths_and_output_cleanup(ctx):
    ctx.files["src_escape"] = Path("/etc/hosts")
    with pytest.raises(ValueError):
        ctx.source("src_escape")
    req = visual_request("graph_specification", "graph")
    assert visual.graph(req, ctx, [(0, 1), (0, 2)], "x", "y").response.status == "invalid_request"
    assert not ctx.created


def test_docx_partial_and_job_ownership(ctx):
    from uuid import uuid4
    from zipfile import ZipFile
    doc = ctx.root / "notes.docx"
    with ZipFile(doc, "w") as archive:
        archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Clock edge</w:t></w:r></w:p></w:body></w:document>')
    ctx.files["src_doc"] = doc
    req = request("source_inventory", source_ids=["src_doc"])
    data = success(inputs.multimodal(req, ctx))
    assert data["blocks"][0]["text"] == "Clock edge"
    assert data["limitations"]
    other = req.model_copy(update={"job_id": uuid4()})
    assert inputs.multimodal(other, ctx).response.status == "invalid_request"


def test_composition_rejects_unlinked_subtitles(ctx):
    t = timeline()
    req = request("composition_specification", timeline_id=t.timeline_id)
    result = media.composition(req, ctx, t, layers(),
                               [{"start_us": 0, "end_us": 500000, "text": "Gate"}], 1000000)
    assert result.response.status == "invalid_request"


@pytest.mark.parametrize("operation,expected", [
    ("simplify", "x**2"), ("differentiate", "2*x"), ("integrate", "x**3/3"),
    ("solve", "[0]"), ("evaluate", "9"),
])
def test_e11_supported_operations(ctx, operation, expected):
    req = request("math_calculation", expressions=[{"expression_id": "expr", "notation": "text",
                                                    "expression": "x^2"}],
                  requested_operations=[operation])
    result = technical.mathematics(req, ctx, ["pow", ["symbol", "x"], 2], operation, 3)
    assert success(result)["exact"] == expected


def test_e10_network_and_e11_sample(ctx):
    adapter = technical.DigitalAdapter()
    assert adapter.network({"a": 1, "b": 0}, [("out", "xor", ["a", "b"])])["out"] == 1
    assert adapter.d_flip_flop([1, 0])[-1]["q"] == 0
    with pytest.raises(ValueError):
        adapter.network({"a": 1}, [("out", "not", ["missing"])])
    req = request("math_calculation", expressions=[{"expression_id": "expr", "notation": "text",
                                                    "expression": "x^2"}],
                  requested_operations=["sample"])
    points = success(technical.mathematics(req, ctx, ["pow", ["symbol", "x"], 2],
                                          "sample", [0, 2, 3]))["approximate_points"]
    assert points == [[0, 0], [1, 1], [2, 4]]


def test_e21_independent_math_logic_and_intervals(ctx):
    req = request("validation_report", target={"kind": "concept", "id": "con_gate"},
                  criteria=[{"category": "simulation_correctness", "criterion": "Logic checks"}])
    checks = [
        ("math_equal", ["pow", ["symbol", "x"], 2], ["mul", ["symbol", "x"], ["symbol", "x"]]),
        ("gate_table", [[0, 0, 0], [0, 1, 0], [1, 0, 0], [1, 1, 1]], "and"),
        ("counter", [2, [0, 1, 2, 3, 0]], 0),
        ("subtitle_intervals", [{"start_us": 0, "end_us": 1000}], 2000),
    ]
    result = success(quality.validate(req, ctx, checks, "simulation_correctness"))
    assert result["report"]["state"] == "passed" and len(result["report"]["evidence"]) == 4


def test_e21_local_asset_evidence(ctx):
    import wave
    image = ctx.root / "image.png"
    Image.new("RGB", (20, 10), "white").save(image)
    audio = ctx.root / "audio.wav"
    with wave.open(str(audio), "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        out.writeframes(b"\0\0" * 2400)
    ctx.files.update(asset_image=image, asset_audio=audio)
    req = request("validation_report", target={"kind": "asset", "id": "asset_image"},
                  criteria=[{"category": "visual_quality", "criterion": "Check local assets"}])
    checks = [("signature", "asset_image", "png"), ("image_size", "asset_image", [20, 10]),
              ("signature", "asset_audio", "wav"), ("audio_duration", "asset_audio", 100000),
              ("timeline", timeline().model_dump(mode="json"), None)]
    assert success(quality.validate(req, ctx, checks, "visual_quality"))["report"]["state"] == "passed"


@pytest.mark.skipif(os.getenv("VIZELUNE_MEDIA_TESTS") != "1", reason="Explicit local rendering experiment")
def test_e12_e23_render(ctx):
    if not shutil.which("ffprobe"):
        pytest.fail("ffprobe required")
    animated = layers() + [{"kind": "graph", "x": 420, "y": 180, "start_us": 0, "end_us": 1000000,
                            "points": [[0, 0], [20, -10]], "toPoints": [[0, 0], [20, -40]]}]
    a = media.animation(visual_request("animation_specification", "animation"), ctx, animated, 1000000)
    data = success(a)
    assert data["media"]["streams"][0]["codec_type"] == "video"
    assert data["manifest"]["layers"][-1]["toPoints"] == [[0, 0], [20, -40]]
    t = timeline()
    b = media.render(request("render_manifest", timeline_id=t.timeline_id), ctx, t, layers(), [], 1000000)
    assert success(b)["media"]["streams"][0]["width"] == 640


@pytest.mark.skipif(os.getenv("VIZELUNE_KOKORO_MODEL") is None, reason="Local model required")
def test_e17_voice(ctx):
    req = request("narration_specification", language="en-US", content="An AND gate requires both inputs.")
    result = media.voiceover(req, ctx, Path(os.environ["VIZELUNE_KOKORO_MODEL"]))
    assert success(result)["duration_us"] > 0
    assert media.wav_duration(next(iter(result.paths.values()))) > 0
