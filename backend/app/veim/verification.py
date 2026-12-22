"""Optional bounded deterministic checks. They never execute supplied code."""
from .quality import EvidenceCheck
from ..intelligence.gate_lesson import expected_rows
from ..intelligence.director import stack_trace


def verify_gate(gate, rows):
    try:
        expected = expected_rows(gate)
    except KeyError:
        return EvidenceCheck(criterion="logical_consistency", state="unverified", evidence=["Unsupported gate."])
    if len(rows) > len(expected) or any(any(type(v) is not int or v not in (0, 1) for v in row) for row in rows):
        return EvidenceCheck(criterion="logical_consistency", state="failed", evidence=["Nonbinary row."])
    valid = sorted(tuple(row) for row in rows) == expected
    return EvidenceCheck(criterion="logical_consistency", state="passed" if valid else "failed",
                         evidence=["Compared complete table with the bounded gate definition."])


def verify_stack(source, claimed_states):
    trace = stack_trace(source) if len(source) <= 4000 else None
    if trace is None:
        return EvidenceCheck(criterion="code_execution_correctness", state="unverified",
                             evidence=["Outside the bounded static stack trace subset."])
    return EvidenceCheck(criterion="code_execution_correctness",
        state="passed" if trace.stacks == claimed_states else "failed",
        evidence=["Compared static list operations; no program was executed."])


def verify_math(expression, tree, operation, exact, value=None):
    """Reuse E11's independent coefficient checker on a bounded matching tree."""
    from pydantic import ValidationError
    from ..decision.prepared import MathInput
    from ..orchestration.math_validation import verify
    if operation not in ("simplify", "differentiate", "integrate", "evaluate"):
        return EvidenceCheck(criterion="mathematical_correctness", state="unverified",
                             evidence=["Operation outside the supported subset."])
    if not isinstance(exact, str) or len(exact) > 1000 or (
            operation == "evaluate" and (type(value) is not int or abs(value) > 10000)):
        return EvidenceCheck(criterion="mathematical_correctness", state="unverified",
                             evidence=["Result or evaluation value exceeds the bounded subset."])
    try:
        prepared = MathInput(expression=expression, tree=tree)
    except (ValidationError, ValueError):
        return EvidenceCheck(criterion="mathematical_correctness", state="unverified",
                             evidence=["Expression and bounded tree could not be validated."])
    try:
        checked = verify({"operation": operation, "tree": prepared.tree, "value": value}, {"exact": exact})
    except (ValueError, OverflowError):
        return EvidenceCheck(criterion="mathematical_correctness", state="failed",
                             evidence=["Result differs from the bounded coefficient check."])
    return EvidenceCheck(criterion="mathematical_correctness", state="passed" if checked else "unverified",
                         evidence=["Independent bounded coefficient comparison."])
