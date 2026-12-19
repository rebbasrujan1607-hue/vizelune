"""E21 structural checks and bounded E22 evidence-based mapping repair."""
from ..contracts.consistency import validate_bundle
from .knowledge import key


def restore_source_parts(data, blocks):
    """One safe correction: restore an omitted exact source block to its own objective.

    Never rewrite source text or infer a missing objective. The caller must run review
    again after this operation. This also supports testing the correction boundary.
    """
    changes = []
    structures = {s.concept_id: s for s in data.structures}
    concepts = {c.concept_id: c for c in data.concepts}
    for b in blocks:
        cid = key("con", b)
        if cid not in structures or cid not in concepts:
            continue
        objectives = [o.objective_id for o in concepts[cid].learning_objectives]
        if not objectives:
            continue
        s = structures[cid]
        if not any(p.text == b.text and set(objectives) <= set(p.objective_ids) and b.reference() in p.sources for p in s.parts):
            from ..decision.models import Part
            s.parts.append(Part(text=b.text, objective_ids=objectives, sources=[b.reference()]))
            changes.append(cid)
    return changes


def review(data, blocks, selected, decision, original=None):
    problems = []
    if not decision or not decision.structurally_valid or not decision.bundle:
        return ["No structurally valid scene bundle."]
    if validate_bundle(decision.bundle):
        problems.append("Contract bundle validation failed.")
    if original is not None:
        texts = {"src_primary": original.explanation, **{s.source_id: s.text for s in original.supporting}}
        for b in [*blocks, *(x for group in selected.values() for x in group)]:
            if b.source_id not in texts or texts[b.source_id][b.start:b.end] != b.text:
                problems.append("Source range mismatch: " + b.source_id + ":" + str(b.start))
    scenes = decision.bundle.scene_plan.scenes
    for b in blocks:
        cid = key("con", b)
        relevant = [s for s in scenes if cid in s.concept_ids]
        for source_block in [b, *selected.get(b.start, [])]:
            if not any(source_block.text in text for s in relevant for text in s.content_requirements):
                problems.append("Source content not planned: " + source_block.source_id + ":" + str(source_block.start))
    for c in data.concepts:
        for o in c.learning_objectives:
            if not any(row.objective_id == o.objective_id and row.state == "planned" for row in decision.coverage):
                problems.append("Objective not fully planned: " + o.objective_id)
    if decision.unresolved:
        problems.append("Decision Engine reports unresolved requirements.")
    return sorted(set(problems))
