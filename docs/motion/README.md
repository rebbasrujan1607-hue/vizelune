# Vector scene direction and motion

The local director selects a checked teaching layout for supported Boolean gates,
affine lines and a small Python stack trace subset. It operates on the existing
E04/E06 source-linked plan and passes typed instructions through E07 to E23.
E12 can also render the same typed motion plans independently.
It does not generate or execute code. Other scenes retain the existing renderer;
the application does not infer arbitrary visual explanations from prose.

## Audit and boundaries

| Component | Finding and change |
|---|---|
| E04 / E06 | Source blocks previously produced similar text panels; semantic interpretation remains limited. The director now selects a checked layout and narration for supported structures. |
| E12 | Existing layer and Remotion paths remain. The vector path adds grouped gates, signal paths, state changes, truth-table construction, line plots and stack traces. |
| E13 | Existing graph and diagram adapters remain available. Vector lessons use authored, data-driven geometry rather than the generic diagram panel. |
| E17 / E18 | Kokoro remains local. Caption timing uses available timing information or estimates; this is not word alignment. Captions use measured font widths. |
| E19 / E20 | Scene timelines carry frame rates and cue boundaries. Gate event highlights use spoken cue anchors where recognized; other schedules use bounded spacing. |
| E21 / E22 | Existing source and media checks remain; added independent Boolean state checks and event evidence. These checks do not certify pixels, speech meaning or factual accuracy. |
| E23 / E24 | Supported vector scenes rasterize at native 1920×1080 and encode at 30 fps. Delivery normalizes streams and validates the final media. Older scene paths remain available; mixed deliveries may scale those scenes. |

The same validated state supplies gate labels, wires, output and table highlights.
State changes are atomic; moving glows illustrate signal flow rather than physical
propagation delay. Native vector backgrounds are cached per scene with a bounded
cache; changing signal overlays are drawn at output resolution. Scene transitions
are cuts. Linear and stack demonstrations are limited to the checked subsets in
`backend/app/intelligence/director.py`. No arbitrary uploaded program is run.

## Tool evaluation

| Tool | Evaluation |
|---|---|
| Existing Remotion | A local 640×360, 24 fps, one-second probe took 5.16 s including bundling. The installed project path remains available. Remotion licensing depends on organization and use; see [pricing](https://www.remotion.dev/docs/license/pricing) and [terms](https://www.remotion.dev/docs/terms). |
| Manim Community | [MIT licensed](https://www.manim.community/). A Python 3.12 binary-only dependency probe could not resolve `pycairo` on this machine; a native Cairo build environment would be needed. No system installation or Manim render was performed. See [installation](https://docs.manim.community/en/stable/installation.html). |
| SVG + resvg | [SVG](https://developer.mozilla.org/en-US/docs/Web/SVG) authored geometry rendered with [resvg-py](https://github.com/baseplate-admin/resvg-py) (MIT). A 12-frame 1080p probe averaged 0.087 s per frame before encoding. Selected for native vector output and local deployment. |
| D3 | An [ISC licensed](https://github.com/d3/d3/blob/main/package.json) D3 curve was rendered in the same SVG probe. D3 is useful for geometry generation but is not needed at runtime for the supported plots; no extra frontend dependency was added. |

These probes are not equivalent end-to-end benchmarks. The vector renderer is
structured data, not LLM-generated executable code. No live provider calls are
made by the director. The existing financial controls and uncertain reservation
are untouched.

## Reproduce locally

Install the existing engine dependencies and local Kokoro model as described in
[engine setup](../engines/README.md). FFmpeg, FFprobe and a supported local font
are required. From the repository root:

```sh
.venv312/bin/python -m pip install -r requirements-engines.txt
VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.advanced_motion_demo --case xor \
  --source-job ORIGINAL_LOCAL_JOB_UUID
VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.advanced_motion_demo --case and
.venv312/bin/python -m experiments.advanced_motion_demo --case linear
.venv312/bin/python -m experiments.advanced_motion_demo --case stack
```

The XOR command reads the original local job read-only; it requires that job to
exist in the local database. Each lesson prints the new report and video path.
The linear and stack probes are silent visual experiments, not narrated lessons.
Outputs stay in ignored `storage/advanced_motion_review/`. To extract decoded
scene samples from a lesson report:

```sh
.venv312/bin/python -m experiments.inspect_motion_video \
  storage/advanced_motion_review/OUTPUT_JOB_UUID.json \
  --output storage/advanced_motion_review/frames
```

## Review limits

The renderer supports ideal Boolean gates, bounded affine equations and simple
stack operations; it does not model physical circuits, arbitrary code execution,
general simulations or arbitrary mathematical transformations. Source and script
checks are not semantic proof. Subjective narration, teaching effectiveness and
premium visual quality require independent viewing. No precise word alignment,
advanced motion capture or production readiness is claimed.

## Local verification record

The original XOR job produced a 77.6 s H.264/AAC MP4 at 1920×1080, 30 fps;
both streams measured 77.6 s. All five checklist objectives were mapped to
executed source and script evidence. The decoded video passed 31 sampled output
and table marker checks. The comparable AND lesson produced a 43.77 s MP4 and
passed 25 sampled marker checks. These checks do not verify all pixels or the
meaning of the speech. The formula and stack probes were also rendered and viewed.

XOR took 101.49 s locally: 95.27 s execution and 6.17 s delivery. The largest
child peak RSS reported by macOS was 2,434,957,312 bytes; this is not a sum of
concurrent processes. The earlier uncached run took 693.75 s. The runs differed
in rendering details and machine load, so this is indicative rather than a
controlled speedup measurement. AND took 55.20 s. The uncached formula and stack
probes remain slow and are limited to short scenes.

Python 3.12 verification: 329 backend tests passed, 2 skipped; 12 frontend tests
passed. ESLint, TypeScript, build, schema drift, compilation, dependency and diff
checks passed. The existing Starlette HTTPX deprecation warning remains.
No external inference was made: 0 requests, 0 tokens, $0.00 new expenditure.
The $0.00151125 uncertain reservation was not changed.

To repeat the sampled output checks, run
`.venv312/bin/python -m experiments.verify_gate_video REPORT.json --gate xor`
or use `--gate and` for the AND report. Media and private source reports are
excluded from Git. Final visual and listening approval remains with the developer.
