# Phase 6: E07 tool orchestration

Completed and approved at experimental maturity. V3.3, Engine-First, LLM-on-Demand, the E01–E24 registry and contract version 1.0.0 remain in force. E07 is one logical engine with internal registry, resolution, compilation, dependency, scheduling, resource, execution, failure, retry, asset, validation and tracking responsibilities. No public API, database schema or UI changes are involved.

## Execution boundary

`shared/orchestration/capabilities.json` owns the capability and decision-operation definitions. The runtime registry probes only known local modules, binaries, packages and the configured local Kokoro model location. A snapshot hashes the catalog and availability; the planner can use it or the reference snapshot for historical evaluation. Installation does not imply experimental verification. Execution checks the live snapshot again. A missing tool makes the corresponding capability unavailable; E02 OCR is conditional on local Tesseract. The resolver selects the exact contract binding, records its rationale and rejects other capability IDs. There is currently one adapter per binding.

The compiler accepts a validated Phase 5 draft and explicitly supplied operational arguments. It checks scene/job ownership, required inputs, contract bindings and dependency links. It distinguishes order edges from data edges. Known output shapes are checked at compilation; nested values are validated at invocation. Missing inputs remain unresolved. The counter-specific layout transform uses authored positions and actual upstream counter and audio data; it does not infer a teaching strategy.

The scheduler uses `graphlib` and `asyncio`, with a default concurrency of two. Speech and rendering run exclusively. Each adapter calls an allowlisted Phase 4 implementation in a subprocess. The controller checks requests and responses, correlation, relevant output fields, signatures, sizes, provenance and hashes. E21 evaluates supplied deterministic checks. Structural validity does not establish factual accuracy or educational effectiveness.

Task states and attempts are recorded in a run manifest. Only explicitly transient failures are retryable, with bounded attempts and backoff. Recovery requires a matching reviewed Phase 5 alternative and a separately supplied standby task. It can satisfy an ordering edge after success; it cannot supply incompatible data to a data edge. A recovered run retains the original failure and is reported as partial. No E22 correction is performed.

## Capability coverage

All 18 registered capabilities across 17 Phase 4 engines were executed with synthetic inputs in the demonstrations. This verifies the adapters for these fixtures, not all possible inputs. The catalog records individual dependencies, timeouts, formats and restrictions.

| Engine | Executed capability | Boundary |
|---|---|---|
| E02 | Source inventory | Partial: bounded PDF/PPTX, text, images; extraction coverage incomplete |
| E03 | Knowledge index | Explicit concepts and source blocks |
| E08 | Code analysis | Syntax only, supported parsers |
| E09 | Code trace | Partial: exact built-in trusted fixture only |
| E10 | Simulation | Ideal Boolean logic and bounded counters, no physical simulation |
| E11 | Math calculation | Allowlisted bounded polynomial operations |
| E12 | Animation | Authored timed layers, short experimental renders |
| E13 | Mind map | Explicit rooted tree |
| E14 | Diagram and graph | Explicit nodes/edges or bounded numeric points |
| E15 | Source asset | Bounded raster inspection and transformation |
| E16 | Screen content | Escaped text, code, formula and tables |
| E17 | Local narration | Partial: short English; subjective quality unassessed |
| E18 | Subtitles | Estimated timing, SRT and VTT |
| E19 | Composition | Explicit resolved timeline and layers |
| E20 | Synchronization | Timeline and audio bounds; visual timing is not speech alignment |
| E21 | Validation | Supplied deterministic checks only |
| E23 | Rendering | Experimental local short scene rendering |

Unsupported operations, including physical simulation, unrestricted mathematics and legacy Office extraction, remain unsupported. No arbitrary uploaded program is executed.

## Reproduce

Use Python 3.12.16 in `.venv312`. Follow [Phase 4 setup](../engines/README.md) for the optional local tools, Node packages and Kokoro model. The model must already be present locally; no paid calls are made. From the repository root:

```sh
.venv312/bin/python -m experiments.orchestration_demo
.venv312/bin/python -m experiments.orchestration_adapters
.venv312/bin/python -m experiments.orchestration_benchmark --output storage/orchestration/benchmark-final.json
```

The demo uses authored counter knowledge, narration, gate parameters, diagram relationships and layout. The Decision Engine produces the draft strategy and scene plan. The compiler resolves these inputs into ten tasks. Generated run files stay in ignored `storage/orchestration/`; the demo saves `decision.json`, `execution_plan.json` and `manifest.json` alongside task outputs. Do not use the synthetic demo as an automatic interpretation of raw explanations.

The verified run `148e2f89-ab8f-4a68-a34c-889158991138` succeeded. Its dependency graph is:

```text
logic E10, screen E16, voice E17, diagram E14: independent
voice -> subtitles E18
logic + screen heading + voice -> animation E12
logic + screen heading + voice + subtitles + diagram + animation -> composition E19
composition + voice + subtitles -> synchronization E20
synchronization + logic + screen heading + voice + subtitles + diagram -> render E23
render + logic + voice + subtitles -> validation E21
```

The output is `storage/orchestration/148e2f89-ab8f-4a68-a34c-889158991138/tasks/req_render/1/9b476d65809645e4827eee8bea4ed0b2.mp4`. FFprobe reported H.264 640×360, 24 fps, AAC, 5.333333 seconds and 260,922 bytes. The run also produced WAV, SVG, HTML, animation MP4, SRT and VTT. E21 checked the render signature and video/audio streams, subtitle intervals and gate table. The output checks do not assess narration quality or factual correctness. Subtitle timing is estimated. Manifest asset paths are relative to the run directory.

### Scope of the counter demonstration

The authored explanation describes a two-bit counter advancing on clock edges and wrapping after three. E10 runs an ideal two-bit incrementing counter for four ticks (including the initial state) and separately produces the XOR truth table. The counter operation does not derive its next state from that XOR gate. E07 checks that reported states are within bounds; E21 compares the XOR truth table with the expected gate table, checks the MP4 signature and audio/video streams, and checks subtitle intervals against the narration duration. These checks do not prove the counter transition logic, wraparound, electrical timing or complete counter correctness.

The local run directory retains the decision, execution plan and manifest. The benchmark output is retained locally at `storage/orchestration/benchmark-final.json`. These generated files and media remain outside Git; the commands above reproduce fresh runs with new IDs. This guide retains the verification results and benchmark measurements in version control.

## Verification and measurements

Python 3.12.16: 204 backend tests passed (185 prior tests plus 19 orchestration tests), with the existing Starlette HTTPX TestClient deprecation warning. Fault injection tests cover transient retries, permanent failures, dependency blocking, independent continuation and reviewed fallback; the fallback adapter itself runs for real. A real worker timeout and unsafe trace rejection are also tested. Frontend: 10 tests passed; lint, TypeScript and build passed. Existing contract schema drift, Python compilation, dependency checks and Git whitespace checks were run. The Phase 5 reference evaluation remains 25/25 acceptable strategies and 23/26 required objectives planned; this is not universal reasoning accuracy.

The narrated run took 27.727 s, with peak task concurrency 2 and 1,855,608 bytes peak traced parent Python allocations. The local benchmark recorded registry 4.494 ms, decision 9.066 ms, compilation 7.798 ms and snapshot validation 2.927 ms. Eight equivalent adapter tasks took 2.381 s at concurrency 1 and 1.267 s at concurrency 2; peak traced parent allocations were 1,952,330 bytes. These are single local measurements including worker startup and I/O, not throughput guarantees. Tracemalloc excludes child processes and native allocations. Per-worker peak RSS is recorded separately in the manifest and excludes descendant processes. E11 additionally checks supported single-variable polynomial derivatives, integrals and evaluations using independently computed coefficients; other operations retain the engine's checks only.

## Limits and security

Default limits: 100 tasks, 2 concurrent tasks, 600 seconds per run, 1 GB run storage, 150 MB per file and 8 MB serialized worker results. Timeouts, process groups, CPU/file-size limits and bounded concurrency are enforced on the supported POSIX environment. Disk usage is polled and checked at publication; it is not a hard filesystem quota. The process group is killed on timeout/cancellation, including its ordinary descendants. No strict memory limit or OS security sandbox is provided. Tool availability checks establish presence, not full runtime health. Local trusted tools and the machine remain part of the trust boundary.

Sources are copied into run storage; original files are not modified. Generated assets are published only after provenance, path, size, signature and hash checks. These are not malware detection. Failed attempts are cleaned up; successful assets are retained. Manifests are atomically replaced, but durable crash recovery and resume are not implemented. Execution is local and developer controlled; there are no public asset routes or distributed workers. The underlying scene renderer has a 30-second scene bound, not a fixed total video duration. Multi-scene autonomous authoring, semantic interpretation, measured speech alignment and production multimedia quality remain unverified or unimplemented.

Phase 7 would need semantic interpretation of raw explanations, objective and relationship inference, narration authoring and selection of missing scene inputs. The existing deterministic planner requires structured knowledge and cannot infer those reliably. Any future model integration requires separate approval under [the API checkpoint](../API_CHECKPOINT.md). Paid API expenditure for Phase 6: zero.
