"""Reproducible audit of frozen V5 proposals; never executes source."""
import ast
from collections import Counter
import json
import re

from .v5_data import OUT, QUEUE, bounded_checks

EXAMPLE_CHECKS = {
    "energy": ["kinetic_energy"], "fraction_addition": ["fraction_sum"],
    "fraction_reciprocal": ["fraction_division"], "mean_example": ["mean"],
    "percent_change": ["percentage"], "ratio_unit": ["rate"], "triangle_area": ["triangle"],
    "variance_calc": ["variance"], "conditional_probability": ["conditional"],
    "spring_force": ["spring"], "resistor_voltage": ["resistor"], "molar_mass": ["moles"],
    "solution_concentration": ["concentration"], "balance_equation": ["balance_H", "balance_O"],
}


def static_list(source):
    """Inspect a tiny literal assignment/append subset without eval or exec."""
    match = re.fullmatch(r"```python\n(.+?)\n```", source, re.S)
    if not match or len(match[1]) > 1000:
        return None
    tree = ast.parse(match[1])
    values = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and
            isinstance(node.targets[0], ast.Name)):
            value = node.value
            if isinstance(value, ast.Constant) and type(value.value) is int:
                values[node.targets[0].id] = value.value
            elif isinstance(value, ast.List) and len(value.elts) <= 12 and all(
                    isinstance(e, ast.Constant) and type(e.value) is int for e in value.elts):
                values[node.targets[0].id] = [e.value for e in value.elts]
            else:
                return None
        elif (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and
              isinstance(node.value.func, ast.Attribute) and node.value.func.attr == "append" and
              isinstance(node.value.func.value, ast.Name) and len(node.value.args) == 1 and not node.value.keywords):
            name, arg = node.value.func.value.id, node.value.args[0]
            if not isinstance(values.get(name), list) or not isinstance(arg, ast.Constant) or type(arg.value) is not int:
                return None
            values[name] = [*values[name], arg.value]
        else:
            return None
    return values


def audit():
    old = [json.loads(s) for s in QUEUE.read_text().splitlines()]
    rows = [json.loads(s) for s in (OUT / "annotations.jsonl").read_text().splitlines()]
    code = next(r for r in rows if r["id"] == "list_syntax_1")
    code_state = static_list(code["source"])
    assert code_state == {"items": [2, 4, 6]}
    assignment = next(r for r in rows if r["id"] == "list_syntax_2")
    assert static_list("```python\ncount = 3\n```") == {"count": 3}
    assert "count = 3" in assignment["source"]
    return {"scope": "synthetic annotation audit; no independent expert review",
        "original": {"rows": len(old), "objectives": sum(len(r["reference_blueprint"]["objectives"]) for r in old),
            "copied_objectives": sum(o["outcome"] == r["original_input"] for r in old
                                     for o in r["reference_blueprint"]["objectives"])},
        "corrected": {"rows": len(rows), "families": len({r["family"] for r in rows}),
            "copied_outcomes": sum(r["target"]["outcome"] == r["source"] for r in rows),
            "intent": dict(Counter(r["target"]["intent"] for r in rows)),
            "examples_proposed": sum(bool(r["target"]["example"]) for r in rows),
            "source_context_present": sum(bool(r["target"]["source_context"]) for r in rows),
            "excluded": dict(Counter(r["advisory_review"]["reason"] for r in rows if not r["eligible"]))},
        "bounded_arithmetic": bounded_checks(), "static_code_checks": {
            "list_syntax_1": code_state, "list_syntax_2": {"count": 3}},
        "limitations": ["Arithmetic checks cover selected proposed examples only.",
            "Static code checks cover literal assignments and append only; no source execution.",
            "Misconceptions are hypotheses, not observations; model review is not independent.",
            "No unsupported-execution examples in the original candidate pool."]}


def evidence():
    rows = [json.loads(s) for s in (OUT / "annotations.jsonl").read_text().splitlines()]
    result = {}
    for r in rows:
        topic = r["target"]["topic"].replace(" ", "_")
        checks = EXAMPLE_CHECKS.get(topic, []) if r["target"]["example"] else []
        result[r["id"]] = {"source_context": "exact excerpt" if r["target"]["source_context"] else "none",
            "proposed_example_checks": checks,
            "static_source_check": "literal subset" if r["id"] in ("list_syntax_1", "list_syntax_2") else None,
            "independent_factual_review": "not performed",
            "pedagogical_status": "hypothesis; not independently evaluated",
            "eligible": r["eligible"]}
    return result


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
