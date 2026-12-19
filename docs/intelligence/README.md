# Phase 8: Intelligence Core integration

E04 organizes the mandatory pasted explanation into source-linked concepts and objectives, then calls the existing E06 Decision Engine and Phase 3 scene contracts. `backend/app/intelligence/` is an internal planning boundary; it does not change the public job API or UI. E07 compilation is explicit and execution is a separate action.

## Workflow

1. Parse headings, paragraphs, fenced code, explicit definitions, examples and calculations into lossless source ranges. Retain the original input and optional instructions. An `Objective:` or `Learning objective:` line supplies an explicit objective; otherwise the planner proposes a structural objective from the block title. `Requires:` and `Prerequisite:` refer to uniquely named blocks. Unknown references, obvious opposing statements, incomplete fences and missing context are reported.
2. Select only supporting text explicitly linked to primary block offsets. Unselected material remains in the original input. Supporting material must already be available as text; unsupported files are never opened or extracted here. Free-form instructions are retained and marked for interpretation rather than silently applied.
3. Organize concepts using the existing contracts. E08 parses supported code syntax without executing it; E10 can derive ideal gate truth tables; E11 plans explicitly requested bounded polynomial operations. E13 records explicit prerequisite relationships and can prepare a requested mind map for a single explicit parent. E17 can prepare short, source-based English narration when the local capability is available. These are conditional, and no runtime behavior or physical timing is inferred.
4. For unresolved local findings, the Phase 7 router produces a proposed semantic task and model. A route is not permission to transmit. Optional synthetic fixtures pass through the existing provider adapter, structured output validation and budget service using an in-memory SDK stand-in and a temporary ledger. No network client is created. Model interpretations remain unverified annotations and do not erase unresolved findings.
5. E06 produces the existing strategy and scene bundle, including dependency and coverage reports. E21 checks source ranges, mapped content, objectives and contract consistency. E22 can restore one omitted exact source mapping and records a follow-up validation; a correction is resolved only if that check passes. These records use the existing validation and correction contracts.
6. `compile_intelligence` prepares supported E07 invocations from the plan, accepts separately authored operational inputs, and rejects unresolved plans or missing required inputs. It does not run workers. Execution still requires the existing `execute_plan` entry point and a current runtime snapshot.

The source is never silently truncated. The planning boundary accepts up to 200 primary blocks, with a 3,500-code-point block size and bounded supporting mappings. Inputs exceeding planning bounds retain their original text and return an unresolved finding. Long split blocks require review. These limits do not change the public input restrictions.

## Reproduce

```sh
.venv312/bin/python -m experiments.intelligence_demo
.venv312/bin/python -m pytest tests/intelligence -q
```

The five synthetic examples cover Java threads and code, digital logic, bounded mathematics, scientific explanations, and mixed input with selectively linked notes. Each reports source coverage and scene counts. Tests also compile examples and run local E07 screen, code-analysis and polynomial tasks in temporary directories. No paid inference is used.

| Example | Objectives planned | Scenes |
|---|---:|---:|
| Java threads | 3/3 | 3 |
| Digital logic | 3/3 | 3 |
| Mathematics | 3/3 | 3 |
| Science | 3/3 | 3 |
| Mixed with selected notes | 2/2 | 2 |

Verification on Python 3.12.16: 271 backend tests passed, including 35 Intelligence Core tests; 10 frontend tests passed. ESLint, TypeScript, production build, schema drift, compilation, dependency consistency and Git whitespace checks passed. The existing Starlette TestClient warning remains. The full local media suite required localhost access for Remotion; its initial sandbox run failed on a denied socket and the loopback-enabled rerun passed.

## Boundaries

- Structure and source consistency do not establish factual accuracy or educational effectiveness. The parser uses explicit markers and conservative heuristics; it cannot reliably infer arbitrary implicit objectives, dependencies, contradictions or intended meaning.
- Semantic fixtures do not demonstrate actual model access or quality. Enrichment is an unverified suggestion, not external evidence. Unresolved findings block execution compilation.
- Source-based narration is not a professionally authored script. Kokoro remains local and optional. No arbitrary code is executed; syntax analysis is not execution tracing. Polynomial support is limited to the existing bounded grammar.
- Some scene contributions require independently prepared operational inputs. Full multimedia integration, measured speech alignment and autonomous video generation remain outside this phase.
- The Phase 7 $0.00151125 reservation remains uncertain. No live inference, ledger reconciliation or budget increase occurred in Phase 8. See [the API checkpoint](../API_CHECKPOINT.md).
