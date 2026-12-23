"""Experimental bounded state traces. Data only; source lines are never executed."""
from copy import deepcopy
from typing import Annotated, Literal

from pydantic import Field, model_validator
from ..contracts.common import Model

Index = Annotated[int, Field(strict=True, ge=0, le=12)]
Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,15}$")]


class Element(Model):
    id: Name
    value: Annotated[int, Field(strict=True, ge=-999, le=999)]


class Step(Model):
    op: Literal["compare", "swap", "move", "range", "highlight", "found", "derive"]
    line: Annotated[int, Field(strict=True, ge=0, le=19)]
    indices: list[Index] = Field(default_factory=list, max_length=2)
    pointer: Name | None = None
    bounds: tuple[Annotated[int, Field(strict=True, ge=0, le=12)], Annotated[int, Field(strict=True, ge=0, le=12)]] | None = None
    result: Literal["less", "equal", "greater"] | None = None
    external: bool = False
    arithmetic: Literal["add", "multiply"] | None = None
    operand: Annotated[int, Field(strict=True, ge=-99, le=99)] | None = None

    @model_validator(mode="after")
    def shape(self):
        if self.external and self.op != "compare":
            raise ValueError("Only comparisons can use an external value")
        if (self.arithmetic is not None and self.operand is not None) != (self.op == "derive") or (
            self.op != "derive" and (self.arithmetic is not None or self.operand is not None)
        ):
            raise ValueError("Invalid arithmetic fields")
        expected = {"compare": (1 if self.external else 2, False, False, True), "swap": (2, False, False, False),
                    "move": (1, True, False, False), "range": (0, False, True, False),
                    "highlight": (0, False, False, False), "found": (1, False, False, False),
                    "derive": (2, False, False, False)}[self.op]
        if (len(self.indices), self.pointer is not None, self.bounds is not None, self.result is not None) != expected:
            raise ValueError("Invalid operation fields")
        return self


class Trace(Model):
    version: Literal["1.0.0"] = "1.0.0"
    title: str = Field(min_length=1, max_length=48)
    elements: list[Element] = Field(min_length=1, max_length=12)
    pointers: dict[Name, Index] = Field(default_factory=dict, max_length=3)
    source_lines: list[Annotated[str, Field(max_length=52)]] = Field(min_length=1, max_length=20)
    steps: list[Step] = Field(min_length=1, max_length=100)
    target: Annotated[int, Field(strict=True, ge=-999, le=999)] | None = None
    inactive_state: Literal["inactive", "sorted", "consumed"] = "inactive"
    defined_prefix: Annotated[int, Field(strict=True, ge=1, le=12)] | None = None

    @model_validator(mode="after")
    def verify(self):
        replay(self)
        return self


def replay(trace):
    """Return authoritative snapshots and scoped operation counts; never run source."""
    ids = [e.id for e in trace.elements]
    if len(set(ids)) != len(ids):
        raise ValueError("Element IDs must be unique")
    elements = list(trace.elements)
    pointers = dict(trace.pointers)
    n = len(elements)
    if trace.defined_prefix is not None and trace.defined_prefix > n:
        raise ValueError("Defined prefix exceeds element count")
    defined = set(ids[:trace.defined_prefix] if trace.defined_prefix is not None else ids)
    if any(i > n for i in pointers.values()):
        raise ValueError("Initial pointer out of range")
    active, counts, states = (0, trace.defined_prefix or n), {}, []
    found, last_equal = None, None
    def snapshot(line, op, indices=(), result=None, reason="Start with the supplied values."):
        states.append({"ids": [e.id for e in elements], "values": [e.value for e in elements],
                       "pointers": dict(pointers), "active": list(active), "line": line,
                       "op": op, "indices": list(indices), "result": result, "counts": dict(counts),
                       "target": trace.target, "found": found, "inactive_state": trace.inactive_state,
                       "defined_ids": sorted(defined),
                       "reason": reason})
    snapshot(0, "start")
    for step in trace.steps:
        if step.line >= len(trace.source_lines) or any(i > n if step.op == "move" else i >= n for i in step.indices):
            raise ValueError("Step index or source line out of range")
        reason = ""
        if step.op not in ("compare", "found"):
            last_equal = None
        if step.op == "compare":
            if any(elements[i].id not in defined for i in step.indices):
                raise ValueError("Cannot compare an undefined value")
            if step.external and trace.target is None:
                raise ValueError("External comparison requires a target")
            a = elements[step.indices[0]].value
            b = trace.target if step.external else elements[step.indices[1]].value
            actual = "less" if a < b else "greater" if a > b else "equal"
            if actual != step.result:
                raise ValueError("Comparison contradicts current values")
            last_equal = step.indices[0] if step.external and actual == "equal" else None
            relation = {"less":"is less than", "equal":"equals", "greater":"is greater than"}[actual]
            reason = f"Compare the values: {a} {relation} {b}."
        elif step.op == "swap":
            a, b = step.indices
            elements[a], elements[b] = elements[b], elements[a]
            reason = f"Swap positions {a} and {b} to move the selected value."
        elif step.op == "move":
            if step.pointer not in pointers:
                raise ValueError("Unknown pointer")
            pointers[step.pointer] = step.indices[0]
            reason = f"Move {step.pointer} to position {step.indices[0]}."
        elif step.op == "range":
            lo, hi = step.bounds
            if type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi <= n:
                raise ValueError("Invalid half-open active range")
            active = (lo, hi)
            explanation = {"sorted":"Positions before the range are now in the sorted prefix.",
                           "consumed":"Positions before the range have been consumed.",
                           "inactive":"Only these positions are currently available for the next step."}[trace.inactive_state]
            reason = f"The active range is now positions {lo} to {hi} (end excluded). {explanation}"
        elif step.op == "found":
            if last_equal != step.indices[0]:
                raise ValueError("A found position requires a preceding matching comparison")
            found = step.indices[0]
            last_equal = None
            reason = f"The comparison found the target at position {found}."
        elif step.op == "derive":
            dest, src = step.indices
            if dest == src or elements[src].id not in defined:
                raise ValueError("Derived position must differ from its source")
            value = elements[src].value + step.operand if step.arithmetic == "add" else elements[src].value * step.operand
            if not -999 <= value <= 999:
                raise ValueError("Derived value is outside the trace bounds")
            elements[dest] = Element(id=elements[dest].id, value=value)
            defined.add(elements[dest].id)
            action = (f"Add {step.operand} to the value at position {src}" if step.arithmetic == "add" else
                      f"Multiply the value at position {src} by {step.operand}")
            reason = f"{action} to obtain {value} at position {dest}."
        else:
            reason = "Inspect the value at the current position."
        counts[step.op] = counts.get(step.op, 0) + 1
        snapshot(step.line, step.op, step.indices, step.result, reason)
    return states


def correct_comparison(raw, index):
    """E22: propose one bounded comparison correction, then revalidate the trace.

    A rendered result still needs E21 validation. No other field is changed.
    """
    data = deepcopy(raw)
    if type(index) is not int or not 0 <= index < len(data.get("steps", [])):
        raise ValueError("Invalid correction index")
    step = Step.model_validate(data["steps"][index])
    if step.op != "compare":
        raise ValueError("Only comparison results can be corrected")
    prefix = {**data, "steps": data["steps"][:index] or [{"op": "highlight", "line": 0}]}
    state = replay(Trace.model_validate(prefix))[-1]
    if any(i >= len(state["values"]) for i in step.indices):
        raise ValueError("Invalid comparison indices")
    a = state["values"][step.indices[0]]
    b = data.get("target") if step.external else state["values"][step.indices[1]]
    if b is None:
        raise ValueError("External comparison requires a target")
    result = "less" if a < b else "greater" if a > b else "equal"
    data["steps"][index]["result"] = result
    corrected = Trace.model_validate(data)
    return corrected, {"step": index, "before": step.result, "after": result,
                       "status": "requires_render_validation"}
