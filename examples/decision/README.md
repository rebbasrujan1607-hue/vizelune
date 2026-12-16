# Reviewed decision cases

`cases.json` contains 28 manually authored scenarios: six each for programming, digital electronics, mathematics and general education, and four mixed-resource cases. The first three marked calibration cases informed the initial policy review; the other 25 form the evaluation set. `experiments/decision_cases.py` constructs synthetic Phase 3 inputs, including explicit example relationships and bounded capability inputs.

Each case specifies acceptable methods (`any`, at least one), mandatory methods (`required`), unsuitable methods (`forbid`), expected coverage and, when relevant, fallback behavior. Omitted constraints mean no extra case-specific restriction. `prereq` adds an explicit shared foundation that must precede the dependent concept; other cases have no prerequisite. The planner must obey its capability and resource constraints in every case. Alternative valid methods are permitted.

These are authored planning fixtures, not extracted documents or actual engine outputs. The cases do not measure educational effectiveness or general semantic reasoning.
