"""Internal E04 workflow. Planning uses only offline SDK fixtures and never runs workers."""
import asyncio
from ..decision.planner import plan
from ..orchestration.registry import registry
from .knowledge import key, organize
from .gate_lesson import (explicit_relation, gate_expression_lines, gate_lesson, inferred_gate, objective_checklist, role_for,
                          verify_expression, verify_working, relation_rule, verify_gate_tables)
from .models import Annotation, Finding, IntelligenceInput, IntelligencePlan, SemanticFixture
from .parsing import ParseLimit, parse_input
from .review import restore_source_parts, review
from .records import records
from .semantic import evaluate_fixtures, recommend
from .learning_profile import profile


LIMITATIONS = [
    "Local structure and reference checks do not establish factual or educational correctness.",
    "Semantic fixtures are synthetic; no external provider is called by this workflow.",
    "Supporting files require separately available text and explicit relevance mappings; no files are extracted.",
    "Scene contributions still require prepared operational inputs before E07 execution.",
]


def plan_intelligence(data: IntelligenceInput, *, fixtures=(), snapshot=None, block_chars=3500) -> IntelligencePlan:
    if not 200 <= block_chars <= 3500:
        raise ValueError("Invalid planning block size")
    data = IntelligenceInput.model_validate(data.model_dump())
    fixtures = [SemanticFixture.model_validate(f.model_dump()) for f in fixtures]
    try:
        primary, selected, problems = parse_input(data, block_chars)
    except ParseLimit as exc:
        return IntelligencePlan(original=data, blocks=[], findings=[Finding(concept_id="con_input",
            category="coverage", detail=str(exc))], annotations=[], semantic_results=[], decision=None,
            review_passed=False, limitations=LIMITATIONS[:])
    try:
        metadata, _ = objective_checklist(primary)
        lesson = gate_lesson(primary)
        if metadata and not lesson:
            raise ValueError("Learning objectives cannot be mapped to supported teaching sections.")
        if lesson:
            verify_expression(data.explanation, lesson.gate)
            verify_working(data.explanation, lesson.gate,
                           require_all=any(role_for(o) in ("table", "behavior") for o in lesson.objectives.values()))
            if selected.get(metadata.start):
                raise ValueError("Supporting content linked to the objective checklist needs review.")
        elif gate := inferred_gate(primary):
            verify_expression("\n".join(gate_expression_lines(data.explanation)), gate)
            verify_working(data.explanation, gate)
            verify_gate_tables(primary, gate)
            relation_rule(data.explanation, gate)
            explicit_relation(data.explanation, gate)
    except ValueError as exc:
        return IntelligencePlan(original=data, blocks=primary, findings=[Finding(concept_id="con_input",
            category="coverage", detail=str(exc))], annotations=[], semantic_results=[], decision=None,
            review_passed=False, limitations=LIMITATIONS[:])
    teaching = [b for b in primary if not metadata or b.start != metadata.start]
    decision_input, findings, notes, math_operations = organize(data, teaching, selected, block_chars < 3500, lesson)
    primary_source = primary
    primary = teaching
    if metadata:
        notes.append(Annotation(concept_id="con_input", responsibility="E21",
            text="Learning objective checklist mapped to teaching sections; retained as source metadata.",
            sources=[metadata.reference()], provenance="deterministic", verification="structural_only"))
    decision_input.language = data.language
    for problem in problems:
        findings.append(Finding(concept_id="con_input", category="missing_context", detail=problem))
    semantic = evaluate_fixtures(fixtures, primary, selected, findings, decision_input)
    semantic = recommend(primary, selected, findings, decision_input, semantic)
    tasks = {"knowledge_synthesis": "E05", "scene_strategy": "E06", "code_explanation": "E08",
             "mind_map_structure": "E13", "narration_script": "E17", "quality_review": "E21",
             "correction_proposal": "E22"}
    for result in semantic:
        if result.state not in ("fixture_validated", "not_needed", "assistance_required"):
            findings.append(Finding(concept_id=result.concept_id, category="missing_context",
                                    detail="Semantic review remains unresolved: " + result.state))
        if result.output and result.output.unresolved_objective_ids:
            findings.append(Finding(concept_id=result.concept_id, category="coverage",
                                    detail="Semantic fixture reported unresolved objectives."))
        if result.output:
            for item in result.output.items:
                # Suggestions remain unverified annotations; they cannot change source or resolve issues.
                notes.append(Annotation(concept_id=result.concept_id,
                    responsibility=tasks.get(result.task, "E05"), text=item.text,
                    sources=[{"source_id": s} for s in item.source_ids],
                    provenance="model_interpretation", verification="unverified"))
    changes = restore_source_parts(decision_input, primary)
    for cid in changes:
        notes.append(Annotation(concept_id=cid, responsibility="E22", text="Restored an exact source mapping; follow-up review required.",
                                provenance="deterministic", verification="structural_only"))
    snapshot = snapshot or registry()
    decision = plan(decision_input, capability_snapshot=snapshot)
    concepts = {c.concept_id: c for c in decision_input.concepts}
    structures = {s.concept_id: s for s in decision_input.structures}
    profiles = [profile(concepts[d.classification.concept_id], structures[d.classification.concept_id], d)
                for d in decision.decisions]
    checks = review(decision_input, primary, selected, decision, data)
    for problem in checks:
        findings.append(Finding(concept_id="con_input", category="coverage", detail=problem))
    requests, results, corrections, corrected = records(data.job_id, primary, selected, decision, findings, set(changes))
    # An unresolved supporting source or unverified semantic suggestion cannot certify coverage.
    passed = not checks and not any(f.status == "unresolved" for f in findings)
    notes.append(Annotation(concept_id="con_input", responsibility="E21",
        text="Structural review passed." if passed else "Structural review requires attention.",
        provenance="deterministic", verification="structural_only"))
    all_blocks = primary_source + [b for group in selected.values() for b in group]
    return IntelligencePlan(original=data, blocks=all_blocks, findings=findings, annotations=notes,
        semantic_results=semantic, decision=decision, prepared=decision_input, learning_profiles=profiles,
        math_operations=math_operations,
        validation_requests=requests, validation_results=results, corrections=corrections, correction_results=corrected,
        review_passed=passed, limitations=LIMITATIONS[:])


def compile_intelligence(result, snapshot, invocations, run_id, limits=None):
    """Compile only after the caller supplies E07 operational inputs; never execute them."""
    from ..orchestration.compiler import compile_plan
    if not result.review_passed or not result.decision or result.decision.feasibility != "feasible":
        raise ValueError("Intelligence plan has unresolved review requirements")
    from .execution import prepare_invocations
    prepared = prepare_invocations(result)
    prepared.update(invocations or {})
    execution = compile_plan(result.decision, snapshot, prepared, run_id, limits)
    if execution.unresolved:
        raise ValueError("Execution plan requires additional operational inputs")
    return execution


async def plan_intelligence_async(data, *, fixtures=(), snapshot=None):
    """Nonblocking entry point for async callers; fixtures use an isolated SDK stand-in."""
    return await asyncio.to_thread(plan_intelligence, data, fixtures=fixtures, snapshot=snapshot)
