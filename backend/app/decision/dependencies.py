"""Stable ordering of explicit prerequisites; related concepts do not form edges."""
import heapq


def order_concepts(concepts, order_before=(), reverse_ties=False):
    by_id = {}
    errors = []
    for concept in concepts:
        if concept.concept_id in by_id:
            errors.append("Duplicate concept: " + concept.concept_id)
        by_id[concept.concept_id] = concept
    deps = {key: set(c.prerequisites + c.dependencies) for key, c in by_id.items()}
    for before, after in order_before:
        if before not in deps or after not in deps:
            errors.append(f"Unknown ordering endpoint: {before}, {after}")
        else:
            deps[after].add(before)
    for key, values in deps.items():
        for dep in sorted(values):
            if dep == key:
                errors.append("Self dependency: " + key)
            elif dep not in deps:
                errors.append(f"Missing dependency: {key} -> {dep}")
    if errors:
        return [], deps, sorted(set(errors))
    children = {key: [] for key in deps}
    degree = {key: len(values) for key, values in deps.items()}
    for key, values in deps.items():
        for dep in values:
            children[dep].append(key)
    priority = {"core": 0, "supporting": 1, "contextual": 2}
    # Alternate sequences reverse only the identifier tie break, never an edge.
    ranks = {k: i for i, k in enumerate(sorted(by_id, reverse=reverse_ties))}
    ready = [(priority[by_id[k].importance], ranks[k], k) for k, n in degree.items() if not n]
    heapq.heapify(ready)
    result = []
    while ready:
        _, _, key = heapq.heappop(ready)
        result.append(key)
        for child in sorted(children[key]):
            degree[child] -= 1
            if degree[child] == 0:
                heapq.heappush(ready, (priority[by_id[child].importance], ranks[child], child))
    if len(result) != len(deps):
        errors.append("Dependency cycle or conflicting order: " + ", ".join(sorted(set(deps)-set(result))))
        return [], deps, errors
    return result, deps, []
