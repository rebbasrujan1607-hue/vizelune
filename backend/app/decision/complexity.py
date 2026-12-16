from .models import Complexity


def assess(concept, structure, policy):
    # Saturated counts keep long text from overwhelming structural complexity.
    code_lines = sum(len(c.text.splitlines()) for c in concept.programming if c.text)
    math_operators = sum(sum(m.expression.count(op) for op in ("+", "-", "*", "^", "/"))
                         for m in concept.mathematics)
    factors = {
        "related": min(len(concept.related_concepts), 3),
        "prerequisites": min(len(concept.prerequisites) + len(concept.dependencies), 4) * 2,
        "objectives": min(len(concept.learning_objectives), 4),
        "parts": min(len(structure.parts), 5),
        "code": min(len(concept.programming), 3) * 2 + min(code_lines // 5, 3),
        "math": min(len(concept.mathematics), 3) * 2 + min(math_operators, 3),
        "data": min(len(concept.structured_data), 2),
        "transitions": min(sum(f.feature in ("state", "sequence", "procedure") for f in structure.features)
                           + max(0, len(structure.motion_states) - 1), 4),
        "sources": min(len(concept.source_references), 2),
    }
    score = sum(factors.values())
    low, high = policy.complexity_thresholds
    level = "introductory" if score <= low else "intermediate" if score <= high else "advanced"
    return Complexity(level=level, score=score, factors=factors,
                      depth={"introductory": "concise", "intermediate": "worked examples",
                             "advanced": "subdivide and explain dependencies"}[level])
