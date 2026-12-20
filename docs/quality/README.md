# Phase 10 quality evaluation

Phase 10 evaluates the local workflow; it does not establish universal educational accuracy or production readiness. The [verification report](verification.md) records the measured runs and remaining risks.

## Evidence boundaries

The worker retains per-objective source ranges and checks them against the original text, the executed scene's render manifest, the narration script and caption text. Missing passages fail the job before delivery. These are separate from the planner's coverage labels. A manifest is not a transcription of speech or proof that every pixel is readable. The offline report can sample actual frames with local Tesseract; OCR word recall is approximate and does not prove meaning.

E08 checks source locations without executing code. E10 tables are checked against independent Boolean operations and a narrow explicit input/output claim pattern. E11 checks supported univariate polynomials by coefficients; other expressions remain unverified. Numeric graphs check supplied points and ranges. General scientific claims, implicit dependencies, educational effectiveness, and semantic interpretations remain unverified.

Kokoro supplies predicted token durations. Captions use them only when the complete token text matches the source and intervals are monotonic and within the measured waveform. Otherwise captions fall back to proportional timing. Neither mode is acoustic word alignment. Final stream durations, caption bounds and audio levels are measured separately. Human listening and accessibility review remain necessary.

## Reproduce locally

Use Python 3.12 in `.venv312`, the existing local Kokoro model, FFmpeg/FFprobe and the Phase 9 dependencies. The optional OCR check uses the already installed local Tesseract. No live inference or model downloads are needed.

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.multimedia_demo --suite phase9 --case all --output storage/phase10_verified
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.multimedia_demo --suite quality --case all --output storage/phase10_lessons
.venv312/bin/python -m experiments.quality_report storage/phase10_verified --ocr
```

The quality suite expects explicit failures for contradictions, unsupported simulation, an incorrect gate claim and a missing prerequisite. Outputs, SQLite databases, contact sheets and metrics stay in ignored local storage. Use `/usr/bin/time -l` on macOS to record process-level CPU and memory observations; worker RSS excludes child processes.

## Structured gate lessons

For an explicit learning-objective checklist, the local planner maps supported gate objectives to their source sections. The checklist remains source metadata and is not narrated. The report records each item's source range and scene IDs. Unsupported or ambiguous mappings fail review.

Markdown pipe tables with a separator are parsed as data. The local visual renderer supports up to four readable columns and pages longer tables. For supported ideal Boolean gates, the E10 truth table drives a labeled gate diagram, signal states and the highlighted row. The planner checks the source table, supported Boolean expressions and all stated working rows. It requires complete working rows for the supported gate lesson format.

Gate definitions and expressions also show the ideal signal states. Equality and inequality detector examples compare equal and different bit pairs in the same panel, switching at the relevant caption cue when available. Expression narration preserves adjacent source explanation, and the panel uses canonical input order for row selection.

Captions use phrase boundaries and a bounded two-line safe area. Timing remains model-predicted or proportional; it is not acoustic word alignment. The gate diagram represents ideal logic, without physical propagation delays.

The local gate renderer draws a 960 × 540 signal dashboard at the scene frame rate. It traces input and output transitions, highlights the corresponding truth-table row, and uses a matching/different bit comparison for supported detector examples. Spoken input phrases anchor row changes to caption cues when available; otherwise the renderer spaces the stages evenly. The original source and objective mapping remain in the quality report. The renderer supports ideal NOT, AND, OR, NAND, NOR, XOR and XNOR gates, not physical circuits or arbitrary simulations. Other scenes retain their existing renderer and are scaled when joined to a gate scene.

Explicit equal/different output statements for XOR and XNOR are checked against the gate table. Boolean narration explains complement and OR notation for supported expressions. The animated signal path illustrates ideal logic; it does not model electrical propagation or glitches.

## Operations

The local worker remains single process. On restart it marks interrupted jobs failed and removes their identified temporary run and delivery directories. It does not resume work. Unidentified older temporary directories and uncommitted final videos require manual inspection. Do not run multiple backend instances against the same storage. The existing bounded subprocess and disk monitoring controls do not provide a security sandbox or a hard filesystem quota.
