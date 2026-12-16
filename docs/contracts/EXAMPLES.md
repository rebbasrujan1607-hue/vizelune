# Synthetic contract examples

All files in examples/contracts are manually authored synthetic interchange fixtures. Their engine responses, evidence, assets, timings and corrections demonstrate contract shapes only. They are not results of running an engine, validating a real lesson or generating media. The bundle extension marks each fixture as synthetic.

| Fixture | Demonstration |
|---|---|
| java-multithreading.json | Thread prerequisites, code source lines, code trace and state diagram, code highlighting |
| digital-counter.json | Clock edge transitions, simulation specification and overlapping timing tracks |
| mathematical-function.json | Derivative expression, calculation report and graph requirements |
| scientific-process.json | Water cycle explanation, diagram and narration placement |
| mixed-resources.json | Document and image references, supplementary instructions and visual comparison |

Each bundle includes concepts, strategy, scene contributions, typed engine requests and synthetic responses, assets, timeline, a synthetic finding, a correction request and a passing follow-up record. Source and asset references are metadata only; no corresponding private files or generated media are included.

Run the examples and schema checks with `.venv312/bin/python -m pytest -q tests/contracts/test_examples.py tests/contracts/test_schema_exports.py`.
