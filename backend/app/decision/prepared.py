"""Bounded, authored inputs for capabilities that need more than a feature label."""
import ast
import math
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model


class LogicInput(Model):
    gate: Literal["and", "or", "nand", "nor", "xor", "xnor", "not"]
    bits: int = Field(ge=1, le=8, strict=True)
    ticks: int = Field(ge=1, le=256, strict=True)


class MathInput(Model):
    expression: str = Field(max_length=1000)
    tree: list

    @model_validator(mode="after")
    def bounded_tree(self):
        count = 0
        def visit(node, depth):
            nonlocal count
            count += 1
            if depth > 8 or count > 40 or not isinstance(node, list) or not node:
                raise ValueError("Invalid or complex polynomial tree")
            op, *args = node
            if op == "int" and len(args) == 1 and type(args[0]) is int and abs(args[0]) <= 10000:
                return
            if op == "symbol" and args in (["x"], ["y"]):
                return
            if op in ("add", "mul") and 2 <= len(args) <= 4:
                for child in args:
                    visit(child, depth + 1)
                return
            if op == "pow" and len(args) == 2 and type(args[1]) is int and 0 <= args[1] <= 4:
                visit(args[0], depth + 1)
                return
            raise ValueError("Unsupported polynomial tree node")
        visit(self.tree, 0)
        # Compare syntax without evaluating or parsing arbitrary executable expressions.
        def normalize(node):
            op, *args = node
            if op in ("add", "mul"):
                return (op, *sorted((normalize(a) for a in args), key=repr))
            if op == "pow":
                return (op, normalize(args[0]), args[1])
            return tuple(node)

        def syntax(node):
            if isinstance(node, ast.Constant) and type(node.value) is int:
                return ["int", node.value]
            if isinstance(node, ast.Name) and node.id in ("x", "y"):
                return ["symbol", node.id]
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                child = syntax(node.operand)
                return ["int", -child[1]] if child[0] == "int" else ["mul", ["int", -1], child]
            if isinstance(node, ast.BinOp):
                left, right = syntax(node.left), syntax(node.right)
                if isinstance(node.op, (ast.Add, ast.Mult)):
                    return ["add" if isinstance(node.op, ast.Add) else "mul", left, right]
                if isinstance(node.op, ast.Sub):
                    negative = ["int", -right[1]] if right[0] == "int" else ["mul", ["int", -1], right]
                    return ["add", left, negative]
                if isinstance(node.op, ast.Pow) and right[0] == "int":
                    return ["pow", left, right[1]]
            raise ValueError("Unsupported polynomial expression")

        try:
            parsed = syntax(ast.parse(self.expression.replace("^", "**"), mode="eval").body)
            if normalize(parsed) != normalize(self.tree):
                raise ValueError("Polynomial tree differs from expression")
        except (SyntaxError, RecursionError) as exc:
            raise ValueError("Invalid polynomial expression") from exc
        return self


class DiagramInput(Model):
    nodes: dict[str, str] = Field(min_length=1, max_length=100)
    edges: list[tuple[str, str, str]] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def valid_edges(self):
        labels = [*self.nodes.values(), *(label for _, _, label in self.edges if label)]
        if any(not 1 <= len(s) <= 120 or any(ord(c) < 32 for c in s) for s in labels):
            raise ValueError("Invalid diagram label")
        if any(a not in self.nodes or b not in self.nodes for a, b, _ in self.edges):
            raise ValueError("Unknown diagram endpoint")
        return self

    def is_tree(self):
        incoming = dict.fromkeys(self.nodes, 0)
        children = {k: [] for k in self.nodes}
        for a, b, _ in self.edges:
            incoming[b] += 1
            children[a].append(b)
        roots = [k for k, n in incoming.items() if n == 0]
        if len(roots) != 1 or any(n > 1 for n in incoming.values()):
            return False
        seen, pending = set(), roots[:]
        while pending:
            key = pending.pop()
            if key in seen:
                return False
            seen.add(key)
            pending.extend(children[key])
        return len(seen) == len(self.nodes)


class GraphInput(Model):
    points: list[tuple[float, float]] = Field(min_length=2, max_length=1000)

    @model_validator(mode="after")
    def valid_ranges(self):
        if any(not math.isfinite(v) or abs(v) > 1e9 for p in self.points for v in p):
            raise ValueError("Invalid graph value")
        if any(len({p[i] for p in self.points}) < 2 for i in (0, 1)):
            raise ValueError("Graph axes require nonzero ranges")
        return self
