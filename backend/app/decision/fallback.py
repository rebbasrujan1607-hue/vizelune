from .models import Fallback, Unresolved


def evaluate(concept, structure, get_match, policy, instructions):
    """Substitute only an explicitly reviewed, objective-preserving alternative."""
    fallbacks, unresolved, forced = [], [], []
    for operation in sorted(set(structure.required_operations)):
        if get_match(operation).usable:
            continue
        accepted = None
        allowed = policy.fallbacks.get(operation, [])
        for option in sorted(structure.alternatives, key=lambda x: (allowed.index(x.method)
                             if x.method in allowed else len(allowed), x.method)):
            if option.method not in allowed:
                continue
            if option.operation != operation or not option.preserves_objective or option.method in instructions.prohibit:
                continue
            ops = policy.methods[option.method].operations
            if all(get_match(op).usable for op in ops):
                accepted = option
                break
        if accepted:
            forced.append(accepted.method)
            fallbacks.append(Fallback(concept_id=concept.concept_id, requested=operation,
                                      alternative=accepted.method, rationale=accepted.rationale,
                                      preserves_objective=True))
        else:
            fallbacks.append(Fallback(concept_id=concept.concept_id, requested=operation,
                                      alternative=None, rationale="No supported, reviewed alternative preserves the objective.",
                                      preserves_objective=False))
            unresolved.append(Unresolved(concept_id=concept.concept_id, reason="Unsupported or unavailable: " + operation,
                                         assistance="capability"))
    return fallbacks, unresolved, forced
