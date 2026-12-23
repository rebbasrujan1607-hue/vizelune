"""Bounded trusted operations over explicit values, not execution of source text."""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from ..contracts.common import Model
from .trace import Trace

Value = Annotated[int, Field(strict=True, ge=-999, le=999)]


class Operation(Model):
    kind: Literal["linear_search", "selection_order", "consume_queue", "additive_sequence", "multiplicative_sequence"]
    values: list[Value] = Field(min_length=1, max_length=8)
    target: Value | None = None
    operand: Annotated[int, Field(strict=True, ge=-99, le=99)] | None = None
    terms: Annotated[int, Field(strict=True, ge=2, le=8)] | None = None

    @model_validator(mode="after")
    def progression(self):
        sequence = self.kind in ("additive_sequence", "multiplicative_sequence")
        if sequence and (len(self.values) != 1 or self.operand is None or self.terms is None or self.target is not None):
            raise ValueError("A progression requires one seed, an operand and a term count")
        if not sequence and (self.operand is not None or self.terms is not None):
            raise ValueError("Only progressions accept an operand and term count")
        return self


def compile_operation(spec: Operation) -> Trace:
    """Compile reusable operations to checked events. No generated code is run."""
    spec = Operation.model_validate(spec)
    values, steps = list(spec.values), []
    def add(op, line, **fields):
        steps.append({"op": op, "line": line, **fields})
    def move(pointer, index, line):
        add("move", line, pointer=pointer, indices=[index])
    def compare(i, j, line, external=False):
        a, b = values[i], spec.target if external else values[j]
        add("compare", line, indices=[i] if external else [i, j], external=external,
            result="less" if a < b else "greater" if a > b else "equal")
    if spec.kind == "linear_search":
        if spec.target is None:
            raise ValueError("Search needs an external target")
        lines = ["for i in range(len(items)):", "    if items[i] == target:", "        return i", "return None"]
        pointers, inactive = {"i": 0}, "inactive"
        for i in range(len(values)):
            move("i", i, 0)
            compare(i, None, 1, True)
            if values[i] == spec.target:
                add("found", 2, indices=[i])
                break
        else:
            add("highlight", 3)
    elif spec.kind == "selection_order":
        if spec.target is not None:
            raise ValueError("Ordering does not accept a target")
        lines = ["for i in range(len(items)):", "    m = i", "    for j in range(i + 1, len(items)):",
                 "        if items[j] < items[m]:", "            m = j", "    items[i], items[m] = items[m], items[i]"]
        pointers, inactive = {"i": 0, "j": 0, "m": 0}, "sorted"
        for i in range(len(values)):
            move("i", i, 0)
            move("m", i, 1)
            add("range", 2, bounds=[i, len(values)])
            m = i
            for j in range(i+1, len(values)):
                move("j", j, 2)
                compare(j, m, 3)
                if values[j] < values[m]:
                    m = j
                    move("m", m, 4)
            if m != i:
                add("swap", 5, indices=[i, m])
                values[i], values[m] = values[m], values[i]
        add("range", 0, bounds=[len(values), len(values)])
    elif spec.kind == "consume_queue":
        if spec.target is not None:
            raise ValueError("Queue does not accept a target")
        lines = ["front = 0", "while front < len(items):", "    item = items[front]", "    front += 1"]
        pointers, inactive = {"front": 0}, "consumed"
        for i in range(len(values)):
            add("highlight", 2)
            add("range", 3, bounds=[i+1, len(values)])
            move("front", i+1, 3)
    else:
        arithmetic = "add" if spec.kind == "additive_sequence" else "multiply"
        lines = ["values[0] = seed", "for i in range(1, terms):",
                 f"    values[i] = values[i-1] {'+' if arithmetic == 'add' else '*'} {spec.operand}"]
        values = [spec.values[0]] + [0] * (spec.terms - 1)
        pointers, inactive = {"i": 0}, "inactive"
        for i in range(1, spec.terms):
            move("i", i, 1)
            add("derive", 2, indices=[i, i-1], arithmetic=arithmetic, operand=spec.operand)
            add("range", 2, bounds=[0, i+1])
    initial = values if spec.kind in ("additive_sequence", "multiplicative_sequence") else spec.values
    return Trace(title=spec.kind.replace("_", " ").title(), elements=[
        {"id": f"item_{i}", "value": v} for i,v in enumerate(initial)], pointers=pointers,
        source_lines=lines, steps=steps, target=spec.target, inactive_state=inactive,
        defined_prefix=1 if spec.kind in ("additive_sequence", "multiplicative_sequence") else None)
