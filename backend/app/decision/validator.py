"""Validate decision inputs and inspect generated plans against Phase 3 rules."""
from ..contracts.common import SourceReference
from ..contracts.consistency import validate_bundle, walk_models
from ..contracts.engines import BINDINGS


def input_errors(data):
    errors = []
    def unique(items, attr):
        keys = [getattr(i, attr) for i in items]
        if len(keys) != len(set(keys)):
            errors.append("Duplicate " + attr)
        return set(keys)
    concepts = unique(data.concepts, "concept_id")
    sources = unique(data.sources, "source_id")
    assets = unique(data.assets, "asset_id")
    asset_by_id = {a.asset_id: a for a in data.assets}
    unique([o for c in data.concepts for o in c.learning_objectives], "objective_id")
    unique(data.structures, "concept_id")
    for obj in [*data.sources, *data.assets]:
        if obj.job_id != data.job_id:
            errors.append("Input belongs to another job")
    for asset in data.assets:
        if asset.producing_request_id:
            errors.append("Produced assets require a producer bundle; supply source assets for planning")
        if asset.source_id and asset.source_id not in sources:
            errors.append("Unknown asset source: " + asset.source_id)
        if not set(asset.dependency_asset_ids) <= assets:
            errors.append("Unknown asset dependency")
    for source in data.sources:
        if source.asset_id and source.asset_id not in assets:
            errors.append("Unknown source asset: " + source.asset_id)
    for _, item in walk_models(data):
        if isinstance(item, SourceReference) and item.source_id not in sources:
            errors.append("Unknown source: " + item.source_id)
        if isinstance(item, SourceReference) and item.locator and item.locator.kind == "image" and item.locator.asset_id not in assets:
            errors.append("Unknown image locator asset")
    for c in data.concepts:
        if not set(c.related_concepts + c.prerequisites + c.dependencies) <= concepts:
            errors.append("Unknown concept reference: " + c.concept_id)
        if not set(c.resource_references) <= sources:
            errors.append("Unknown resource reference: " + c.concept_id)
        if any(not set(o.target_concept_ids) <= concepts for o in c.learning_objectives):
            errors.append("Unknown objective target: " + c.concept_id)
    by_id = {c.concept_id: c for c in data.concepts}
    for st in data.structures:
        if st.concept_id not in concepts:
            errors.append("Unknown structure concept: " + st.concept_id)
            continue
        objectives = {o.objective_id for o in by_id[st.concept_id].learning_objectives}
        if any(not set(p.objective_ids) <= objectives for p in st.parts):
            errors.append("Unknown or foreign objective in: " + st.concept_id)
        if not set(st.source_asset_ids) <= assets:
            errors.append("Unknown source asset in: " + st.concept_id)
        if "source_image" in st.ready_operations and not any(
            getattr(asset_by_id.get(a), "category", None) == "image" for a in st.source_asset_ids
        ):
            errors.append("Source illustration requires a registered image: " + st.concept_id)
    return sorted(set(errors))


def validate(bundle, decisions, instructions):
    errors = []
    if bundle is None:
        return errors
    errors.extend(f"{d.code}: {d.path}: {d.message}" for d in validate_bundle(bundle))
    by_id = {d.classification.concept_id: d for d in decisions}
    for scene in bundle.scene_plan.scenes:
        for cid in scene.concept_ids:
            d = by_id[cid]
            if set(d.selected) & set(instructions.prohibit) or not set(instructions.require) <= set(d.selected):
                errors.append("Instruction violation: " + cid)
        for contribution in scene.contributions:
            engine, _, output = BINDINGS[contribution.capability]
            if (engine, output) != (contribution.engine_id, contribution.output_kind):
                errors.append("Invalid contribution: " + contribution.contribution_id)
            if not any(m.usable and m.capability == contribution.capability
                       for cid in scene.concept_ids for m in by_id[cid].matches):
                errors.append("Unsupported contribution: " + contribution.capability)
        if len(scene.contributions) > instructions.max_contributions:
            errors.append("Scene contribution budget exceeded")
        if scene.timing.measured_duration_us is not None:
            errors.append("Planning cannot claim measured duration")
    if bundle.engine_responses or bundle.engine_requests:
        errors.append("Planning cannot contain execution results or requests")
    return sorted(set(errors))
