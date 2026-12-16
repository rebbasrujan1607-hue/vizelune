from .models import CoverageItem, Part, Unresolved


def requirements(concept, structure):
    """Use authored mappings when present; otherwise plan from objective descriptions."""
    objectives = {o.objective_id: o for o in concept.learning_objectives}
    parts = list(structure.parts) or [
        Part(text=o.description, objective_ids=[o.objective_id], sources=concept.source_references)
        for o in concept.learning_objectives
    ]
    unresolved = []
    covered = {oid for p in parts for oid in p.objective_ids}
    for oid in sorted(set(objectives) - covered):
        unresolved.append(Unresolved(concept_id=concept.concept_id, objective_id=oid,
                                     reason="No content part is mapped to this objective."))
    if not objectives:
        unresolved.append(Unresolved(concept_id=concept.concept_id, reason="Learning objectives are missing."))
    for part in parts:
        if not part.objective_ids:
            unresolved.append(Unresolved(concept_id=concept.concept_id,
                                         reason="Content has no mapped learning objective: " + part.text))
    # The supplied description is content too; retain it without masking missing mappings.
    if objectives and not any(p.text == concept.description for p in parts):
        parts.insert(0, Part(text=concept.description, objective_ids=sorted(objectives),
                             sources=concept.source_references))
    material = [(d.text, []) for d in concept.definitions]
    material += [(b.text, []) for b in concept.explanatory_content]
    material += [(e.description, []) for e in concept.examples]
    material += [(m.expression, [m.source] if m.source else []) for m in concept.mathematics]
    material += [(c.text, [c.source] if c.source else []) for c in concept.programming if c.text]
    for text, sources in material:
        if not any(p.text == text for p in parts):
            parts.append(Part(text=text, objective_ids=sorted(objectives) if not structure.parts else [],
                              sources=sources))
            if structure.parts:
                unresolved.append(Unresolved(concept_id=concept.concept_id,
                                             reason="Structured content needs an authored objective mapping."))
    if len(covered) < concept.coverage.minimum_objectives:
        unresolved.append(Unresolved(concept_id=concept.concept_id,
                                     reason="Minimum mapped objective count is not satisfied."))
    # The screen experiment accepts 4,000 characters per item. Preserve every
    # character when splitting long authored content for planning.
    parts = [Part(text=p.text[i:i + 4000], objective_ids=p.objective_ids, sources=p.sources)
             for p in parts for i in range(0, len(p.text), 4000)]
    return parts, unresolved


def report(concept, parts, scene_map, unresolved):
    rows = []
    incomplete = bool(unresolved)
    for part, scene_ids in zip(parts, scene_map):
        for oid in part.objective_ids or [None]:
            rows.append(CoverageItem(concept_id=concept.concept_id, objective_id=oid,
                                     requirement=part.text,
                                     state=("partial" if incomplete else "planned") if scene_ids else "uncovered",
                                     scene_ids=scene_ids, importance=concept.importance,
                                     required=concept.coverage.required))
    for item in unresolved:
        rows.append(CoverageItem(concept_id=concept.concept_id, objective_id=item.objective_id,
                                 requirement=item.reason, state="unresolved", importance=concept.importance,
                                 required=concept.coverage.required))
    return rows
