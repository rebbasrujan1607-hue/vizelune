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
    op: Literal["compare", "swap", "move", "range", "highlight"]
    line: Annotated[int, Field(strict=True, ge=0, le=19)]
    indices: list[Index] = Field(default_factory=list, max_length=2)
    pointer: Name | None = None
    bounds: tuple[Annotated[int, Field(strict=True, ge=0, le=12)], Annotated[int, Field(strict=True, ge=0, le=12)]] | None = None
    result: Literal["less", "equal", "greater"] | None = None

    @model_validator(mode="after")
    def shape(self):
        expected = {"compare": (2, False, False, True), "swap": (2, False, False, False),
                    "move": (1, True, False, False), "range": (0, False, True, False),
                    "highlight": (0, False, False, False)}[self.op]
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
    if any(i > n for i in pointers.values()):
        raise ValueError("Initial pointer out of range")
    active, counts, states = (0, n), {}, []
    def snapshot(line, op, indices=(), result=None):
        states.append({"ids": [e.id for e in elements], "values": [e.value for e in elements],
                       "pointers": dict(pointers), "active": list(active), "line": line,
                       "op": op, "indices": list(indices), "result": result, "counts": dict(counts)})
    snapshot(0, "start")
    for step in trace.steps:
        if step.line >= len(trace.source_lines) or any(i > n if step.op == "move" else i >= n for i in step.indices):
            raise ValueError("Step index or source line out of range")
        if step.op == "compare":
            a, b = (elements[i].value for i in step.indices)
            actual = "less" if a < b else "greater" if a > b else "equal"
            if actual != step.result:
                raise ValueError("Comparison contradicts current values")
        elif step.op == "swap":
            a, b = step.indices
            elements[a], elements[b] = elements[b], elements[a]
        elif step.op == "move":
            if step.pointer not in pointers:
                raise ValueError("Unknown pointer")
            pointers[step.pointer] = step.indices[0]
        elif step.op == "range":
            lo, hi = step.bounds
            if type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi <= n:
                raise ValueError("Invalid half-open active range")
            active = (lo, hi)
        counts[step.op] = counts.get(step.op, 0) + 1
        snapshot(step.line, step.op, step.indices, step.result)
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
    a, b = (state["values"][i] for i in step.indices)
    result = "less" if a < b else "greater" if a > b else "equal"
    data["steps"][index]["result"] = result
    corrected = Trace.model_validate(data)
    return corrected, {"step": index, "before": step.result, "after": result,
                       "status": "requires_render_validation"}
