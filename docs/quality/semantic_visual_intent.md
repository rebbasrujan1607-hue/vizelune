# Semantic Visual Intent 1.0.0

## Boundary

E04/E06 can supply an optional private `semantic_intent` on a relationship
direction. E12 compiles it to the existing `UniversalScene` and storyboard.
The normal public request, UI, specialized domain adapters, E07 and engine
registry are unchanged. No model is called by the public job route. A conflicting
checked domain adapter takes precedence by rejecting the direction.

The versioned contract is `backend/app/intelligence/semantic_visual_intent.py`.
Its [JSON Schema](../contracts/semantic-visual-intent-v1.schema.json) and
`intent_catalog()` describe the model-facing surface.
An intent contains entities, relationships, visual instances, flat groups,
actions, connections, objectives, narration, narration evidence and optional
cues. It distinguishes conceptual illustration from verified simulation; the
general compiler rejects the latter. Unresolved requirements block compilation.

## Evidence and identity

`passages_for` deterministically splits the source and assigns IDs using the
source ID, exact offsets and text. A reference names a passage and a quoted
term; an explicit occurrence disambiguates repetition within that passage.
Changing source text changes affected IDs. An entity ID is independent of its
display label and visual instance ID. Several instances may represent one
entity. The existing storyboard names text tracks using the final underscore
segment of the instance ID; use distinct final segments for instances of the
same entity. Collisions are rejected. Exact case differences are resolved to
original source spans.

A different display label needs an independently supplied `ReviewedAlias`.
The model cannot grant itself that review. A relationship must match the
existing explicit affirmative source grammar or an externally supplied
`ReviewedRelation` with matching endpoints, kind and passages. Multi-passage
evidence is supported by that review path; co-occurrence and similarity alone
do not establish entailment. Simple explicit negation is rejected. Neither
source entailment nor source text establishes real-world truth.

Narration must match the cited complete passages in order, or a separately
supplied `ReviewedNarration`. This intentionally rejects unreviewed paraphrases.
The local experiment does not supply reviews. Objective references and required
motion are checked structurally; this is not a measurement of what a viewer
learns. The storyboard retains the full source as unrepresented for semantic
coverage purposes.

## Geometry and execution

Placement uses named zones, relative alignment and spacing, or an explicitly
declared canvas or inset percentage space. Widths and text bounds are bounded
and measured locally. `normalized_box` uses [-1, 1]; `unit_box` uses [0, 1]
and is converted explicitly. Invalid points are rejected, never clipped.
Polygon morphs require matching vertices and sampled simple outlines.
Straight connections attach to the current closed outline at each rendered
frame, including during supported moves, scales and morphs. Open paths can
morph but cannot be connection endpoints. Flat groups support movement to a
named zone. Repeated state changes of the same kind are rejected.

The compiler samples 64 times for bounds, text/object overlap and connector
crossings. It can try at most two alternative named placements for an
explicitly automatic object. Repairs change only placement, and the audit
records them. Other errors are classified as mechanical, evidence unresolved,
semantic contradiction, unsupported, geometry or educational incomplete.
Sampling is not a proof of collision freedom at every instant; straight
connectors do not route around obstacles. Existing preview checks still run.

## Reproduction

```sh
.venv312/bin/python -m pytest -q tests/intelligence/test_semantic_visual_intent.py
.venv312/bin/python -m experiments.semantic_visual_replay --output docs/quality/semantic_visual_replay.json
.venv312/bin/python -m experiments.semantic_visual_qwen --check-freeze
.venv312/bin/python -m experiments.semantic_visual_qwen --diagnostics --render
.venv312/bin/python -m experiments.semantic_visual_qwen --frozen-input examples/semantic_visual_frozen/watershed.json --render
```

The last two commands require the existing pinned local MLX model and Kokoro
assets. They make no paid requests and perform one generation per input.
The frozen manifest covers the implementation and test files; the new example
was selected after the manifest was created. Do not retune against it.
Raw local outputs and rendered media are stored under `storage/semantic_visual/`.

Legacy replay is conservative: a typed relationship is inferred only from a
unique explicit source grammar match consistent with the original directed
link. Unknown link meaning, ambiguous identities, invalid legacy coordinates,
missing motion and unreviewed narration remain unresolved. Original proposals
are preserved in [the prior evidence](controlled_visual_evidence.json) and
[Qwen captures](controlled_visual_qwen_proposals.json).
