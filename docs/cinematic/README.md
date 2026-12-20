# Cinematic direction experiments

The V3.3 E04/E06 local director produces a source-linked, declarative storyboard for supported gate, affine graph and stack scenes. It specifies persistent object IDs, relationships, teaching strategy, narration, camera poses, paths and keyframes. E07 carries it to E23; E12 also accepts the same validated instructions. Existing non-directed scenes retain their previous rendering path.

The vector backend uses resvg for the native background and Pillow for native 1920×1080 drawing, then FFmpeg encodes at 30 fps. Keyframes use quintic easing; gate labels, wires and rows derive from one verified state. Gate expansion connects NOT/AND/OR terms to the expression. Comparison views and worked examples reuse the same object identities. Geometry and narration remain source bound. The optional Manim adapter translates only validated primitives in a trusted worker; it never runs generated scripts.

## Renderer evaluation

Manim Community 0.22.1 is MIT licensed. Its native Cairo/Pango stack is larger than the existing vector path. The isolated conda-forge Python 3.12.16 environment used Pycairo 1.29.2, ManimPango 0.7.1 and Pydantic 2.14.4. No LaTeX installation was used; formulas are text glyphs. See [Manim installation](https://docs.manim.community/en/stable/installation.html) and [license](https://github.com/ManimCommunity/manim/blob/main/LICENSE).

Three equivalent 3-second, native 1080p/30 experiments produced comparable primitive visuals. Single local runs, not controlled benchmarks:

| Scene | Vector seconds | Manim seconds |
|---|---:|---:|
| Gate circuit | 1.153 | 3.824 |
| Linear graph | 1.120 | 4.185 |
| Stack trace | 1.568 | 5.397 |

The vector path remains the default: these examples showed no compelling visual advantage from Manim, which took longer and used more peak child memory (roughly 0.72 GB versus 0.24 GB in the sampled circuit runs). These timings include process startup and encoding; concurrent work and caching affect them. The Manim backend is experimental and opt-in.

To reproduce in an isolated environment, install Manim with its native dependencies, for example:

```sh
conda create -p ~/.local/share/vizelune-manim -c conda-forge python=3.12 manim=0.22.1 pydantic=2.14.4
VIZELUNE_MANIM_PYTHON="$HOME/.local/share/vizelune-manim/bin/python" \\
  .venv312/bin/python -m experiments.cinematic_probe --case circuit --backend manim
.venv312/bin/python -m experiments.cinematic_probe --case circuit --backend vector
```

For a local application run, set `VIZELUNE_CINEMATIC_BACKEND=manim` and `VIZELUNE_MANIM_PYTHON` to the absolute interpreter path. The default is `vector`. Use the same probe with `--case and`, `linear` or `stack`. Artifacts stay under ignored `storage/`.

## Verification and limits

```sh
.venv312/bin/python -m experiments.advanced_motion_demo --case xor --source-job YOUR_LOCAL_JOB_UUID --output storage/cinematic_review
.venv312/bin/python -m experiments.verify_cinematic_video REPORT.json VIDEO.mp4 --gate xor
.venv312/bin/python -m experiments.inspect_motion_video REPORT.json --output storage/cinematic_review/frames --highlights
.venv312/bin/python -m experiments.creative_direction --render-offline
```

The decoder samples signal ring colors at event midpoints against independent Boolean rules; it does not validate every pixel or every frame. Layout checks sample 41 times per scene. The report distinguishes source and plan evidence from semantic correctness. Caption timing uses local segment estimates and available speech cues, not verified word alignment. Kokoro narration quality and the overall teaching and cinematic experience still require human review. Scene boundaries return to a common composition; there is no general cross-scene compositing or arbitrary animation support.

The offline creative comparison uses a synthetic SDK fixture, not live model output. Trusted internal callers can pass concept-keyed `CreativeAdvice` to the generation runner. Advice can change emphasis and framing but cannot alter source, truth states or executable code. Unsupported advice falls back to the local strategy. No public endpoint enables live inference. See the [verification report](verification.md) for results and outstanding review.

The separate [live Luna experiment](luna.md) uses the same trusted renderer with a validated, source-linked storyboard and a bounded frame review.
