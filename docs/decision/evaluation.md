# Phase 5 verification

## Reference evaluation

On Python 3.12.16, the evaluator ran 28 authored cases: 3 calibration and 25 evaluation. The initial weights were retained. Each case permits multiple methods; the evaluation below excludes calibration.

| Metric | Result | Definition |
|---|---:|---|
| Acceptable strategy | 25/25 | At least one selected method belongs to the case's acceptable set |
| Mandatory constraints | 25/25 | Required and prohibited methods and bundle diagnostics meet expectations |
| Expected coverage | 25/25 | Planned coverage or the specified partial outcome matches the case |
| Required planned objectives | 23/26 | Unique required concept/objective pairs with all mapped rows planned |
| Unsupported rejection | 4/4 | Requested unsupported operations are not represented by a matching contribution |
| Prerequisite ordering | 1/1 | All prerequisite scenes precede dependent scenes in the applicable case |
| Fallback suitability | 4/4 | Reviewed preservation or explicit unresolved fallback matches expectation |
| Unresolved detection | 3/3 | Cases requiring unresolved work report it |
| Unnecessary visualization | 0/3 | Cases marked visually unnecessary selected a visual method |
| Determinism | 25/25 | Repeated serialized decisions match |

Three objectives remain partial because physical simulation, unsupported mathematics and legacy Office extraction are unavailable. These are expected unresolved outcomes, not completed coverage. The fixture set is small and authored alongside the policy; agreement is not a measure of general reasoning or educational effectiveness.

The benchmark ran all 28 inputs five times (140 plans): median **0.592 ms**, maximum **4.810 ms**. A separate pass measured **186,439 bytes** peak Python allocations using tracemalloc. This excludes native memory and is not a throughput or production benchmark; timing varies with machine load.

## Demonstrations

The demo writes full inputs, candidates, rationale, capability matches, scene plans and coverage to ignored local JSON files.

| Case | Selection | Scenes | Rationale |
|---|---|---:|---|
| Uploaded code | Code first, walkthrough, text | 1 | Static reading replaces the unsupported trace; no uploaded code runs |
| Counter | Animation, diagram, text | 4 | Ordered states benefit from visual representation; ideal logic contribution is required |
| Function graph | Graph, mathematical reasoning, text | 1 | Supplied numeric points and polynomial structure support both views |
| Water cycle | Animation, diagram, text | 1 | Authored temporal and spatial relationships support a visual sequence |
| Image | Diagram, source illustration, text | 1 | Registered image and explicit relationships support the explanation |

These are plans, not executed engine outputs or generated videos. The examples include optional narration and estimated subtitles when English and the local dependencies are supplied.

## Reproduce

```sh
.venv312/bin/python -m experiments.decision_demo
.venv312/bin/python -m experiments.decision_evaluate --output storage/experiments/decision/evaluation.json
.venv312/bin/python -m pytest -q
.venv312/bin/python -m compileall -q backend tests experiments
.venv312/bin/python -m pip check
.venv312/bin/python -m backend.app.contracts.export_schemas --check
git diff --check
cd frontend
npm test -- --run
npm run lint
npm run build
```

The complete regression run additionally enabled the installed local media and speech experiments:

```sh
VIZELUNE_MEDIA_TESTS=1 VIZELUNE_KOKORO_MODEL="$PWD/storage/experiments/models/kokoro" .venv312/bin/python -m pytest -q
```

The full run passed **185 backend tests** (127 existing and 58 decision tests), with no skips and the existing Starlette HTTPX deprecation warning. Local browser access was needed for the render test; the restricted environment initially failed to launch it. The frontend passed **10 tests**; lint and the TypeScript production build passed. All 14 schema exports matched, compilation and dependency checks passed. Pip disabled its unwritable shared cache.

No paid APIs or external AI services were used. The existing HTTPX dependency was retained.

## Acceptance and limitations

- [x] Ten decision responsibilities, structured evidence, multiple methods and explainable scores.
- [x] Mandatory constraints, static capability matching, explicit fallback and unresolved outcomes.
- [x] Stable prerequisite ordering, alternate tie breaks and content driven scene subdivision.
- [x] Draft Phase 3 bundles validated for references and lifecycle; no engine execution evidence is fabricated.
- [x] Reference cases, demonstrations, deterministic repeat checks and local benchmarks executed.
- [x] Phase 2 API and UI, Phase 3 schemas and Phase 4 engine experiments preserved and regression tested.
- [x] V3.3 and E01–E24 retained; no external AI integration or paid expenditure.
- [x] Documentation and Git working tree reviewed; changes remain unstaged.
- [x] Final developer approval granted for Phase 5 closure.
- [ ] Phase 6 requires separate developer authorization.

The planner depends on authored structure and assertions of objective preservation. It cannot interpret arbitrary explanations or verify facts, teaching effectiveness, actual media quality or future execution. The static capability snapshot does not check the local runtime. Partial E02 and E17 support, trusted-only E09 execution, ideal E10 logic and estimated E18 timings remain limits. Short English narration is optional; long content is split for screen planning and may lack narration.

During verification, an unmapped mathematical input in the multistep fixture was explicitly mapped, blocked fallbacks were changed to report unresolved work, and duplicate diagram and flowchart candidates were excluded. The restricted environment could not launch the rendering browser; the same test and full suite passed with local browser access.

Future Phase 6 integration can consume the draft bundle's capabilities and dependency edges alongside unresolved requirements. Discovery, routing, scheduling and execution remain outside this phase. Phase 5 is approved for local closure.
