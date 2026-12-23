"""Deterministic E04/E06 scene direction for locally verifiable visual concepts."""
import ast
import re
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model
from .gate_lesson import expected_rows
from ..veim.trace import Trace

LINEAR = re.compile(r"(?im)^\s*y\s*=\s*(-?\d+(?:\.\d{1,2})?)\s*\*?\s*x\s*([+-])\s*(\d+(?:\.\d{1,2})?)\s*$")


class MotionPlan(Model):
    version: Literal["1.0.0"] = "1.0.0"
    kind: Literal["gate_intro", "gate_rule", "gate_circuit", "gate_table", "gate_step",
                  "gate_compare", "linear", "stack", "array_trace", "concept"]
    title: str = Field(min_length=1, max_length=64)
    gate: Literal["and", "or", "nand", "nor", "xor", "xnor", "not"] | None = None
    rows: list[list[int]] = Field(default_factory=list, max_length=4)
    order: list[int] = Field(default_factory=list, max_length=4)
    slope: float | None = Field(default=None, ge=-10, le=10, allow_inf_nan=False)
    intercept: float | None = Field(default=None, ge=-10, le=10, allow_inf_nan=False)
    operations: list[str] = Field(default_factory=list, max_length=6)
    stacks: list[list[int]] = Field(default_factory=list, max_length=6)
    code_lines: list[str] = Field(default_factory=list, max_length=7)
    trace: Trace | None = None
    trace_mode: Literal["walk", "code", "cost"] | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.kind == "array_trace" and (not self.trace or not self.trace_mode):
            raise ValueError("An independently checked trace is required")
        if self.kind != "array_trace" and (self.trace is not None or self.trace_mode is not None):
            raise ValueError("Trace data belongs only to array scenes")
        if self.kind.startswith("gate_"):
            expected = expected_rows(self.gate) if self.gate else []
            if not expected or self.rows != [list(r) for r in expected]:
                raise ValueError("Motion requires the canonical verified gate table")
            if self.order and any(type(i) is not int or not 0 <= i < len(expected) for i in self.order):
                raise ValueError("Invalid gate event order")
            if self.kind == "gate_compare" and self.gate not in ("xor", "xnor"):
                raise ValueError("Comparison requires a difference or match gate")
        elif self.kind == "linear":
            if self.slope is None or self.intercept is None:
                raise ValueError("A bounded linear formula is required")
        elif self.kind == "stack":
            if (not self.operations or len(self.operations) != len(self.stacks)
                    or len(self.code_lines) != len(self.operations) + 1
                    or any(len(s) > 52 for s in self.code_lines)
                    or any(len(s) > 6 or any(type(n) is not int or abs(n) > 99 for n in s) for s in self.stacks)):
                raise ValueError("Invalid stack trace")
            initial = re.fullmatch(r"([A-Za-z_]\w*)\s*=\s*\[\s*\]", self.code_lines[0])
            if not initial or len(initial[1]) > 12:
                raise ValueError("Stack source must start with an empty list")
            name = re.escape(initial[1])
            # Recheck every transition; no uploaded program is executed.
            before = []
            for op, after, line in zip(self.operations, self.stacks, self.code_lines[1:]):
                push = re.fullmatch(r"push (-?[0-9]{1,2})", op)
                if push:
                    if not re.fullmatch(name + r"\.append\(\s*" + re.escape(push[1]) + r"\s*\)", line):
                        raise ValueError("Push differs from the source")
                    expected = [*before, int(push[1])]
                elif op == "pop" and before:
                    if not re.fullmatch(name + r"\.pop\(\s*\)", line):
                        raise ValueError("Pop differs from the source")
                    expected = before[:-1]
                else:
                    raise ValueError("Invalid stack operation")
                if expected != after:
                    raise ValueError("Stack state does not match its operation")
                before = after
        return self


def stack_trace(source):
    """Recognize a small list/append/pop subset using AST inspection only."""
    source = re.sub(r"(?m)^\s*`{3}[^\n]*\n?", "", source).strip()
    try:
        body = ast.parse(source).body
    except (SyntaxError, ValueError, RecursionError):
        return None
    if not 2 <= len(body) <= 7 or not isinstance(body[0], ast.Assign):
        return None
    initial = body[0]
    if (len(initial.targets) != 1 or not isinstance(initial.targets[0], ast.Name)
            or not isinstance(initial.value, ast.List) or initial.value.elts):
        return None
    name, stack, operations, states = initial.targets[0].id, [], [], []
    for stmt in body[1:]:
        if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)):
            return None
        call = stmt.value
        if (not isinstance(call.func, ast.Attribute) or not isinstance(call.func.value, ast.Name)
                or call.func.value.id != name or call.keywords):
            return None
        if call.func.attr == "append" and len(call.args) == 1 and isinstance(call.args[0], ast.Constant):
            n = call.args[0].value
            if type(n) is not int or abs(n) > 99 or len(stack) >= 6:
                return None
            stack.append(n)
            operations.append(f"push {n}")
        elif call.func.attr == "pop" and not call.args and stack:
            stack.pop()
            operations.append("pop")
        else:
            return None
        states.append(stack.copy())
    lines = [ast.get_source_segment(source, stmt) or "" for stmt in body]
    if (any(not line or len(line) > 52 for line in lines)
            or [s.strip() for s in source.splitlines() if s.strip()] != lines):
        return None
    try:
        return MotionPlan(kind="stack", title="Stack operations", operations=operations, stacks=states, code_lines=lines)
    except ValueError:
        return None


def direct_scene(visual, spec=None, code=False):
    """Choose a teaching method only for structures that can be checked locally."""
    if spec and spec.get("gate"):
        gate = spec["gate"]
        mode = spec["mode"]
        if re.fullmatch(r"(?i)\s*(?:#{1,6}\s+)?(?:and|or|nand|nor|xor|xnor|not)\s+gate(?:\s*[—–:-].*)?\s*", visual):
            kind = "gate_intro"
        elif mode == "compare":
            kind = "gate_compare"
        elif mode == "row" and not visual.lstrip().startswith("#"):
            kind = "gate_step"
        elif re.search(r"(?m)^\s*Y\s*=", visual):
            kind = "gate_circuit"
        elif mode in ("cycle", "sequence") and ("truth table" in visual.lower() or "|" in visual):
            kind = "gate_table"
        elif mode == "row":
            kind = "gate_intro"
        else:
            kind = "gate_rule"
        rows = [list(r) for r in expected_rows(gate)]
        order = ([spec["row"]] if mode == "row" else spec.get("order", []))
        return MotionPlan(kind=kind, title=gate.upper() + " gate", gate=gate, rows=rows, order=order)
    if code:
        return stack_trace(visual)
    # Only explicit affine equations; no expression evaluation or inferred units.
    match = LINEAR.search(visual)
    if match and len(LINEAR.findall(visual)) == 1 and all(not line.strip() or line.lstrip().startswith("#") or LINEAR.fullmatch(line.strip())
                     for line in visual.splitlines()):
        m, sign, b = match.groups()
        slope, intercept = float(m), float(b) * (1 if sign == "+" else -1)
        if abs(slope) <= 10 and abs(intercept) <= 10:
            return MotionPlan(kind="linear", title="Linear relationship", slope=slope, intercept=intercept)
    return None


def narration_cue(plan, style):
    """Choose a checked teaching prompt; original source narration is retained."""
    if style == "direct" or not plan:
        return ""
    cues = {
        "gate_intro": ("What goes into the gate?", "Start with the input signals."),
        "gate_rule": ("How do the input bits compare?", "The input values determine the result."),
        "gate_circuit": ("How do the branches produce the result?", "An AND branch contributes only when both its inputs are high."),
        "gate_table": ("How do the input pairs map to outputs?", "Each table row records one input pair and its output."),
        "gate_step": ("What does this input pair produce?", "Follow this input pair to its output."),
        "gate_compare": ("Do the expected and observed bits match?", "Compare the expected bit with the observed bit."),
        "linear": ("How does the line change?", "The slope governs the change in the line."),
        "stack": ("Which value leaves the stack next?", "The last value added is the first one removed."),
    }
    pair = cues.get(plan.kind)
    return pair[0 if style == "question" else 1] if pair else ""


def directed_narration(plan, original):
    """Add checked teaching context without sending source to a provider."""
    if not plan:
        return original
    if plan.kind == "gate_circuit" and plan.gate in ("xor", "xnor"):
        branch = ("Each AND branch checks one way the bits can differ." if plan.gate == "xor" else
                  "Each AND branch checks one way the bits can match.")
        return f"{branch} {original} The final OR joins the two branches."
    if plan.kind == "gate_circuit" and plan.gate in ("nor", "nand"):
        base = "OR" if plan.gate == "nor" else "AND"
        return f"First {base} combines the inputs. NOT then inverts that result. {original}"
    if plan.kind == "gate_compare" and plan.gate in ("xor", "xnor"):
        recap = ("In short, a one flags a difference." if plan.gate == "xor" else
                 "In short, a one flags a match.")
        return f"{original} {recap}"
    if plan.kind == "stack":
        phrases = ["Start with an empty stack. The most recently added value is on top."]
        for op, state in zip(plan.operations, plan.stacks):
            phrases.append(f"Push {op[5:]}. It becomes the top value." if op.startswith("push ")
                           else "Pop the top value. " + (f"{state[-1]} is now on top." if state else "The stack is now empty."))
        return " ".join(phrases)
    if plan.kind == "linear":
        explanation = (f"This line has slope {plan.slope:g} and vertical intercept {plan.intercept:g}. "
                       "Start at the intercept. As x increases, the slope determines the change in y.")
        return LINEAR.sub(explanation, original, count=1)
    return original
