# Phase 3 contract overview

Vizelune V3.3 remains Engine-First, LLM-on-Demand. These seven specification families describe interchange data within the local modular application. They do not implement the Intelligence Core, routing, extraction, execution, generation, rendering, or correction algorithms.

Phase 3 is completed and approved for closure. Contract version 1.0.0, the 14 schemas and five synthetic examples were accepted. Phase 4 awaits separate authorization.

| Family | Python module | Responsibility |
|---|---|---|
| Concept | concepts | Knowledge, objectives, sources and relationships |
| Explanation strategy | strategies | Teaching methods, steps and coverage |
| Universal scene | scenes | Central scene requirements, contributions and plans |
| Engine communication | engines | Typed requests, responses, capabilities and failures |
| Multimedia asset | assets | Provenance and safe references to media or structured artifacts |
| Timeline | timelines | Integer timing, tracks, anchors and synchronization constraints |
| Validation and correction | validation | Evidence, findings, bounded correction and follow-up |

The ContractBundle in consistency joins these records for one job. A resolved bundle resolves references; it does not imply that any engine has run or that a video exists. Draft bundles may declare missing references explicitly. Resolved scenes and bundles cannot use draft declarations to bypass checks.

## Using the contracts

Parse a bundle with Pydantic, then check its relationships:

```python
from pathlib import Path
from backend.app.contracts.consistency import ContractBundle, validate_bundle

bundle = ContractBundle.model_validate_json(
    Path("examples/contracts/java-multithreading.json").read_text()
)
diagnostics = validate_bundle(bundle)
if diagnostics:
    raise ValueError([item.model_dump() for item in diagnostics])
```

Model validation checks individual fields, discriminated payloads and local invariants. Bundle validation checks ownership, references, cycles, matching requests and responses, and correction follow-up. Call both for an interconnected bundle. Neither proves factual accuracy or teaching quality.

## Export and verify

From the repository root, using Python 3.12:

```sh
.venv312/bin/python -m backend.app.contracts.export_schemas
.venv312/bin/python -m backend.app.contracts.export_schemas --check
.venv312/bin/python -m pytest -q
```

The exporter writes 14 Draft 2020-12 schemas to shared/schemas/v1. Use --output PATH to select another directory. The check mode compares bytes without writing. Pydantic is the schema source; do not edit exported files by hand. The test-only jsonschema package checks schema validity and examples independently. JSON Schema checks structure and discriminators; Python validators also enforce relationships, capability bindings, lifecycle rules and typed table cells that are not fully expressed in the exported schema.

The schemas are the language-independent interchange artifacts. TypeScript consumers can derive types from the schema's enums, required properties and discriminated unions; time values stay within the safe integer range. No frontend consumer or type generator is introduced in this phase. If one is needed later, generate types from these schemas rather than maintaining a second definition.

See [specifications](SPECIFICATIONS.md), [versioning](VERSIONING.md) and [examples](EXAMPLES.md). The existing public API, SQLite tables, locked UI and shared input limits are unchanged. Future integration must be separately approved.
