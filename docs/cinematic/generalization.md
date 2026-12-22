# Post Test 1 architecture generalization

V3.3, E01–E24, contract version 1.0.0 and the approved UI remain unchanged.
This is an experimental capability, not a new approval of video quality.

## Audit

| Classification | Evidence | Disposition |
|---|---|---|
| Universal | `intelligence/workflow.py`, `decision/planner.py`: source references, capability selection, prerequisites and coverage | Retained; E04 now exposes structural learning profiles. |
| Universal | `intelligence/cinematic.py`, `engines/cinematic_state.py`: typed paths, poses, camera, identities and frame evaluation | Reused for source bound composition; no executable model output. |
| Domain specific | `gate_lesson.py`: canonical tables and Boolean expression checks; `director.py`: bounded linear and stack recognition | Retained; a single named gate can now use checked visuals without a checklist. |
| Domain specific | `logic_scene.py`: reusable gate, signal, table and XOR circuit compositions | Uses canonical state for each gate. XOR circuit expansion is specialized; other gates use the supported symbol and expression. |
| XOR specific | `creative_contract.py`: original authored scene topology and the XOR sum of products | Retained for replay of the accepted artifact; compiler also accepts other verified gate symbols and formulas. |
| Experimental | `creative_layout.py`: fixed circuit slots, staged choreography and comparison narration repair | Kept for the original artifact only; these are not general planning rules. |
| Workaround | `creative_contract.py`: topic checklist and ordered XOR source grouping | Isolated to legacy authored replay. General direction validates source references rather than XOR topics. |
| Obsolete for new scenes | Earlier fixed gate layouts in `cinematic.py` and advice that only modified existing templates | Kept for backward compatibility. New gate scenes use the reusable logic adapter. |

The prior live direction selected five scenes, but its topology, routing and
narration required local correction. Fixed topic names, row indices, formula
text, circuit slots, palette, animation timing and cue phrases were in the
legacy compiler and correction code. The palette remains a design token;
canonical Boolean tables and known gate topology remain legitimate domain
knowledge. The new path does not infer arbitrary circuit behavior.

## Data flow

1. E04 retains source ranges and produces profiles from structured concepts,
   explicit evidence, estimated complexity and source cues. Subject hints and
   inferred teaching goals are structural suggestions; unknown prerequisites
   remain unknown.
2. E06 selects a verified domain adapter when available. Otherwise it can
   compile source excerpts as progressive labels, comparison views, sequences
   or relationships. Generic narration retains the full source script.
3. `creative_service.py` prepares a selective, bounded source catalog for the
   existing Phase 7 service. Luna is opt in and requires an explicit digest
   bound, single use authorization. No public request enables paid inference.
   `generate_with_direction` passes the validated result to the existing runner;
   the default path stays local.
   The grouped contract can choose boundaries for adjacent independent generic
   concepts; verified domain scenes remain separate. Requests exceeding context
   limits fail instead of truncating.
4. `general_direction.py` validates source order, exact visual excerpts,
   object identities and timing. The compiler turns typed choices into trusted
   E12 objects. E07 executes the same task graph and existing renderer. The
   specialized adapter can retain authored geometry while applying bounded
   guidance to framing, emphasis, transitions and keyframe timing.
5. E21 records source and script evidence, domain checks, layout samples and
   timing. The cross subject rubric in `quality_standards.py` distinguishes
   structural evidence from unverified educational and aesthetic judgments.
   Optional Luna review is advisory. Narration changes require explicitly
   reviewed edits; source and verified logical states cannot be replaced.

## Evidence from XOR

The previous accepted local video is the five scene reference in
`storage/cinematic_review/creative_v2/videos/b89d3261-6220-4c36-83c7-548cc5f48276/video.mp4`.
The guided replay retains its specialized composition and uses genuine Luna
choices in all five scenes. The five groups contain 3, 1, 1, 4 and 1 source
blocks. Timing or object emphasis changed in scenes 1, 3, 4 and 5; framing
changed in scenes 2, 3, 4 and 5. Transition choices also changed. The source
matched text review suggested clarifying two instances of "stays one"; the
reviewed replay changes those phrases while retaining the verified cues. An
initial longer edit exceeded the existing 30 second scene bound. The final
shorter wording rendered successfully without changing the bound.
This does not establish a new subjective score.

The general compiler also produced a separate ten scene candidate. Sampled
frames showed more repetition and weaker construction continuity than the
authored replay. It is not evidence of equal quality. The guided replay is the
recommended review artifact. The default local gate path uses reusable
compositions, but does not automatically reproduce the hand corrected authored
scene groupings.

## Local artifacts and reproduction

All media and direction records are ignored by Git. Use the existing saved
source and settled direction; the following commands do not call a provider.

```sh
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.general_creative_director \
  --source-job 83273bbb-9ec9-45d9-8b14-eaf4ec3de8b9 \
  --render --preserve-authored --reviewed-narration
env -u OPENAI_API_KEY VIZELUNE_ENABLE_LIVE_AI=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv312/bin/python -m experiments.generalization_regression --render
```

The final guided output is
`storage/general_creative_review/videos/c3d71aad-9b6c-4574-a91c-de2e22c21814/video.mp4`;
its contact sheet is `storage/general_creative_review/final-contact-sheet.png`.
It is 1920×1080, 30 fps, H.264/AAC, 85.27 seconds. Rendering took 84.56 seconds;
the peak reported worker RSS was 121,733,120 bytes (not total system memory).
Decoded-frame verification sampled 11 frames and passed 32 signal checks.
These checks do not establish visual or spoken quality. Other candidate outputs
and local regression renders remain under `storage/general_creative_review/`.
The independent local regressions are under `storage/general_creative_review/regressions/`.
The saved direction and review contain source material and must remain private.
The live flags require new single use ledger approvals; do not rerun them to
reproduce media.

## Financial controls

All requests used `gpt-6-luna` through the existing Responses adapter with
storage disabled, no tools and no SDK retries. Prices were checked against the
[official model page](https://developers.openai.com/api/docs/models/gpt-6-luna).
Reasoning tokens are included in output. Most input tokens in these requests
were cache writes, priced at the ledger's conservative write rate. Costs are
usage estimates, not invoices.

| Attempt | Input | Output | Reasoning | Reconciled USD |
|---|---:|---:|---:|---:|
| Initial structure, rejected | 3388 | 1848 | 1256 | 0.00177055 |
| Corrected compact direction | 3076 | 628 | 135 | 0.00108255 |
| Text review | 1428 | 1054 | 913 | 0.00088355 |

New spend: $0.00373665. Upgrade total: $0.02885635; remaining under the
$0.10 cap: $0.07114365. The separate $0.00151125 uncertain reservation remains
unsettled and counted globally. No live setting is persisted or enabled by
default. One permission review timed out before process creation; ledger
inspection confirmed no request before the permitted retry of the process launch.

## Limits

The review is text only and does not validate speech, decoded images or factual
truth. Generic labels are excerpts, not a proof that the full objective is
visually explained. Grouping requires independent scenes and bounded scripts;
supporting files and graph scenes remain outside the creative service. Domain
adapters cover only recognized gates, bounded affine formulas and stack traces.
Source interpretation, accessibility, subjective narration and aesthetic quality
still require independent review. Timing is segment based. No arbitrary code,
new graphics framework, public paid route or Test 2 workflow was introduced.
