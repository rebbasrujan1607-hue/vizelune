# Approved architecture baseline: V3.3

## Product boundaries

- Mandatory pasted AI-generated explanation; optional PDFs, PPTs, notes, source code, diagrams and user instructions. No document-only generation mode.
- Conditional web research for knowledge gaps and verification, not general chatbot functionality.
- Existing photographic imagery comes exclusively from user-provided material; original programmatic diagrams and animations are permitted.
- Autonomous scene-level decisions, animation only when helpful, accurate supported simulations and code explanations, mind maps, professional narration and subtitles, synchronization, validation and complete video coverage without arbitrary duration restrictions.
- Cross-domain product. Java and Digital Electronics are technical experiments, not subject restrictions.
- No unapproved quizzes, avatars, standalone tools or general-purpose chat.

## Engine registry

| ID | Logical engine/controller | Candidate tools | Direct GPT assistance |
|---|---|---|---|
| E01 | Hybrid Input | React, TypeScript, FastAPI | No |
| E02 | Multimodal Processing | markdown-it-py, pypdf, python-pptx, Pillow, Tesseract | No |
| E03 | Knowledge Management | SQLite, SQLAlchemy | No |
| E04 | Intelligence Core | Python, Pydantic, model adapter | Primary for complex semantics |
| E05 | Knowledge Enrichment | Search API, HTTPX, Trafilatura | Conditional |
| E06 | AI Director | Custom scene planner | Conditional |
| E07 | Tool Orchestrator | Python registry and workflow controller | No |
| E08 | Code Intelligence | Tree-sitter, language-specific parsers | Conditional |
| E09 | Code Execution & Trace | Trusted fixtures initially, isolated runtimes later | No |
| E10 | Functional Simulation | Domain adapters | No |
| E11 | Mathematical Reasoning | SymPy, NumPy, SciPy | No |
| E12 | Advanced Animation | Remotion, SVG, Manim | No |
| E13 | Mind Map Generation | Graphviz, ELK.js | Conditional |
| E14 | Diagram & Graph Generation | SVG, D3.js, Matplotlib | No |
| E15 | Source Asset Processing | Pillow, pypdfium2, OpenCV | No |
| E16 | On-Screen Content | React, Shiki, KaTeX | No |
| E17 | Voiceover | Azure Speech / Kokoro, narration model | Primary for advanced script generation only |
| E18 | Subtitles | Timestamps, WhisperX as needed | No |
| E19 | Composition | Remotion, FFmpeg | No |
| E20 | Synchronization | Custom timeline | No |
| E21 | Quality Validation | Deterministic tests, Pydantic | Conditional |
| E22 | Correction Controller | Bounded Python workflow | Conditional |
| E23 | Rendering | Remotion, Chromium, FFmpeg | No |
| E24 | Delivery | FastAPI, local storage, HTML5 | No |

These are logical modules, not separate services. Dependency distribution: 2 primary language-model-assisted, 6 conditional, 16 without direct GPT dependency. Model IDs and quality must be confirmed at integration; no model is inherently guaranteed accurate.

## Model routing

Tier 0 (default): own algorithms and specialist tools. Tier 1: optional free models. Tier 2: economical paid language model. Tier 3: advanced paid reasoning model. Tier 4: reserved premium escalation. Tiers are alternatives, not mandatory stages. Initial paid candidates are Tiers 2 and 3 only, subject to approval and verification. All paid calls disabled in this starter (no provider integration exists).

## Deployment

Local-first modular monolith and a separate generation worker later. React/TypeScript/Vite, Python/FastAPI, SQLite, local storage and programmatic rendering. Keep provider credentials and user assets out of Git. Do not run arbitrary untrusted code until adequate sandboxing is implemented.

## Production workflow

Input → parse → scope and knowledge checks → conditional retrieval/research → teaching strategy → scene specification → selected engines → technical validation → narration/timing → visuals/subtitles → composition → validation/correction → rendering/delivery. All engines must expose supported capabilities and report unsupported operations instead of fabricating results.
