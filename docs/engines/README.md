# Phase 4 engine experiments

These are developer-controlled experiments. They are not connected to the job API, do not plan scenes autonomously and do not make Vizelune a video generation service. Phase 3 contracts remain at 1.0.0. The existing request and response envelopes, asset records, timelines and validation results are reused; supplementary arguments carry explicit experimental data that the broad payloads do not represent. Phase 6 adds a local [registry and scheduler](../orchestration/README.md) around these implementations.

## Run locally

Use Python 3.12 and the existing `.venv312`. From the repository root:

```sh
.venv312/bin/python -m pip install -r requirements-engines.txt
cd experiments/node
npm ci --ignore-scripts --no-audit --no-fund
cd ../..
.venv312/bin/python -m experiments.demo
.venv312/bin/python -m pytest -q tests/engines
```

For the optional voice and video demonstration, install `requirements-voice.txt`, download the approved model with `.venv312/bin/python experiments/download_kokoro.py`, and use:

```sh
.venv312/bin/python -m experiments.demo --render --model storage/experiments/models/kokoro
VIZELUNE_MEDIA_TESTS=1 VIZELUNE_KOKORO_MODEL="$PWD/storage/experiments/models/kokoro" .venv312/bin/python -m pytest -q tests/engines
```

The rendering experiment expects Brave at `/Applications/Brave Browser.app/Contents/MacOS/Brave Browser`, and `ffmpeg`, `ffprobe` and `tesseract` on PATH. Model and native tool installation require separate approval on a new machine. The voice worker uses local files and offline flags. Remotion is used for local evaluation; review its license before commercial deployment. No license key or usage service is configured.

The demo creates a fresh directory under ignored `storage/experiments/run_*/`. Its `report.json` contains actual outputs, relative asset paths, elapsed time and cumulative Python peak RSS. Generated media and model weights are not tracked. The fixture bundle and scenes are synthetic and manually specified. The public API never calls these modules.

## Capability matrix

Verified means the listed bounded experiment passed its checks. Partial marks capabilities with remaining coverage or assessment gaps. Unsupported capabilities include legacy Office extraction, arbitrary code execution, semantic inference, word-level speech alignment, autonomous scene planning and production rendering.

| ID | Module / technology | Request → output | Verified scope and limits |
|---|---|---|---|
| E02 · Partial | `inputs` / pypdf, python-pptx, Pillow, PDFium, Tesseract, markdown-it | source inventory → text blocks, page/slide references, extracted images | PDF text, scanned PDF and image OCR, PPTX, DOCX paragraphs, UTF-8 text/Markdown. Reading order and OCR can be imperfect; no legacy Office extraction. |
| E03 · Verified | `inputs` / Python, ConceptSpec | references + supplied concepts/blocks → sections, catalog, keyword matches | Deterministic segmentation and explicit relationships only; no inferred knowledge. |
| E15 · Verified | `inputs` / Pillow | source reference + crop/size/format → derived image and metadata | Pixel bounded, aspect ratio preserved, original untouched. |
| E08 · Verified | `technical` / Tree-sitter | code → syntax nodes, names, ranges and parent indices | Python, Java, C and C++; syntax only, no dynamic resolution or execution. |
| E09 · Verified | `technical` / trusted Python subprocess | exact built-in fixture → observed trace JSON and stdout | One trusted fixture; arbitrary code rejected. Timeout and event limits are not a security sandbox. |
| E10 · Verified | `technical` / Boolean adapter | simulation states + gate/counter inputs → truth table, transitions and signals | Seven gates, combinational networks, D flip-flop and synchronous/ripple counters; ideal ticks only, no physical delays. |
| E11 · Verified | `technical` / SymPy, NumPy | canonical text plus matching allowlisted expression tree → exact result or sampled points | Arithmetic, simplify, solve, differentiate, integrate, evaluate and sample polynomials; bounded worker, no free-form parser. |
| E12 · Verified | `media`, Remotion/SVG | visual request + timed shapes → MP4 animation | Appearance, movement, highlighting, fades and graph interpolation; manual scene data only. |
| E13 · Verified | `visual`, Graphviz WASM | explicit nodes and tree edges → SVG mind map | Layout is generated; relationships are supplied, not inferred. |
| E14 · Verified | `visual`, Graphviz/SVG | explicit edges or numeric points → diagram/graph SVG | Flow/state/process diagrams share the directed graph representation; numeric line charts have labeled axes. |
| E16 · Verified | `visual`, Shiki/KaTeX | text, code, formula and table → inert HTML | Escaped text, selected lines and MathML; no scripts or uploaded HTML execution. |
| E17 · Partial | `media`, Kokoro / eSpeak NG / spaCy | prepared English narration → 24 kHz mono WAV | Local CPU synthesis with one voice; no semantic rewriting or subjective quality guarantee. |
| E18 · Verified | `media` / Python | prepared text + duration → SRT, WebVTT and cues | Character-weighted estimates, not measured word alignment. |
| E19 · Verified | `media`, Remotion | resolved timeline + explicit layers/cues → composition manifest | Multiple visual layers, diagram, one narration track and subtitles; manual composition, no general editor. |
| E20 · Verified | `media` / rational conversions, FFprobe/FFmpeg | timeline, WAV and cues → duration, frame offsets and optional measured marker | Nearest ties to even; marker measurement is specific to the controlled purple marker fixture. |
| E21 · Verified | `quality` / deterministic checks | validation request + explicit checks → ValidationResult and evidence | Exact comparisons, polynomial/logic/counter, IDs, media, intervals and timeline; factual correctness is not inferred. |
| E23 · Verified | `media`, Remotion, Brave, FFmpeg | resolved timeline + manual inputs → MP4 and probe manifest | H.264, 640×360, 12–30 fps, max 30 seconds; decode and properties checked. No delivery pipeline. |

## Individual calls

Each function takes an `EngineRequest` and a job-scoped `Context`. It returns a `Result` with the Phase 3 `EngineResponse`, structured data, `AssetSpec` records and a local key-to-path mapping. Check `result.response.status` before using the data. A context rejects requests for another job.

| Engine | Callable | Working example |
|---|---|---|
| E02 | `inputs.multimodal` | PDF, slides, Markdown and raster OCR in `experiments/demo.py` |
| E03 | `inputs.knowledge` | Five contract domains in `test_e03_cross_domain_contract_inputs` |
| E15 | `inputs.source_asset` | Resize in the demo; crop and rejection in `test_e02_pptx_and_e15_image` |
| E08 | `technical.code_analysis` | Four language fixtures in `test_e08_parsers` |
| E09 | `technical.code_trace` | Built-in counter fixture in `test_e09_trusted_trace_only` |
| E10 | `technical.simulation` | Gates and counters in `test_e10_gates`; network and flip-flop in `test_e10_network_and_e11_sample` |
| E11 | `technical.mathematics` | Polynomial operations and sampling in `test_e11_supported_operations` and `test_e10_network_and_e11_sample`; solve means expression = 0 |
| E12 | `media.animation` | Moving signal and interpolated graph in the opt-in render test |
| E13 | `visual.mind_map` | Counter branches in the demo |
| E14 | `visual.diagram`, `visual.graph` | Counter transitions and numeric graph in the demo |
| E16 | `visual.screen` | Code, formula and text in the demo |
| E17 | `media.voiceover` | English narration in the demo and opt-in voice test |
| E18 | `media.subtitles` | Text and measured total audio duration in the demo |
| E19 | `media.composition` | Resolved tracks and manual layers in the demo |
| E20 | `media.synchronization` | Audio duration, subtitle rounding and rendered marker in the demo |
| E21 | `quality.validate` | Counter, gate, source, subtitle and media checks in the demo |
| E23 | `media.render` | Narrated counter in the demo; local rendering only |

For example, `experiments/fixtures.py` constructs validated requests, and `experiments/demo.py` shows the explicit arguments and asset registration for each call. Test names above are in `tests/engines/test_experiments.py`. Use `--render` and `--model` to exercise the optional multimedia paths.

## Formats and safety

Phase 2 accepts the locked allowlist in `shared/input_limits.json`. E02 supports only PDF, PPTX, DOCX paragraphs, TXT, Markdown and the listed raster images for inspection/OCR. Legacy DOC/PPT, RTF, data, source and configuration formats are not extracted by E02. Acceptance never implies extraction support.

Experiments use paths registered inside an experiment directory. Archive expansion, page count, pixels, text, trace events, graph size, math complexity, simulation ticks and video length are bounded. Graphviz labels are escaped; generated diagrams alone can be rendered. E09 executes only a fixed project fixture in a temporary directory. Subprocess limits do not provide isolation for untrusted code. PDF parsing, OCR and image decoding still depend on native libraries and are not hardened for hostile documents. No malware detection is provided.

## Contracts and timing

The Phase 3 payloads identify the capability and its input references. Some do not encode expression trees, graph nodes, scene primitives or check algorithms. These are explicit local function arguments, not a new public wire format. A future integration needs an approved versioned representation for those details. Output assets use `local_asset` keys resolved only inside the experiment context.

Frame and sample conversion uses Phase 3 rational arithmetic: nearest rounds ties to even; floor and ceil are available explicitly. Compute each boundary from its absolute time to avoid cumulative rounding. Subtitle times are estimated even when the total WAV duration is measured. A measured marker is evidence for that marker only.

See [verification](verification.md) for actual runs and [dependencies](dependencies.md) for licensing and setup constraints.
