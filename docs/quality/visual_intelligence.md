# Universal visual intelligence activation

## Boundary audit

The previous frozen release had eight scenes, with only the second eclipse scene
using the universal compositor. `visual_boundary_audit.json` reconstructs the
deterministic planning boundary from the original release inputs. The normal E01
intake and E04/E06 planning retained source blocks; E05 did not supply an enriched
world model. E07 could execute existing adapters, but E12 received a universal
plan only when the explicit relationship parser produced a supported layout.
E16/E17 could still display and narrate source text, and E21/E22 checked structural
and media properties, which did not establish that the required illustration
was present. The limitation was primarily proposal generation, not the absence
of vector rendering. Existing specialized adapters remain preferred.

| Scene | Needed illustration | Extracted relation / decision | Fallback |
|---|---|---|---|
| Eclipse 1 | Sun, Earth and Moon alignment and shadow | No explicit relation | No proposal |
| Eclipse 2 | Shadow regions and partial passage | `contains`; containment accepted | Universal layout, partial source |
| Cache 1 | Reuse of recently accessed data | No explicit relation | No proposal |
| Cache 2 | Nearby versus scattered accesses | No explicit relation | No proposal |
| Morphology 1 | Word and meaningful parts | No explicit relation | No proposal |
| Morphology 2 | Segmentation of the example word | No explicit relation | No proposal |
| Trapezoid 1 | Parallel bases and perpendicular height | No explicit relation | No proposal |
| Trapezoid 2 | Matching shapes and area calculation | No explicit relation | No proposal |

The illustrations above are an educational reading of the source, not output
from a verified semantic simulator. The audit JSON records each exact source,
extracted entities, relations, available layouts and compiler result.

## Planning and execution

E04/E06 can now propose source-linked object geometry, connections, bounded
actions and narration anchors. The local Qwen worker selects source word spans;
the compiler resolves them to exact text, validates references and geometry,
and compiles to the existing E12 storyboard. It supports circles, rectangles,
diamonds, text, math, bounded polygons, paths and arrows. A polygon may morph
between corresponding bounded vertices. Links require source evidence and cannot
detach from moving nodes. The compiler never evaluates model-generated code or
SVG. E07 and the existing renderer, speech, synchronization and delivery paths
remain in use. A five-frame preview checks geometry and text layout, with one
bounded text-size correction. It does not verify the depicted claim.

The local worker uses the pinned pretrained Qwen environment and model, with
V5 disabled, offline model access, resource checks, two attempts per scene,
at most eight scenes and a ten-minute process limit. The worker is opt-in via
`VIZELUNE_LOCAL_VISUAL=1`; without the installed runtime the request fails
closed or uses a supported deterministic composition. Cancellation stops the
worker. Normal public requests cannot authorize paid inference. The existing
private, source-bound, single-use Luna grant has a `generative` variant with a
maximum reservation of $0.005; no grant was used for this evaluation.

When a model proposal cannot compile, the existing source relationship planner
is tried. A required visual with only partial deterministic source coverage is
rejected; unresolved model proposals do not become text slides. Text-only
decisions and the legacy fallback are explicitly marked unverified. Structured
source links and geometric validity do not prove factual correctness, useful
visual storytelling, or complete objective fulfillment. No model is trained or
downloaded by this workflow.

To reproduce the audit and local comparison from the repository root:

```sh
.venv312/bin/python -m experiments.audit_visual_boundary examples/universal_visual_release docs/quality/visual_boundary_audit.json
.venv312/bin/python -m experiments.visual_intelligence_evaluation examples/universal_visual_release --variant both
```

The second command requires the existing `.venv-veim-mlx` and pinned local
model on a supported Apple Silicon machine. It disables live AI and writes
private job data, reports, videos and contact sheets under
`storage/visual_intelligence/`. The script submits through the application job
API using an isolated SQLite database and storage directory. Run with
`--variant deterministic` to avoid local model execution.

To enable the same local planner for normal submissions:

```sh
VIZELUNE_ENABLE_LIVE_AI=0 VIZELUNE_LOCAL_VISUAL=1 .venv312/bin/python -m uvicorn backend.app.main:app
```

This is a private operator setting, not a public job parameter. It requires the
existing local model and runtime; it does not enable Luna or install anything.

## Frozen evaluation: result and limits

The [fingerprint](visual_intelligence_frozen.json) was created before choosing
the two inputs. Its 308 files cover code, tests and contracts. The inputs and
their hashes, exact recorded rejection categories and media metadata are in
[the results](visual_intelligence_results.json). The
[deterministic boundary audit](visual_intelligence_frozen_audit.json) shows
that all four scenes lacked an explicit relationship recognized by the parser.
No implementation changes were made in response to these inputs.

| Input | Deterministic | Local Qwen | Required demonstrations observed |
|---|---|---|---|
| Opportunity cost | Completed, 25.00 s; text only | Failed closed | 0/2 in either output |
| Surface tension | Completed, 24.47 s; text only | Failed closed | 0/2 in either output |

The four reviewed demonstrations were the choice and forgone alternative,
the worked study/work comparison, the water interface, and the needle with
surface force. The midpoint frames and render manifests showed text fragments
in the deterministic videos. Their four source/script/caption matches do not
establish visual fulfillment. Qwen produced no delivered video, so it earns
no visual fulfillment credit. These counts are a limited manual sample and
manifest review, not an expert assessment of the entire videos. Narration
quality and scientific accuracy were not independently assessed.

Both deterministic MP4s decode successfully as H.264/AAC, 1920×1080 at 30 fps.
The local model used eight bounded attempts, 7,170 prompt tokens and 3,459
generated tokens. It rejected source spans and other schema or geometry
violations. Some errors are recorded only as `schema_or_geometry`, so the
precise failing field cannot be recovered from the sanitized report. Neither
job produced an accepted model plan. This is a failed generalization result,
not evidence of autonomous creative intelligence.

The [offline fixture](visual_intelligence_fixture.json) and its two rendered
frames demonstrate that different validated object choices change actual
pixels. They are synthetic, not model output. A [pre-freeze development
run](visual_intelligence_results.json) did render two Qwen proposals, but its
sample showed weak labels and generic geometry. It used an earlier prompt and
is not a frozen acceptance result.

The opt-in path fails closed on rejected model proposals unless a supported
deterministic composition can be compiled. The default legacy path still
permits text-only output when no explicit requirement is detected. It cannot
reliably infer which implicit demonstrations are essential. This is a remaining
blocker for claiming complete educational fulfillment or general activation.
The compiler checks source spans, geometry and bounded actions, not the truth
of an illustration or the meaning of a relationship. Advanced Luna comparison
was not authorized and was not run.

No paid requests were made. Read-only ledger checks before and after showed
17 settled upgrade entries totaling $0.03277926 and the separate $0.00151125
uncertain reservation. The upgrade authorization has $0.06722074 unspent;
the historical reservation remains unchanged. Live access was disabled in the
evaluation process.

## Verification

Python 3.12: `.venv312/bin/python -m pytest -q` returned 533 passed, 3 skipped
and the existing Starlette TestClient deprecation warning. Frontend Vitest
returned 12 passed; ESLint, TypeScript and the production build passed.
Schema export checks, the visual catalog check, Python compilation, `pip check`
and `git diff --check` passed. `pip check` reported an unwritable pip cache.
The existing XOR job also completed: H.264/AAC, 1080p/30, 61.63 s, with five
checked gate tables. Its MP4 and both deterministic evaluation MP4s decoded
without FFmpeg errors. No full subjective review was performed.

Recheck the freeze with:

```sh
.venv312/bin/python -m experiments.freeze_visual_evaluation docs/quality/visual_intelligence_frozen.json --check
.venv312/bin/python -m experiments.visual_intelligence_evaluation examples/visual_intelligence_frozen --variant both
```

The second command repeats the evaluation without live AI. Preserve the frozen
implementation when comparing results; do not use these cases to tune it and
then describe them as unseen.
