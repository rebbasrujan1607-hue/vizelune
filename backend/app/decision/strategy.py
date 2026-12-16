"""Generate bounded method combinations and score only after hard constraints."""
from itertools import combinations

from .models import Candidate
from .policy import FACTORS


def evaluate(classification, visualization, instructions, policy, get_match, forced=(), required_ops=(),
             complexity=None):
    features = set(classification.features)
    mandatory = set(instructions.require) | set(forced)
    eligible = [m for m, rule in policy.methods.items()
                if m != "text" and (features.intersection(rule.features) or m in mandatory or m in instructions.prefer
                                    or (visualization.necessity == "required" and m in {
                                        "diagram", "flowchart", "mind_map", "graph", "animation",
                                        "source_illustration"}))]
    # Text anchors every candidate; at most two optional methods are combined.
    sets = {tuple(sorted({"text", *mandatory, *extra}))
            for n in range(3) for extra in combinations(sorted(set(eligible) - mandatory), n)}
    candidates = []
    for methods in sorted(sets):
        operations = sorted({op for m in methods for op in policy.methods[m].operations}
                            | {op for op in required_ops if get_match(op).usable})
        rejected = []
        if set(methods) & set(instructions.prohibit):
            rejected.append("Prohibited method")
        if "comparison_table" in methods and not {"comparison", "data"} <= features:
            rejected.append("Comparison table requires structured comparison data")
        if {"diagram", "flowchart"} <= set(methods):
            rejected.append("Diagram and flowchart duplicate the same visual operation")
        if any(not get_match(op).usable for op in operations):
            rejected.append("Required operation unavailable or unsupported")
        if len({get_match(op).capability for op in operations}) > instructions.max_contributions:
            rejected.append("Contribution budget exceeded")
        if "animation" in methods and visualization.necessity == "unnecessary":
            rejected.append("Animation has no structural benefit")
        if visualization.necessity == "required" and not set(methods).intersection(
            {"diagram", "flowchart", "mind_map", "graph", "animation", "source_illustration"}
        ):
            rejected.append("Required visualization is missing")
        if rejected:
            candidates.append(Candidate(methods=list(methods), scores={}, total=None,
                                        rejected=rejected, operations=operations))
            continue
        nontext = set(methods) - {"text"}
        covered = set().union(*(set(policy.methods[m].features) for m in methods)) & features
        relevance = (sum(bool(features.intersection(policy.methods[m].features)) for m in nontext) / len(nontext)
                     if nontext else 0.55)
        benefit = (min(1, 0.65 + 0.15*len(nontext & set(visualization.preferred)))
                   if nontext else (0.9 if visualization.necessity == "unnecessary" else 0.35))
        if set(methods) & set(instructions.prefer):
            benefit = min(1, benefit + 0.1)
        if complexity and complexity.level == "advanced" and nontext & {
            "code_walkthrough", "flowchart", "mathematical_reasoning"
        }:
            benefit = min(1, benefit + 0.05)
        accuracy = min(1 if get_match(op).maturity == "verified" else 0.75 for op in operations)
        coverage = len(covered) / max(1, len(features))
        efficiency = max(0, 1 - 0.12*sum(policy.methods[m].cost-1 for m in methods) - 0.08*len(nontext))
        scores = dict(zip(FACTORS, (relevance, benefit, accuracy, coverage, efficiency)))
        total = round(sum(policy.weights[k]*v for k, v in scores.items()), 8)
        candidates.append(Candidate(methods=list(methods), scores={k: round(v, 6) for k, v in scores.items()},
                                    total=total, operations=operations))
    valid = [c for c in candidates if c.total is not None]
    # Fewer methods, then lexical order, break equal rounded scores.
    winner = min(valid, key=lambda c: (-c.total, len(c.methods), c.methods)) if valid else None
    return candidates, winner
