# Universal visual composition: bounded vertical slice

## Audit and integration

The normal application path remains E01 intake → E04 source planning → E06
decision and scene planning → E07 execution → E21 audit → delivery. This
extension composes some explicit source relationships without a topic adapter.
It does not provide universal subject understanding or verified knowledge.

| Responsibility | Existing behavior and change |
| --- | --- |
| E01 | Existing explanation and upload validation remain authoritative. Instructions are separate from source. |
| E04 | The existing planner splits source into bounded blocks. `semantic_world.py` extracts explicit affirmative relationships with exact offsets and stable entity IDs; it does not infer missing facts. |
| E05 | Existing source selection and optional structured assistance remain available. This change adds no trusted retrieval source or automatic enrichment; unsupported short requests still need verified content. |
| E06 | `universal_planner.py` chooses a source-bound composition when no checked domain adapter applies. It can use typed private director choices, including spatial placement; local rules otherwise select the layout. |
| E07 | Existing task compilation and orchestration execute the storyboard. No new logical engine or public paid route is introduced. |
| E12 | `universal_visual.py` compiles bounded objects, groups and actions into existing cinematic tracks. The vector renderer supplies the preview and final frames. |
| E16–E17 | Existing script and local speech paths remain in use. Text in a visual is copied from source; narration is not independently verified for completeness. |
| E20 | Existing frame scheduling and segment timing remain in use. Animation timing is normalized to a scene, not aligned to speech words. |
| E21–E22 | Existing audits check source links and media manifests. The visual path also samples geometry and permits one text-size correction before rejecting a failed preview. These are not factual or perceptual checks; the correction is local to rendering, not a new E22 semantic repair. |

Previously, generic passages fell back to source excerpts and fixed layouts;
the richer motion path depended on a gate, line or trace recognizer. This path
adds explicit relationship composition while retaining those specialized
adapters. It cannot infer a physical mechanism from an unverified sentence.

## Language and trust boundary

The versioned schemas and catalog are in [contracts](../contracts/). The
canonical types are `UniversalScene`, `SemanticWorld` and
`UniversalDirectorBrief`. The catalog and schemas can be checked with:

```sh
.venv312/bin/python -m backend.app.intelligence.universal_catalog --check
```

The scene uses a 960×540 logical canvas. Objects have persistent IDs, a
bounded position, size, layer, palette and optional parent. Supported shapes
are points, circles, rectangles, polygons, paths, arrows, text, math text and
groups. Path vertices are normalized; morphs require matching vertices.
Groups can transform their children. Actions have bounded intervals and
parameters: create/remove, move/rearrange, rotate, scale, transform, fade,
highlight, connect/disconnect, duplicate, fill/drain, color/state and reveal.
Color/state changes use the two allowed palette tones. Connection actions
reveal or hide a declared path. Camera keyframes and narration anchors are
bounded; current automatic scenes use a fixed camera and scene-relative time.
Adjacent scenes can reuse source identities and make small movements.
Automatically composed views are labeled as conceptual source claims.
Correlation and comparison links are undirected; causal and dependency links
can be directional.

The trusted component constructors also build bounded tables, ordered
collections, inert code displays and graphs from supplied numeric samples.
They are available for composition, not automatically inferred from prose.
Math labels are plain text, not a general typesetting system. Images remain
behind the existing approved asset path; the language accepts no file paths,
SVG markup, executable expressions or scripts.

The source extractor recognizes a small affirmative grammar for containment,
cause, transfer, transformation, comparison, covariation and dependency.
It retains exact source spans and counts unrepresented sentences. Scene
evidence is explicitly `source_asserted`: it does not verify a claim.
Only a small number of entities and relationships fit a scene. Unrecognized
or complex material can still take the existing generic path; a completed
video is not proof that all its content was visually demonstrated.

The optional private director can choose among eligible layouts, object
glyphs, a focus relationship and animation. For causal/dependency scenes it
can propose normalized spatial positions. References, spacing and link
constraints are checked before compilation. It cannot introduce facts or
code. The exact-source, single-use grant and ledger are still required for
any live request. Offline mocked responses exercise this path; they are not
evidence of live model quality.

## Reproduction and evaluation

```sh
.venv312/bin/python -m experiments.freeze_visual_evaluation docs/quality/universal_visual_frozen.json --check
.venv312/bin/python -m experiments.universal_visual_evaluation examples/universal_visual_release --frames
.venv312/bin/python -m backend.app.contracts.export_schemas --check
```

The evaluation posts ordinary explanations to the local job API with live AI
disabled. Each run writes videos, reports, scene tracks and reconstructed
specifications under ignored `storage/universal_visual/<run-id>/`. The runner
checks reconstructed tracks against the normal planner. Contact sheets sample
scene frames; they do not verify visual meaning or listening quality.
The frozen manifest covers source, tests and contracts; evaluation inputs were
selected after freezing. Do not change the implementation in response to the
frozen cases and still describe them as held out.

An earlier frozen diagnostic run exposed a general issue: mixed relationship
diagrams could draw covariation as a causal arrow. The compiler now uses
undirected links for comparison and covariation, with a regression test.
Conceptual source labels were also added before the release freeze. The first
run is development evidence, not the release holdout.

## Release evaluation

The frozen release run is `storage/universal_visual/b878a048-c9cc-4fd7-a8d2-204209e9e157/`.
All four jobs completed and produced playable H.264/AAC at 1920×1080, 30 fps.
The inputs are in `examples/universal_visual_release/`. Scene JSON files
contain the actual compiled tracks; the example [scene](universal_visual_example_scene.json)
shows the one new composition and its source spans.

| Video | Duration | Job wall time | New compositor | Matched manifest/script rows |
| --- | ---: | ---: | ---: | ---: |
| `astronomy.mp4` | 21.30 s | 27.25 s | 1/2 scenes | 2/2 |
| `computing.mp4` | 24.30 s | 31.33 s | 0/2 scenes | 2/2 |
| `language.mp4` | 21.13 s | 28.25 s | 0/2 scenes | 2/2 |
| `mathematics.mp4` | 20.60 s | 27.29 s | 0/2 scenes | 2/2 |

The astronomy composition used seven objects and six actions for one
containment relation. Its world also recorded two unrepresented sentences.
The other scenes used legacy layouts. The sampled contact sheets show
fragmented text in computing, language and mathematics, and no actual eclipse
geometry in astronomy. These results do **not** establish the requested
cross-domain educational or visual quality. Matching manifest/script rows is
not evidence of actual objective fulfillment.

The one new scene passed five 480×270 geometry previews with zero corrections
and no reported geometry issues; text layout was sampled at 41 positions.
No semantic pixel, speech comprehension or subjective teaching review was
performed. The run recorded 172.24 child CPU seconds and a maximum child RSS
of 2,229,469,184 bytes. That RSS is the maximum for one child, not aggregate
system memory. Execution took 24.81–28.20 seconds per job; timings are local
observations, not a performance guarantee.

The diagnostic run in
`storage/universal_visual/608d8096-ff84-42bc-a98d-a73814c58d03/` used the
earlier compiler: 3/12 scenes used the new compositor across biology,
chemistry, economics and mechanics. It exposed the correlation-arrow issue
above. These different inputs do not support a before/after quality score.

## Regression and financial evidence

Python 3.12: 521 backend tests passed, 3 skipped, with the existing Starlette
TestClient deprecation warning. Two skips require explicit local rendering or
model configuration; the third requires scikit-learn. Frontend: 12 tests
passed. ESLint, TypeScript, production build, Python compilation, dependency
consistency, both schema drift checks, independent Draft 2020-12 schema
validation, the freeze check and Git whitespace checks passed.
FFmpeg decoded both video and audio for all four release videos and the XOR
rerun with `-xerror`.

The normal XOR fixture with its instructions produced a 61.63-second H.264/AAC
video and five passing ideal-gate checks. The release rerun is in
`storage/universal_visual/xor-regression-577f459a-e354-4d66-92e6-4babddd10a43/`;
it also produced 61.63 seconds of video with five passing gate checks.

No live inference was requested. The private grant and live flag were absent
or disabled; the director was tested with offline responses only. The ledger
was read without modification: $0.03277926 settled for the cinematic scope,
$0.00174417 for the product-first phase, and the separate $0.00151125
historical reservation remains uncertain. New API expenditure: $0.
These are local ledger estimates, not provider invoice verification.

## Remaining gaps

The visual language is more expressive than the automatic planner. The planner
does not derive general physical models, geometry, code traces or mathematical
proofs from unfamiliar prose. It recognizes a narrow relationship grammar
and rejects some combinations; existing text fallback remains. It cannot
automatically select the table, graph or code constructors for arbitrary
content. Source assertions lack independent factual verification. Source
coverage does not establish narration or visual fulfillment, and no new
verified enrichment source is available for short requests.

The private director can choose from bounded layouts and placements, but it
cannot yet compose arbitrary primitive programs or establish a reliable live
semantic contribution. Preview checks geometry, not teaching meaning. Full
cross-domain visual acceptance and semantic validation remain open. The
approved UI, public contracts, V3.3 and E01–E24 remain unchanged.
