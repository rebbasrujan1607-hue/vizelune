"""Compile the Intelligence Core plan into the existing E07 task graph."""
import hashlib
import re
import ast
import importlib.util
import os
from uuid import uuid4

from ..contracts.engines import BINDINGS, EngineRequest
from ..intelligence import plan_intelligence
from ..intelligence.execution import prepare_invocations, request_id
from ..intelligence.knowledge import key
from ..intelligence.gate_lesson import gate_lesson, inferred_gate, presentation
from ..intelligence.director import MotionPlan, direct_scene, directed_narration, narration_cue
from ..intelligence.cinematic import CreativeAdvice, storyboard
from ..intelligence.models import IntelligenceInput
from ..decision.prepared import GraphInput
from ..orchestration.compiler import compile_plan
from ..orchestration.models import Dependency, Invocation, Limits


class GenerationError(Exception):
    def __init__(self, message, report=None):
        super().__init__(message)
        self.report = report


def plan_summary(plan):
    decision = plan.decision
    if not decision or not decision.bundle:
        return {"objectives": [], "scenes": [], "unresolved": [f.category for f in plan.findings]}
    bundle = decision.bundle
    return {
        "visual_planning": plan.visual_planning,
        "objectives": [{"id": o.objective_id, "description": o.description, "concept_id": c.concept_id,
            "sources": [r.model_dump(mode="json") for r in c.source_references],
            "coverage": sorted({r.state for r in decision.coverage if r.objective_id == o.objective_id})}
            for c in bundle.concepts for o in c.learning_objectives],
        "scenes": [{"id": s.scene_id, "order": s.order, "objectives": s.objective_ids,
            "dependencies": s.dependency_ids, "required_capabilities": [c.capability for c in s.contributions if c.required]}
            for s in bundle.scene_plan.scenes],
        "unresolved": ([{"concept_id": f.concept_id, "category": f.category} for f in plan.findings]
                       + [{"concept_id": u.concept_id, "objective_id": u.objective_id, "reason": u.reason}
                          for u in decision.unresolved]),
    }


def narration_text(text):
    # Remove Markdown delimiters only; retain source words and code.
    text = re.sub(r"(?m)^\s*(`{3,}|~{3,})[^\n]*\n?", "", text)
    return re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", text).strip()


def graph_points(text):
    match = re.search(r"(?im)^\s*graph\s*:\s*([^\n]+)", text)
    if not match:
        return None
    raw = match.group(1).strip()
    if len(raw) > 200:
        raise GenerationError("Graph points exceed the local input limit.")
    try:
        points = ast.literal_eval("[" + raw + "]")
        return GraphInput(points=points).points
    except (ValueError, SyntaxError, TypeError, RecursionError):
        raise GenerationError("Provide bounded numeric graph points, for example Graph: (0, 1), (1, 2).") from None


def reframe_creative(plan, direction):
    """Regroup source scenes without changing concepts, objectives or the decision engine."""
    from ..intelligence.creative_contract import CreativeDirection
    direction = CreativeDirection.model_validate(direction)
    ids = [s.concept_ids[0] for s in plan.decision.bundle.scene_plan.scenes]
    direction.validate_lesson(ids)
    return reframe_groups(plan, [s.concept_ids for s in direction.scenes],
                          [s.teaching_goal for s in direction.scenes]), direction


def reframe_groups(plan, groups, purposes):
    """Regroup independent source scenes without changing objective coverage."""
    decision, bundle = plan.decision, plan.decision.bundle
    old = bundle.scene_plan.scenes
    if any(len(s.concept_ids) != 1 or s.dependency_ids for s in old):
        raise GenerationError("Creative regrouping requires independent source scenes.")
    ids = [s.concept_ids[0] for s in old]
    if [c for group in groups for c in group] != ids:
        raise GenerationError("Creative grouping must preserve all source concepts in order.")
    by_id = {s.concept_ids[0]:s for s in old}
    scenes, mapping = [], {}
    for i, (group, purpose) in enumerate(zip(groups, purposes, strict=True)):
        members = [by_id[c] for c in group]
        first = members[0]
        union = lambda field: list(dict.fromkeys(v for s in members for v in getattr(s,field)))
        scene = first.model_copy(update={"concept_ids":group,
            "objective_ids":union("objective_ids"),"strategy_ids":union("strategy_ids"),"order":i,
            "purpose":purpose,"dependency_ids":[]})
        scenes.append(scene)
        for member in members:
            mapping[member.scene_id] = scene.scene_id
    scene_plan = bundle.scene_plan.model_copy(update={"scenes":scenes})
    bundle = bundle.model_copy(update={"scene_plan":scene_plan})
    coverage = [c.model_copy(update={"scene_ids":list(dict.fromkeys(mapping[s] for s in c.scene_ids))})
                for c in decision.coverage]
    return plan.model_copy(update={"decision":decision.model_copy(update={"bundle":bundle,"coverage":coverage})})


def build(job_id, explanation, instructions, supporting, snapshot, images=(), creative_advice=None,
          creative_direction=None, general_direction=None, recovery_direction=False, cancel=None):
    plan = plan_intelligence(IntelligenceInput(job_id=job_id, explanation=explanation,
        instructions=instructions or "", supporting=supporting, language="en-US"), snapshot=snapshot, block_chars=240)
    if re.search(r"(?im)^\s*(?:objective\s*:\s*)?(?:simulate|animate|execute code|run code)\s*:", explanation):
        raise GenerationError("This request requires an unsupported simulation, animation or code execution.",
                              report=plan_summary(plan))
    from ..veim.preflight import abstain_without_content
    if abstain_without_content(explanation, instructions or ""):
        raise GenerationError("This request needs source content. Provide an explanation or a verified reference.")
    if not plan.review_passed or not plan.decision or plan.decision.feasibility != "feasible":
        raise GenerationError("The explanation has unresolved objectives or unsupported requirements. Review its structure and instructions.",
                              report=plan_summary(plan))
    source_order = ([c for scene in plan.decision.bundle.scene_plan.scenes for c in scene.concept_ids]
                    if general_direction is not None else [])
    primary_blocks = [b for b in plan.blocks if b.source_id == "src_primary"]
    lesson = gate_lesson(primary_blocks)
    teaching = None
    if not creative_direction and not supporting and not images and lesson:
        from ..intelligence.gate_teaching import gate_teaching_plan
        teaching = gate_teaching_plan(primary_blocks, lesson)
    if creative_direction is not None:
        if creative_advice or supporting or images:
            raise GenerationError("Creative direction requires the original local gate lesson only.")
        plan, creative_direction = reframe_creative(plan, creative_direction)
    if general_direction is not None:
        from ..intelligence.general_direction import LessonDirection
        if creative_advice or supporting or images:
            raise GenerationError("General direction cannot be combined with other creative inputs.")
        general_direction = LessonDirection.model_validate(general_direction)
        texts = {key("con", b): b.text for b in plan.blocks if b.source_id == "src_primary"}
        general_direction.validate_sources(texts, source_order)
        if creative_direction:
            general_direction.validate_single_scenes(texts, source_order)
        elif not teaching and any(len(s.sources) > 1 for s in general_direction.scenes):
            if any(len(s.sources) > 1 and s.method in ("logic", "formula", "code", "graph")
                   for s in general_direction.scenes):
                raise GenerationError("Verified domain scenes cannot be regrouped.")
            plan = reframe_groups(plan, [s.sources for s in general_direction.scenes],
                                  [s.rationale for s in general_direction.scenes])
    teaching_by_scene = {}
    if teaching:
        by_start = {b.start: key("con", b) for b in primary_blocks}
        groups = [[by_start[start] for start in group.starts] for group in teaching]
        original_order = [c for s in plan.decision.bundle.scene_plan.scenes for c in s.concept_ids]
        if [c for group in groups for c in group] != original_order:
            teaching = None
        else:
            plan = reframe_groups(plan, groups, ["Teach " + g.kind.replace("_", " ") for g in teaching])
            teaching_by_scene = {group[0]: t for group, t in zip(groups, teaching, strict=True)}
    scenes = plan.decision.bundle.scene_plan.scenes
    if not 1 <= len(scenes) <= 16:
        raise GenerationError("This local renderer supports at most 16 scenes per job.", report=plan_summary(plan))
    if not snapshot.entries["narration_specification"].available:
        raise GenerationError("Local Kokoro narration is unavailable. Install the documented local model and dependencies.", report=plan_summary(plan))
    inv = prepare_invocations(plan)
    extras, rendered, validations = [], [], []
    blocks = {key("con", b): b for b in plan.blocks if b.source_id == "src_primary"}
    from ..intelligence.array_teaching import search_directions, search_narration
    try:
        array_directions = search_directions(primary_blocks) if not supporting and not images else {}
    except ValueError as exc:
        raise GenerationError(str(exc), report=plan_summary(plan)) from None
    profiles = {p.concept_id:p for p in plan.learning_profiles}
    directed = {}
    if general_direction is not None:
        directed = {cid:s for s in general_direction.scenes for cid in s.sources}
    # Only trusted internal callers may supply advice, already obtained through
    # the separately authorized provider. It cannot add source or change states.
    advice = {cid: CreativeAdvice.model_validate(value) for cid, value in (creative_advice or {}).items()}
    if not set(advice) <= set(blocks):
        raise GenerationError("Creative advice refers to an unknown source concept.", report=plan_summary(plan))
    used_advice = set()
    inferred = None if lesson else inferred_gate(list(blocks.values()))
    linear_context, linear_remaining = None, 0
    signal_names, signal_remaining = None, 0
    previous_visual = {}
    from ..intelligence.local_visual import local_visual_enabled, request_visuals
    local_results = {}
    if (local_visual_enabled() and not any((supporting, images, creative_advice, creative_direction, general_direction))
            and not teaching):
        candidates = []
        for s in scenes:
            if len(s.concept_ids) != 1:
                continue
            block = blocks[s.concept_ids[0]]
            display, _, structured = presentation(block, lesson, inferred)
            if (block.kind in ("code", "calculation") or structured or
                    direct_scene(display if structured or lesson else block.text, structured, block.kind == "code")):
                continue
            candidates.append({"id": s.scene_id, "source": block.text, "narration": narration_text(block.text),
                "objectives": [o.description for c in plan.decision.bundle.concepts
                               if c.concept_id in s.concept_ids for o in c.learning_objectives]})
        local_results = request_visuals(candidates[:8], cancel)
        for item in candidates[8:]:
            local_results[item["id"]] = {"error": "scene_budget"}
        # Record every attempt before compiling: a failure in the first scene
        # must not hide the remaining model decisions from the job report.
        for sid, item in local_results.items():
            plan.visual_planning.append({"scene_id": sid, "attempts": item.get("attempts", []),
                "state": item.get("error", "invalid_proposal"),
                **({"model": item["model"], "revision": item["revision"]} if "model" in item and "revision" in item else {}), **(
                    {"mode": item["proposal"]["mode"], "required": item["proposal"]["required"],
                     "proposal": item["proposal"]} if item.get("proposal") else {})})
    for scene_index, scene in enumerate(scenes):
        next_visual = {}
        teaching_scene = teaching_by_scene.get(scene.concept_ids[0])
        authored = creative_direction.scenes[scene_index] if creative_direction else None
        caps = {c.capability for c in scene.contributions}
        if caps - {"screen_content", "code_analysis", "math_calculation", "mind_map_specification",
                   "diagram_specification", "narration_specification", "subtitle_specification"}:
            raise GenerationError("A requested visual capability is unsupported by the local text renderer.", report=plan_summary(plan))
        source = [blocks[c].text for c in scene.concept_ids]
        for st in plan.prepared.structures:
            if st.concept_id in scene.concept_ids:
                source.extend(p.text for p in st.parts if any(r.source_id != "src_primary" for r in p.sources))
        visuals, scripts, visual_specs = [], [], []
        for cid in scene.concept_ids:
            block = blocks[cid]
            display, spoken, spec = presentation(block, lesson, inferred)
            visuals.append(display if spec or lesson else block.text)
            scripts.append(spoken if spec or lesson else narration_text(block.text))
            if spec:
                visual_specs.append(spec)
        # Supporting text remains source linked and is never interpreted as markup.
        supporting_text = source[len(scene.concept_ids):]
        visual = "\n".join([*visuals, *supporting_text])
        script = "\n".join([*scripts, *(narration_text(s) for s in supporting_text)])
        if len(visual_specs) > 1 and not authored and not teaching_scene:
            raise GenerationError("A scene contains multiple structured visuals.", report=plan_summary(plan))
        visual_spec = visual_specs[0] if visual_specs else None
        if teaching_scene:
            script = teaching_scene.script
            visual_spec = {"mode": "compare" if teaching_scene.kind == "gate_compare" else
                           "sequence" if teaching_scene.order else "cycle", "gate": lesson.gate}
            if teaching_scene.order:
                visual_spec["order"] = teaching_scene.order
        if authored:
            script = " ".join(b.narration for b in authored.beats)
        semantic_direction = directed.get(scene.concept_ids[0]) if not authored else None
        semantic_intent = semantic_direction.semantic_intent if semantic_direction else None
        if semantic_intent:
            script = semantic_intent.narration
        if not script or len(script) > 600 or len(visual) > 1200:
            raise GenerationError("A scene exceeds the local narration or display limit.", report=plan_summary(plan))
        code = any(blocks[c].kind == "code" for c in scene.concept_ids)
        math = any(blocks[c].kind == "calculation" for c in scene.concept_ids)
        # Use the vector director only for a single, locally checked concept.
        # Other scenes keep the existing renderer and source-linked narration.
        motion = (teaching_scene.motion(lesson.gate) if teaching_scene else
                  direct_scene(visual, visual_spec, code) if not authored and len(scene.concept_ids) == 1
                  and not supporting_text and importlib.util.find_spec("resvg_py") else None)
        array_direction = (array_directions.get(blocks[scene.concept_ids[0]].start)
                           if len(scene.concept_ids) == 1 and not authored and not supporting_text
                           and not motion and not code and importlib.util.find_spec("resvg_py") else None)
        if array_direction:
            trace, trace_mode = array_direction
            motion = MotionPlan(
                kind="array_trace", title="Linear search", trace=trace, trace_mode=trace_mode)
            script = search_narration(blocks[scene.concept_ids[0]].text, trace, trace_mode)
            if len(script) > 600:
                raise GenerationError("The checked search narration exceeds the local scene limit.")
        # Carry only explicit signal definitions into nearby application scenes.
        from ..intelligence.logic_scene import signal_aliases
        aliases = signal_aliases(visual) if inferred and not authored and not teaching_scene else None
        if aliases:
            signal_names, signal_remaining = aliases, 3
        elif signal_remaining:
            signal_remaining -= 1
            if not any(re.search(r"(?i)\b" + re.escape(v.split()[-1]) + r"s?\b", visual)
                       for v in signal_names.values()) and not re.search(r"(?i)\bwhen\s+A\s*=", visual):
                signal_names, signal_remaining = None, 0
        else:
            signal_names = None
        contextual = bool(signal_names and inferred and not authored and not teaching_scene)
        if contextual and not motion and not code and not supporting_text:
            from ..intelligence.gate_lesson import expected_rows
            motion = MotionPlan(kind="gate_rule", title=inferred.upper() + " gate", gate=inferred,
                                rows=[list(row) for row in expected_rows(inferred)])
            # The render boundary requires the same checked gate visual as
            # other gate scenes, even when the source only defines aliases.
            visual_spec = {"mode": "cycle", "gate": inferred}
        continuation_role = None
        # Carry a checked formula only into explicitly related source passages.
        # The legacy research flag remains accepted for existing callers.
        from ..intelligence.recovery_direction import continuation
        try:
            link = (continuation(visual, linear_context, linear_remaining, allow_generic=recovery_direction)
                    if not motion and len(scene.concept_ids) == 1 and not supporting_text
                    and not code and not visual_spec and not authored else None)
        except ValueError as exc:
            raise GenerationError(str(exc), report=plan_summary(plan)) from None
        if link:
            motion, continuation_role = link
            linear_remaining -= 1
        elif motion and motion.kind == "linear":
            linear_context, linear_remaining = motion, 3
        else:
            linear_context, linear_remaining = None, 0
        direction = directed.get(scene.concept_ids[0]) if not authored else None
        if direction and (direction.universal or direction.visual_proposal or direction.semantic_intent) and motion:
            raise GenerationError("A contextual domain adapter conflicts with the universal composition.",
                                  report=plan_summary(plan))
        if direction and not teaching_scene:
            expected = ("logic" if motion and motion.gate else "formula" if motion and motion.kind == "linear"
                        else "code" if motion and motion.kind == "stack" else None)
            # The catalog sees isolated source passages. A checked continuation
            # or signal context may add a domain adapter after cataloging.
            derived_method = (contextual or continuation_role) and direction.method in (
                "statement", "sequence", "comparison", "relationship")
            if (expected and direction.method != expected and not derived_method) or (not expected and direction.method in
                    ("logic", "formula", "code", "graph")):
                raise GenerationError("Directed method does not match the verified local capability.")
            if direction.method == "graph" or visual_spec and not expected:
                raise GenerationError("Directed scene requires an unavailable domain adapter.")
        scene_advice = advice.get(scene.concept_ids[0]) if len(scene.concept_ids) == 1 else None
        if direction and motion:
            scene_advice = CreativeAdvice(strategy=direction.strategy, focus="relationships",
                composition=direction.focus, choreography=direction.motion, narration_style="direct",
                rationale=direction.rationale)
        if motion and not authored and not teaching_scene:
            script = directed_narration(motion, script)
            cue = narration_cue(motion, scene_advice.narration_style) if scene_advice else ""
            if cue:
                script = cue + " " + script
            if len(script) > 600:
                raise GenerationError("Directed narration exceeds the local scene limit.", report=plan_summary(plan))
        if direction and direction.bridge and not teaching_scene:
            script += " " + direction.bridge
            if len(script) > 600:
                raise GenerationError("Directed narration exceeds the local scene limit.")
        cinema = None
        if authored:
            from ..intelligence.creative_contract import compile_scene
            cinema = compile_scene(authored,scene.concept_ids,scene.objective_ids)
            if general_direction:
                from ..intelligence.general_direction import guide_authored_scene
                if any(directed[c].method != "logic" for c in scene.concept_ids):
                    raise GenerationError("Authored logic requires matching source guidance.")
                cinema = guide_authored_scene(cinema, [directed[c] for c in scene.concept_ids])
            motion = cinema.motion
        elif teaching_scene:
            from ..intelligence.gate_teaching import teaching_storyboard
            from ..intelligence.general_direction import guide_authored_scene
            cinema = teaching_storyboard(teaching_scene, lesson.gate, scene.concept_ids, scene.objective_ids)
            if general_direction:
                cinema = guide_authored_scene(cinema, [directed[c] for c in scene.concept_ids])
            backend = os.getenv("VIZELUNE_CINEMATIC_BACKEND", "vector")
            if backend not in ("vector", "manim"):
                raise GenerationError("Unknown local cinematic backend.")
            cinema = cinema.model_copy(update={"backend": backend})
        elif motion:
            backend = os.getenv("VIZELUNE_CINEMATIC_BACKEND", "vector")
            if backend not in ("vector", "manim"):
                raise GenerationError("Unknown local cinematic backend.", report=plan_summary(plan))
            if scene.concept_ids[0] in advice:
                used_advice.add(scene.concept_ids[0])
            if motion.gate:
                from ..intelligence.logic_scene import logic_storyboard
                from ..intelligence.gate_teaching import polish_gate_board
                cinema = logic_storyboard(motion, script, scene.concept_ids, scene.objective_ids,
                                          None if direction else scene_advice)
                cinema = polish_gate_board(cinema)
                if contextual and motion.kind == "gate_rule":
                    from ..intelligence.logic_scene import label_signals
                    cinema = label_signals(cinema, signal_names)
            else:
                cinema = storyboard(motion, advice=None if direction else scene_advice, narration=script, concept_ids=scene.concept_ids,
                                    objective_ids=scene.objective_ids)
                if continuation_role:
                    from ..intelligence.recovery_direction import continue_linear
                    cinema = continue_linear(cinema, continuation_role)
            if direction:
                from ..intelligence.general_direction import guide_authored_scene
                cinema = guide_authored_scene(cinema, [direction])
            cinema = cinema.model_copy(update={"backend": backend})
        elif not authored and (len(scene.concept_ids) == 1 or direction) and not supporting_text and not images and not re.search(r"(?im)^\s*graph\s*:", visual) and not visual_spec and not code and not math and not caps - {"screen_content", "narration_specification", "subtitle_specification"} and importlib.util.find_spec("resvg_py"):
            from ..intelligence.general_direction import automatic_scene, compose_teaching_scene
            from ..intelligence.universal_planner import universal_board, visual_positions
            source_text = blocks[scene.concept_ids[0]].text
            choice = getattr(direction, "universal", None) if direction else None
            proposal = getattr(direction, "visual_proposal", None) if direction else None
            required_visual = bool(re.search(r"(?i)\b(?:must (?:show|animate|simulate|visualize)|(?:animation|simulation|diagram|visual demonstration) (?:is )?required)\b", source_text))
            local = local_results.get(scene.scene_id)
            diagnostic = None
            if semantic_intent:
                from ..intelligence.semantic_visual_intent import compile_intent, IntentError
                from ..engines.cinematic_render import universal_preview
                try:
                    candidate, _, _ = compile_intent(semantic_intent, source_text, scene.concept_ids[0])
                    candidate = candidate.model_copy(update={"concept_ids":scene.concept_ids,
                                                              "objective_ids":scene.objective_ids})
                    cinema, preview = universal_preview(candidate)
                    diagnostic = {"scene_id":scene.scene_id, "state":"semantic_intent", "preview":preview}
                    plan.visual_planning.append(diagnostic)
                except (IntentError, ValueError) as exc:
                    reason = exc.code if isinstance(exc, IntentError) else "preview_rejected"
                    plan.visual_planning.append({"scene_id":scene.scene_id, "state":"semantic_intent_rejected",
                                                "reason":reason})
                    raise GenerationError("The semantic visual intent could not be resolved safely.",
                                          report=plan_summary(plan)) from None
            if proposal:
                from ..intelligence.visual_intelligence import compile_proposal, rejection_reason
                from ..engines.cinematic_render import universal_preview
                diagnostic = {"scene_id": scene.scene_id, "mode": proposal.mode, "required": proposal.required,
                              "state": "authorized_model", "proposal": proposal.model_dump(mode="json")}
                plan.visual_planning.append(diagnostic)
                try:
                    result = compile_proposal(proposal, source_text, script, scene.concept_ids, scene.objective_ids)
                    if result:
                        cinema, preview = universal_preview(result[0])
                        diagnostic.update(state="model_visual", preview=preview)
                    elif proposal.mode == "unresolved":
                        diagnostic["state"] = "model_unresolved"
                except (ValueError, TypeError, IndexError) as exc:
                    diagnostic["state"] = "compiler_or_preview_rejected"
                    diagnostic["reason"] = rejection_reason(exc)
            if local:
                from ..intelligence.visual_intelligence import compile_proposal, rejection_reason
                from ..engines.cinematic_render import universal_preview
                proposal = local.get("proposal")
                diagnostic = next(d for d in plan.visual_planning if d["scene_id"] == scene.scene_id)
                if proposal:
                    diagnostic["mode"] = proposal["mode"]
                    diagnostic["required"] = proposal["required"]
                    diagnostic["proposal"] = proposal
                    try:
                        result = compile_proposal(proposal, source_text, script, scene.concept_ids, scene.objective_ids)
                        if result:
                            candidate, _ = result
                            cinema, preview = universal_preview(candidate)
                            diagnostic.update(state="model_visual", preview=preview)
                        else:
                            diagnostic["state"] = ("model_text_unverified" if proposal["mode"] == "text"
                                                   else "model_unresolved")
                    except (ValueError, TypeError, IndexError) as exc:
                        diagnostic["state"] = "compiler_or_preview_rejected"
                        diagnostic["reason"] = rejection_reason(exc)
            if not cinema and (not direction or choice or proposal):
                try:
                    result = universal_board(source_text, script, scene.concept_ids, scene.objective_ids, choice,
                                             previous=previous_visual)
                    if result:
                        if (required_visual or diagnostic and diagnostic.get("required")) and result[1].unrepresented_count:
                            if diagnostic:
                                diagnostic["fallback"] = "unresolved_partial_source"
                            raise GenerationError("A required visual could not be planned safely.", report=plan_summary(plan))
                        cinema = result[0]
                        next_visual = visual_positions(result[2])
                except ValueError:
                    raise GenerationError("A source relationship could not be composed safely.",
                                          report=plan_summary(plan)) from None
                if diagnostic and cinema:
                    diagnostic["fallback"] = "deterministic_visual"
            if diagnostic and not cinema and (diagnostic["state"] != "model_text_unverified"):
                diagnostic["fallback"] = "unresolved"
                raise GenerationError("A required visual could not be planned safely.", report=plan_summary(plan))
            if not cinema:
                if required_visual:
                    raise GenerationError("A required visual capability is unresolved.", report=plan_summary(plan))
                if diagnostic:
                    if diagnostic["state"] != "model_text_unverified":
                        diagnostic["fallback"] = "unresolved"
                        raise GenerationError("A required visual could not be planned safely.", report=plan_summary(plan))
                    diagnostic["fallback"] = "legacy_text_unverified"
                generic = (direction if direction and not proposal else
                           automatic_scene(scene.concept_ids[0], source_text, profiles[scene.concept_ids[0]]))
                if generic:
                    cinema = compose_teaching_scene(generic, scene.concept_ids, scene.objective_ids, script)
            if not diagnostic:
                plan.visual_planning.append({"scene_id": scene.scene_id,
                    "state": "deterministic_visual" if cinema and cinema.universal_evidence else "legacy_text_unverified",
                    "reason": "source_relationships" if cinema and cinema.universal_evidence else "no_supported_composition"})
            if cinema:
                motion = cinema.motion
        if direction and not cinema:
            raise GenerationError("Directed scene has no supported local renderer.")
        fps = 30 if motion else 24
        gates = [re.search(r"(?i)\b(AND|OR|NAND|NOR|XOR|XNOR|NOT)\s+gate\b", blocks[c].text)
                 for c in scene.concept_ids]
        gate_names = {m.group(1).lower() for m in gates if m}
        if len(gate_names) > 1:
            raise GenerationError("A scene contains multiple gate types; separate them into sections.", report=plan_summary(plan))
        if authored:
            # Bind the authored visuals to the same independently computed table
            # required by E23; never bypass the existing simulation consistency check.
            gate = "xor"
            visual_spec = {"mode":"sequence", "gate":gate,
                           "order":list(dict.fromkeys(b.row for b in authored.beats))}
        elif visual_spec:
            gate = visual_spec.get("gate")
        elif motion and motion.gate:
            gate = motion.gate
        elif lesson:
            gate = None
        else:
            gate = next(iter(gate_names), None)
        if gate:
            from .quality import explicit_gate_claim
            if explicit_gate_claim(visual, gate) is False:
                raise GenerationError("The stated gate output conflicts with the ideal Boolean table.", report=plan_summary(plan))
        candidates = [(len(i["terms"] & set(re.findall(r"[a-z]{3,}", visual.lower()))), i) for i in images]
        best = max((score for score, _ in candidates), default=0)
        matches = [i for score, i in candidates if score == best and score > 0]
        image = matches[0] if len(matches) == 1 else None
        diagram_cap = next((c for c in ("mind_map_specification", "diagram_specification") if c in caps), None)
        points = graph_points(visual)
        if (image or points) and diagram_cap or image and points:
            raise GenerationError("A scene cannot display both a source image and a diagram.", report=plan_summary(plan))
        diagram_task = request_id(scene.scene_id, diagram_cap) if diagram_cap else None
        tid = "timeline_" + hashlib.sha256(scene.scene_id.encode()).hexdigest()[:16]
        def add(cap, payload, args, deps=()):
            engine, kind, output = BINDINGS[cap]
            rid = request_id(scene.scene_id, cap)
            req = EngineRequest(contract_version="1.0.0", request_id=rid, job_id=job_id, engine_id=engine,
                capability=cap, scene_ids=[scene.scene_id], concept_ids=scene.concept_ids,
                payload={"kind": kind, **payload}, constraints={"max_attempts": 1}, output_kind=output,
                trace_id="trace_" + scene.scene_id.removeprefix("scene_"))
            item = Invocation(request=req, arguments=args, dependencies=list(deps))
            if cap in caps:
                inv[(scene.scene_id, cap)] = item
            else:
                extras.append(item)
            return rid
        def dep(*ids):
            return [Dependency(task_id=i, kind="data") for i in ids]
        def ref(rid, field):
            return {"$ref": rid, "path": [field]}
        def asset(rid):
            return {"$asset": rid}
        if points:
            diagram_task = add("graph_specification", {"representation": "graph", "description": "Source numeric points"},
                {"points": points, "x_label": "x", "y_label": "y"})
        screen = add("screen_content", {"representation": "screen_content", "description": "Source scene"},
                     {"heading": "Source scene", "text": visual})
        voice = add("narration_specification", {"language": "en-US", "content": script}, {})
        subs = add("subtitle_specification", {"language": "en-US", "text": script},
                   {"duration_us": ref(voice, "duration_us"), "token_timing": ref(voice, "token_timing")}, dep(voice))
        image_task = None
        if image:
            image_task = add("source_asset_specification", {"source_ids": [image["id"]]},
                             {"source_id": image["id"], "size": [560, 480], "format": "png"})
        gate_task = None
        if gate:
            gate_task = add("simulation_specification", {"states": ["state_0", "state_1"]},
                            {"gate": gate, "bits": 1, "ticks": 1})
        math_task = request_id(scene.scene_id, "math_calculation") if "math_calculation" in caps else None
        layout_deps = dep(*(t for t in (math_task, gate_task) if t))
        def layout(field):
            return {"$layout": {"mode": "text", "scene_id": scene.scene_id,
                "plan_id": plan.decision.bundle.scene_plan.plan_id, "text": visual,
                "duration_us": ref(voice, "duration_us"), "audio": asset(voice), "cues": ref(subs, "cues"),
                "field": field, "kind": "code" if code else "formula" if math else "text",
                "gate": None if visual_spec else gate,
                "gate_table": ref(gate_task, "truth_table") if gate_task and not visual_spec else None,
                "result": ref(math_task, "exact") if math_task else None,
                "image": bool(image_task or diagram_task or visual_spec)}}
        compose = add("composition_specification", {"timeline_id": tid},
            {"timeline": layout("timeline"), "layers": layout("layers"), "cues": ref(subs, "cues"),
             "duration_us": ref(voice, "duration_us"), "audio_key": asset(voice),
             "fps": fps,
             "diagram_key": asset(diagram_task) if diagram_task else None},
            [*dep(voice, subs, screen), *layout_deps, *(dep(diagram_task) if diagram_task else [])])
        sync = add("timeline_specification", {"timeline_id": tid},
            {"timeline": ref(compose, "timeline"), "audio_key": asset(voice), "cues": ref(subs, "cues"), "fps": fps},
            dep(compose, voice, subs))
        render = add("render_manifest", {"timeline_id": tid},
            {"timeline": ref(sync, "timeline"), "layers": layout("layers"), "cues": ref(subs, "cues"),
             "duration_us": ref(voice, "duration_us"), "audio_key": asset(voice),
             "renderer": "ffmpeg", "fps": fps, "motion_plan": motion.model_dump() if motion else None,
             "storyboard": cinema.model_dump() if cinema else None,
             "diagram_key": asset(diagram_task) if diagram_task else None,
             "diagram_data": {"$ref": diagram_task, "path": []} if diagram_task else None,
             "structured_visual": ({**visual_spec, "rows": ref(gate_task, "truth_table")}
                                   if gate_task and visual_spec else visual_spec),
             "image_key": asset(image_task) if image_task else None},
            [*dep(sync, voice, subs), *layout_deps, *(dep(image_task) if image_task else []),
             *(dep(diagram_task) if diagram_task else [])])
        validation = add("validation_report", {"target": {"kind": "scene", "id": scene.scene_id},
            "criteria": [{"category": "composition_quality", "criterion": "Check streams, signature and caption intervals."}]},
            {"category": "composition_quality", "checks": [["signature", asset(render), "mp4"],
                ["media_stream", asset(render), "video"], ["media_stream", asset(render), "audio"],
                ["subtitle_intervals", ref(subs, "cues"), ref(voice, "duration_us")]]}, dep(render, subs, voice))
        rendered.append(render)
        validations.append(validation)
        previous_visual = next_visual
    if set(advice) != used_advice:
        raise GenerationError("Creative advice has no supported visual scene.", report=plan_summary(plan))
    limits = Limits(concurrency=2, max_tasks=200, run_seconds=1800)
    execution = compile_plan(plan.decision, snapshot, inv, uuid4(), limits, extras=extras)
    if execution.unresolved:
        raise GenerationError("Required local engine inputs are unavailable.", report=plan_summary(plan))
    return plan, execution, rendered, validations
