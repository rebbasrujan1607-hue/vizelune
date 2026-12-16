# Phase 5 Decision Engine

The planner accepts a validated `DecisionInput` containing Phase 3 concepts, sources and assets plus authored structure, explicit constraints and a local dependency snapshot. Call `backend.app.decision.planner.plan(input)` from Python. It returns a `DecisionResult` with decisions, candidates, capability matches, a draft Phase 3 bundle, coverage, fallbacks, diagnostics and unresolved requirements. It does not call engines or expose an API.

## Responsibilities

| Module | Responsibility | Boundary |
|---|---|---|
| classifier | Collect multiple features and evidence from fields and authored annotations | No interpretation of arbitrary prose |
| complexity | Score bounded structural counts, code lines and math operators | Not a measure of learner ability |
| visualization | Decide required, beneficial, optional, unnecessary or unresolved | No automatic animation for definitions |
| strategy | Generate bounded combinations, filter and score | Heuristics, not probabilities |
| capabilities | Match exact operations against the reference or supplied runtime snapshot | No execution in the planner |
| coverage | Map content and objectives to planned scenes | No rendered or educational effectiveness claim |
| dependencies | Stable topological ordering of explicit edges | Related concepts do not create prerequisite edges |
| scene_planner | Group compatible simple concepts or split organized content; produce Phase 3 scenes | Content-driven timing, no measured duration |
| fallback | Consider allowed alternatives only with an authored preservation rationale | Otherwise record the missing requirement |
| validator | Check references, ownership, bindings, budgets and Phase 3 bundle consistency | Structural validity does not establish factual accuracy |

## Decisions and policy

The versioned policy is `shared/decision/policies/v1.json`. Weights must be finite, nonnegative and sum to one. The result records the policy version, a digest of its contents and the capability snapshot version. A supplied policy can adjust weights, complexity thresholds and method costs; it cannot upgrade capabilities, change their bindings or introduce fallback rules.

Classification uses structured definitions, code, mathematics, tables, references and explicit annotations. Missing evidence and unsupported characteristics are reported. Complexity adds saturated counts for relationships, prerequisites, objectives, parts, code, math, data, transitions and sources. Thresholds are 5 and 12. Advanced content is subdivided; intermediate content can split across three or more parts. Long text is split without truncation to respect screen limits. Independent introductory concepts can share a scene only with an explicit group and compatible methods and operations. An alternative topological sequence is returned when reversing the identifier tie break produces a distinct valid order.

Candidates include text and up to two additional optional methods, plus mandatory methods. Unsupported operations, missing inputs or dependencies, prohibited methods, contribution budgets and required visuals are checked before scoring. Relevance measures feature agreement, benefit rewards preferred representations, accuracy suitability discounts partial capabilities, coverage measures feature agreement across methods, and efficiency penalizes cost and extra methods. The weights are 30/25/20/15/10 percent. Ties use fewer methods, then lexical order. Scores are engineering heuristics, not probabilities. The initial policy was retained after reviewing the three calibration cases; the remaining 25 cases are reported separately.

The snapshot maps operations to existing E01–E24 contract bindings and records input, dependency and maturity limits. Authored readiness is an assertion from the caller, supplemented by bounded logic parameters, polynomial syntax trees, explicit diagram edges, numeric points and source references where applicable. Polynomial syntax is compared without evaluation; this does not prove mathematical correctness or that a future engine will succeed. E09 accepts only the exact built-in fixture; E10 models ideal logic, not physics. E02 PDF text and E17 local narration are partial; E18 timing is estimated. Local voice requires an explicit `en` or `en-US` language and short text. The available dependency names are supplied assumptions, not runtime probes.

Structured instructions can prefer, require or prohibit methods, request comparisons and preserve terms. Explicit prerequisites are always respected; no new prerequisites are inferred. Uninterpreted instruction references are retained for future semantic review. A requested comparison without supporting structured data remains unresolved.

Coverage identifies planned, partial, uncovered and unresolved content. Source references are retained in the draft bundle. Scene contributions describe future work; they contain no engine responses or measured assets. A structurally valid partial plan can still have unresolved requirements. Fallbacks require an allowed rule and an explicit assertion that the alternative preserves the objective; absent that evidence, no equivalence is claimed.

## Run locally

From the repository root:

```sh
.venv312/bin/python -m experiments.decision_demo
.venv312/bin/python -m experiments.decision_evaluate --output storage/experiments/decision/evaluation.json
.venv312/bin/python -m pytest -q tests/decision
```

The demo writes full synthetic input and decision JSON under ignored `storage/experiments/decision/demo/`. No video or engine output is generated. Use `--output PATH` to choose a different demo directory. See [reference cases](../../examples/decision/README.md) and [evaluation](evaluation.md).

## Future boundary

E04 can supply normalized concepts and E06 can consume the draft strategies and scenes. The Phase 6 [orchestrator](../orchestration/README.md) consumes these drafts and a shared capability snapshot. The planner itself does not execute engines, corrections or external model calls. Structural validity and planned coverage do not establish factual accuracy, teaching effectiveness or successful execution.
