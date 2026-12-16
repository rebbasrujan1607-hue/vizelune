"""Explicit deterministic planning entry point. This module never invokes engines."""
import hashlib

from ..contracts.consistency import ContractBundle
from . import capabilities, classifier, complexity, coverage, dependencies, fallback, scene_planner, strategy, validator, visualization
from .models import ConceptDecision, DecisionResult, ReviewedAlternative, Structure, Unresolved
from .policy import load_policy, validate_snapshot


def plan(data, policy=None, capability_snapshot=None):
    policy = type(policy).model_validate(policy.model_dump()) if policy else load_policy()
    validate_snapshot(policy)
    available_caps = None
    if capability_snapshot is not None:
        from ..orchestration.registry import validate_snapshot as validate_capability_snapshot
        validate_capability_snapshot(capability_snapshot)
        available_caps = capability_snapshot.available_capabilities()
    available = set(data.available_dependencies)
    if available_caps is not None:
        available.update(dep for op in policy.operations.values() if op.capability in available_caps
                         for dep in op.dependencies)
    errors = validator.input_errors(data)
    order, deps, graph_errors = dependencies.order_concepts(data.concepts, data.order_before)
    errors += graph_errors
    digest = hashlib.sha256(policy.model_dump_json().encode()).hexdigest()[:16]
    base = dict(policy_version=policy.version, policy_digest=digest, capability_version=policy.capability_version,
                capability_snapshot_id=capability_snapshot.snapshot_id if capability_snapshot else None,
                instruction_references=data.instructions.sources)
    if errors:
        return DecisionResult(**base, feasibility="invalid", structurally_valid=False, decisions=[], bundle=None, coverage=[],
                              fallbacks=[], unresolved=[], diagnostics=sorted(set(errors)), order=[])
    concepts = {c.concept_id: c for c in data.concepts}
    structures = {s.concept_id: s for s in data.structures}
    structures = {cid: structures.get(cid, Structure(concept_id=cid)) for cid in concepts}
    decisions, unresolved, fallbacks, parts_by_id, local_missing = {}, [], [], {}, {}
    for cid in order:
        c, st = concepts[cid], structures[cid]
        cache = {}
        def get_match(op):
            if op not in cache:
                cache[op] = capabilities.match(op, c, st, available, policy, data.language, available_caps)
            return cache[op]
        classified = classifier.classify(c, st)
        assessed = complexity.assess(c, st, policy)
        viz = visualization.evaluate(classified, st, get_match)
        fb, missing, forced = fallback.evaluate(c, st, get_match, policy, data.instructions)
        fallbacks.extend(fb)
        parts, missing_parts = coverage.requirements(c, st)
        parts_by_id[cid] = parts
        missing += missing_parts
        missing.extend(Unresolved(concept_id=cid, reason=reason)
                       for reason in classified.unresolved_requirements)
        if viz.necessity == "unresolved":
            missing.append(Unresolved(concept_id=cid, reason=viz.rationale))
        if data.instructions.include_comparison and "comparison" in classified.features:
            forced.append("comparison_table")
        candidates, selected = strategy.evaluate(classified, viz, data.instructions, policy, get_match,
                                                 forced, st.required_operations, assessed)
        for item in fb:
            if item.preserves_objective and (not selected or item.alternative not in selected.methods):
                item.preserves_objective = False
                item.rationale = "The reviewed alternative cannot satisfy the remaining mandatory constraints."
                missing.append(Unresolved(concept_id=cid, reason="Fallback blocked for: " + item.requested,
                                          assistance="capability"))
        if not selected:
            missing.append(Unresolved(concept_id=cid, reason="No strategy satisfies mandatory constraints and capabilities.",
                                      assistance="capability"))
        # Optional contributions are evaluated using the same snapshot.
        get_match("local_narration")
        get_match("estimated_subtitles")
        selected_methods = selected.methods if selected else []
        rationale = [
            f"{assessed.level} structural complexity (score {assessed.score})",
            viz.rationale,
            f"Selected {', '.join(selected_methods)} at heuristic score {selected.total}" if selected else
            "No eligible candidate",
            "Hard constraints applied before weighted scoring; ties prefer fewer methods then lexical order",
        ]
        decisions[cid] = ConceptDecision(classification=classified, complexity=assessed, visualization=viz,
                                         candidates=candidates, selected=selected_methods,
                                         matches=[cache[k] for k in sorted(cache)], rationale=rationale)
        local_missing[cid] = missing
        unresolved.extend(missing)
    if data.instructions.include_comparison and not any(
        "comparison_table" in d.selected for d in decisions.values()
    ):
        unresolved.append(Unresolved(reason="Requested comparison lacks a supported structured comparison."))
    for ref in data.instructions.uninterpreted:
        unresolved.append(Unresolved(reason="Instruction requires semantic interpretation: " + ref.source_id,
                                     assistance="future_semantic_review"))
    for term in data.instructions.preserve_terms:
        if not any(term in (c.title + " " + c.description + " " + " ".join(p.text for p in parts_by_id[cid]))
                   for cid, c in concepts.items()):
            unresolved.append(Unresolved(reason="Preserved term absent from supplied content: " + term))
    # A dependent may be planned, but its missing prerequisite remains visible.
    for cid in order:
        for dep in sorted(deps[cid]):
            if local_missing[dep]:
                item = Unresolved(concept_id=cid, reason="Prerequisite has unresolved requirements: " + dep)
                local_missing[cid].append(item)
                unresolved.append(item)
    strategies, scene_plan, scene_map = scene_planner.build(
        data.job_id, order, deps, concepts, structures, decisions, parts_by_id, policy, data.instructions, data.language or "und")
    rows = []
    for cid in order:
        rows += coverage.report(concepts[cid], parts_by_id[cid], scene_map[cid], local_missing[cid])
    # Preserve part-level source references in the copied Phase 3 concepts.
    copied = []
    for cid in order:
        c = concepts[cid]
        refs = c.source_references[:]
        for p in parts_by_id[cid]:
            for ref in p.sources:
                if ref not in refs:
                    refs.append(ref)
        copied.append(c.model_copy(update={"source_references": refs}))
    if scene_plan:
        scene_plan.constraints = ["Preserve terminology: " + t for t in data.instructions.preserve_terms]
        bundle = ContractBundle(contract_version="1.0.0", bundle_id=scene_planner.ident("bundle", data.job_id),
                                job_id=data.job_id, lifecycle="draft", sources=data.sources, assets=data.assets,
                                concepts=copied, strategies=strategies, scene_plan=scene_plan)
    else:
        bundle = None
    diagnostics = validator.validate(bundle, list(decisions.values()), data.instructions)
    alternative, _, _ = dependencies.order_concepts(data.concepts, data.order_before, reverse_ties=True)
    feasibility = ("invalid" if diagnostics else "unresolved" if bundle is None else
                   "partially_feasible" if unresolved else "feasible")
    return DecisionResult(**base, feasibility=feasibility, structurally_valid=bool(bundle) and not diagnostics,
                          decisions=list(decisions.values()),
                          bundle=bundle, coverage=rows, fallbacks=fallbacks, unresolved=unresolved,
                          recovery_options=[ReviewedAlternative(concept_id=cid, **a.model_dump())
                                            for cid in order for a in structures[cid].alternatives
                                            if a.preserves_objective and a.method in policy.fallbacks.get(a.operation, [])
                                            and a.method not in data.instructions.prohibit],
                          diagnostics=diagnostics, order=order,
                          alternative_orders=[alternative] if alternative and alternative != order else [])
