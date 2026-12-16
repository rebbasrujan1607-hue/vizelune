# Experiment dependencies

Python 3.12.16 on macOS ARM64 was used. Direct versions are pinned in `requirements-engines.txt` and `requirements-voice.txt`; Node dependencies are isolated in `experiments/node/package-lock.json`. The application requirements and frontend lock remain unchanged. Native binaries and model weights are installed separately.

| Component | Version | License / notes |
|---|---|---|
| pypdf, python-pptx, Pillow | 6.21.4, 1.0.2, 12.3.0 | BSD-3-Clause, MIT, MIT-CMU respectively |
| pypdfium2 | 5.15.2 | Apache-2.0 or BSD-3-Clause; PDFium and bundled dependencies have their own notices |
| markdown-it-py | 4.3.0 | MIT |
| Tree-sitter | 0.27.0 | MIT; Python 0.25.0, Java 0.23.5, C 0.24.2, C++ 0.23.4 grammars |
| SymPy, NumPy | 1.14.0, 2.5.5 | BSD; NumPy includes additional third-party licenses |
| Kokoro, Misaki | 0.9.4, 0.9.4 | Apache-2.0; model [license](https://huggingface.co/hexgrad/Kokoro-82M) |
| PyTorch, spaCy, English model | 2.15.0, 3.8.21, 3.8.0 | Apache-2.0 with bundled notices; MIT for spaCy and model |
| eSpeak NG loader | 0.2.4 | Bundles [eSpeak NG](https://github.com/espeak-ng/espeak-ng), GPL-3.0-or-later; review native notices when redistributing |
| Tesseract | 5.5.5 | [Apache-2.0](https://github.com/tesseract-ocr/tesseract); Homebrew installation, English data |
| Graphviz WASM | @viz-js/viz 3.32.0, Graphviz 16.1.3 | Wrapper MIT; [Graphviz EPL-2.0](https://graphviz.org/license/) and bundled notices |
| Remotion | 4.0.550 | [Remotion license](https://www.remotion.dev/docs/license/pricing): free for eligible individuals, small companies, nonprofits or evaluation; company license may be required |
| Shiki, KaTeX, React | 4.6.1, 0.19.1, 19.2.0 | MIT |
| FFmpeg / FFprobe | 9.1 | Installed build includes GPLv3 and libx264; [license details](https://ffmpeg.org/legal.html). Review codec and redistribution terms |

The approved Kokoro weights are about 327 MB; only config, weights and one voice are downloaded from the official repository at revision `f3ff3571791e39611d31c381e3a41a3af07b4987`. The download script checks SHA-256 for each file. The English spaCy model is about 13 MB. Runtime dependencies, including PyTorch, require additional disk space. The current experiment uses CPU synthesis. No external AI API, credentials or paid service is configured.

The local voice dependency tree pins Weasel 1.0.1 to retain HTTPX and avoid introducing httpx2. The existing Starlette TestClient deprecation warning remains applicable. Native and transitive licenses should be reviewed before redistribution.
