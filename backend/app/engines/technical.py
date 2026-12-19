"""E08–E11: structural analysis, trusted tracing, ideal logic and exact math."""
import itertools
import json
import multiprocessing
import subprocess
import sys
import tempfile
from pathlib import Path

from .common import ExperimentError, run

LANGUAGES = {
    "python": ("tree_sitter_python", "language"),
    "java": ("tree_sitter_java", "language"),
    "c": ("tree_sitter_c", "language"),
    "cpp": ("tree_sitter_cpp", "language"),
}
NODES = {
    "class_definition", "class_declaration", "struct_specifier", "function_definition",
    "method_declaration", "declaration", "variable_declarator", "assignment",
    "parameters", "parameter_list", "for_statement", "while_statement",
    "for_in_clause", "if_statement", "conditional_expression", "block", "compound_statement",
    "ERROR",
}


def code_analysis(request, context):
    def operation(req, ctx, publish):
        import importlib
        from tree_sitter import Language, Parser
        code = req.payload.code
        if code.language not in LANGUAGES:
            raise ExperimentError("Unsupported parser", "unsupported_capability")
        if code.text is None or len(code.text.encode()) > 100_000:
            raise ExperimentError("Inline code exceeds limit or is missing")
        module, entry = LANGUAGES[code.language]
        parser = Parser(Language(getattr(importlib.import_module(module), entry)()))
        tree = parser.parse(code.text.encode())
        stack, rows = [(tree.root_node, None)], []
        while stack:
            node, parent = stack.pop()
            current = parent
            if node.type in NODES:
                current = len(rows)
                name_node = (node.child_by_field_name("name") or node.child_by_field_name("left")
                             or node.child_by_field_name("declarator"))
                if name_node:
                    while name_node.child_by_field_name("declarator"):
                        name_node = name_node.child_by_field_name("declarator")
                ancestor, method = node.parent, False
                if node.type == "function_definition":
                    while ancestor and ancestor.type not in {"function_definition", "method_declaration"}:
                        if ancestor.type in {"class_definition", "class_declaration", "struct_specifier"}:
                            method = True
                            break
                        ancestor = ancestor.parent
                rows.append({"type": node.type, "start_line": node.start_point.row+1,
                             "end_line": node.end_point.row+1, "parent": parent,
                             "name": name_node.text.decode("utf-8", errors="replace")[:120] if name_node else None,
                             "method": method or node.type == "method_declaration",
                             "source": code.source.model_dump(mode="json") if code.source else None})
                if len(rows) > 5000:
                    raise ExperimentError("Syntax tree exceeds limit")
            stack.extend((child, current) for child in reversed(node.named_children))
        return {"nodes": rows, "syntax_errors": tree.root_node.has_error,
                "limitations": ["Syntax structure only; no dynamic call resolution"]}
    return run(request, context, "code_analysis", operation)


# These strings are owned by the experiment, never taken from uploaded resources.
TRACE_FIXTURE = '''class Counter:
    def __init__(self):
        self.value = 0
    def tick(self):
        self.value += 1
counter = Counter()
for i in range(4):
    counter.tick()
    if counter.value == 3:
        print("threshold")
print(counter.value)
'''

TRACE_WORKER = '''
import json, sys
source = sys.stdin.read(10000)
events = []
def trace(frame, event, arg):
    if frame.f_code.co_filename == "<trusted>" and event in ("line", "call", "return"):
        if len(events) >= 500:
            raise RuntimeError("trace limit")
        events.append({"event": event, "line": frame.f_lineno, "function": frame.f_code.co_name})
    return trace
sys.settrace(trace)
exec(compile(source, "<trusted>", "exec"), {"__name__": "__main__"})
sys.settrace(None)
print(json.dumps(events))
'''


def code_trace(request, context):
    def operation(req, ctx, publish):
        if req.payload.code.language != "python" or req.payload.code.text != TRACE_FIXTURE:
            raise ExperimentError("Only the built-in trusted fixture may execute", "unsupported_capability")
        with tempfile.TemporaryDirectory(dir=ctx.root) as cwd:
            result = subprocess.run([sys.executable, "-I", "-c", TRACE_WORKER], input=TRACE_FIXTURE,
                                    text=True, capture_output=True, cwd=cwd, timeout=5, check=True)
        if len(result.stdout) > 100_000:
            raise ExperimentError("Trace output exceeds limit")
        lines = result.stdout.splitlines()
        events = json.loads(lines[-1])
        path = ctx.destination("json")
        path.write_text(json.dumps({"events": events, "stdout": lines[:-1]}, indent=2))
        publish(path, "structured_trace", "json", "application/json")
        return {"events": events, "stdout": lines[:-1], "limitations": ["Trusted fixture only; subprocess is not a sandbox"]}
    return run(request, context, "code_trace", operation)


GATES = {
    "and": lambda a, b: a & b, "or": lambda a, b: a | b,
    "nand": lambda a, b: 1-(a & b), "nor": lambda a, b: 1-(a | b),
    "xor": lambda a, b: a ^ b, "xnor": lambda a, b: 1-(a ^ b),
}


class DigitalAdapter:
    """Ideal Boolean logic; ticks have no physical propagation delay."""
    def truth_table(self, gate):
        if gate == "not":
            return [[a, 1-a] for a in (0, 1)]
        if gate not in GATES:
            raise ExperimentError("Unsupported gate", "unsupported_capability")
        return [[a, b, GATES[gate](a, b)] for a, b in itertools.product((0, 1), repeat=2)]

    def d_flip_flop(self, inputs):
        if len(inputs) > 256 or any(type(bit) is not int or bit not in (0, 1) for bit in inputs):
            raise ExperimentError("Invalid clocked input")
        return [{"tick": tick, "d": bit, "q": bit} for tick, bit in enumerate(inputs, 1)]

    def network(self, inputs, gates):
        if len(inputs) > 32 or len(gates) > 64 or any(type(v) is not int or v not in (0, 1) for v in inputs.values()):
            raise ExperimentError("Invalid logic network")
        values = dict(inputs)
        for name, gate, refs in gates:
            if name in values or gate not in {*GATES, "not"} or len(refs) != (1 if gate == "not" else 2):
                raise ExperimentError("Invalid gate definition")
            if any(ref not in values for ref in refs):
                raise ExperimentError("Unresolved or cyclic gate input")
            values[name] = 1-values[refs[0]] if gate == "not" else GATES[gate](*(values[r] for r in refs))
        return values

    def counter(self, bits, ticks, ripple=False):
        if not 1 <= bits <= 8 or not 1 <= ticks <= 256:
            raise ExperimentError("Counter exceeds limits")
        events, state = [{"tick": 0, "state": 0}], 0
        mask = (1 << bits)-1
        for tick in range(1, ticks+1):
            if ripple:
                for bit in range(bits):
                    state ^= 1 << bit
                    events.append({"tick": tick, "delta": bit+1, "state": state})
                    if state & (1 << bit):
                        break
            else:
                state = (state+1) & mask
                events.append({"tick": tick, "state": state})
        return events


def simulation(request, context, gate="xor", bits=3, ticks=8, ripple=False, network=None):
    def operation(req, ctx, publish):
        adapter = DigitalAdapter()
        if type(bits) is not int or not 1 <= bits <= 8:
            raise ExperimentError("Invalid counter width")
        states = [f"state_{i}" for i in range(1 << bits)]
        if req.payload.states != states:
            raise ExperimentError("Counter states differ from the simulation contract")
        return {"truth_table": adapter.truth_table(gate), "counter": adapter.counter(bits, ticks, ripple),
                "initial_state": states[0], "states": states, "gate": gate,
                "assumptions": "Ideal Boolean states; ripple delta is ordering only, not physical time",
                "flip_flop": adapter.d_flip_flop([0, 1, 1, 0]),
                "network": adapter.network(*network) if network else None}
    return run(request, context, "simulation_specification", operation)


def _expression(node, depth=0, budget=None):
    import sympy as s
    if budget is None:
        budget = [0]
    budget[0] += 1
    if depth > 8 or budget[0] > 40 or not isinstance(node, (tuple, list)) or not node:
        raise ExperimentError("Invalid or complex expression")
    op, *args = node
    if op == "int" and len(args) == 1 and type(args[0]) is int and abs(args[0]) <= 10000:
        return s.Integer(args[0])
    if op == "symbol" and len(args) == 1 and args[0] in ("x", "y"):
        return s.Symbol(args[0])
    if op in ("add", "mul") and 2 <= len(args) <= 4:
        parts = [_expression(a, depth+1, budget) for a in args]
        return (s.Add if op == "add" else s.Mul)(*parts)
    if op == "pow" and len(args) == 2 and type(args[1]) is int and 0 <= args[1] <= 4:
        return _expression(args[0], depth+1, budget) ** args[1]
    raise ExperimentError("Unsupported mathematical expression")


def _math_worker(pipe, tree, operation, value, expression):
    try:
        import sympy as s
        from ..decision.prepared import MathInput
        # Compare the bounded syntax tree, not SymPy's reordered display string.
        MathInput(expression=expression, tree=tree)
        expr = _expression(tree)
        x = s.Symbol("x")
        if operation == "simplify":
            result = s.simplify(expr)
        elif operation == "differentiate":
            result = s.diff(expr, x)
        elif operation == "integrate":
            result = s.integrate(expr, x)
        elif operation == "solve":
            result = s.solve(expr, x)
        elif operation == "evaluate" and type(value) is int and abs(value) <= 1000:
            result = expr.subs(x, value)
        elif operation == "sample":
            import numpy as np
            if (not isinstance(value, (list, tuple)) or len(value) != 3
                    or type(value[2]) is not int or not 2 <= value[2] <= 1000
                    or any(type(v) not in (int, float) or not -1000 <= v <= 1000 for v in value[:2])
                    or value[0] >= value[1]):
                raise ExperimentError("Invalid graph sampling range")
            def numeric(node, xs):
                op, *args = node
                if op == "int":
                    return np.full_like(xs, args[0])
                if op == "symbol":
                    if args[0] != "x":
                        raise ExperimentError("Sampling supports x only")
                    return xs
                if op == "add":
                    return sum(numeric(a, xs) for a in args)
                if op == "mul":
                    out = np.ones_like(xs)
                    for a in args:
                        out *= numeric(a, xs)
                    return out
                return numeric(args[0], xs) ** args[1]
            xs = np.linspace(*value)
            with np.errstate(over="raise", invalid="raise"):
                ys = numeric(tree, xs)
            if not np.all(np.isfinite(ys)) or np.any(np.abs(ys) > 1e9):
                raise ExperimentError("Graph values exceed limits")
            pipe.send((True, list(map(list, zip(xs.tolist(), ys.tolist())))))
            return
        else:
            raise ExperimentError("Unsupported mathematical operation")
        text = str(result)
        if len(text) > 10000:
            raise ExperimentError("Result exceeds limit")
        pipe.send((True, text))
    except (ValueError, TypeError, ArithmeticError) as exc:
        pipe.send((False, str(exc)[:200]))
    finally:
        pipe.close()


def mathematics(request, context, tree, operation, value=None):
    def calculate(req, ctx, publish):
        if len(req.payload.expressions) != 1 or operation not in req.payload.requested_operations:
            raise ExperimentError("Operation does not match request")
        expression = req.payload.expressions[0]
        if expression.notation != "text":
            raise ExperimentError("Only canonical text notation is supported", "unsupported_capability")
        # Spawn isolates symbolic work; never parse expression strings.
        mp = multiprocessing.get_context("spawn")
        parent, child = mp.Pipe(duplex=False)
        process = mp.Process(target=_math_worker, args=(child, tree, operation, value, expression.expression))
        process.start()
        child.close()
        try:
            if not parent.poll(5):
                raise ExperimentError("Mathematical operation timed out", "execution_failed")
            ok, result = parent.recv()
            if not ok:
                raise ExperimentError(result)
            if operation == "sample":
                return {"operation": operation, "approximate_points": result}
            return {"operation": operation, "exact": result}
        finally:
            parent.close()
            process.join(1)
            if process.is_alive():
                process.terminate()
                process.join()
    return run(request, context, "math_calculation", calculate)
