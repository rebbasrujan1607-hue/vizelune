"""Evidence from the executed scene manifests, separate from planned coverage."""
import itertools
import re
import ast

from ..intelligence.knowledge import key
from ..intelligence.gate_lesson import expected_rows, gate_lesson, inferred_gate, presentation, role_for
from ..intelligence.director import MotionPlan, directed_narration
from ..intelligence.cinematic import Storyboard
from .pipeline import GenerationError, narration_text


def compact(text):
    return "".join(text.split())


def gate_expected(gate, bits):
    a = bool(bits[0])
    if gate == "not":
        return int(not a)
    b = bool(bits[1])
    return int({"and": a and b, "or": a or b, "nand": not (a and b),
                "nor": not (a or b), "xor": a != b, "xnor": a == b}[gate])


def verify_gate(gate, rows):
    if gate not in {"and", "or", "nand", "nor", "xor", "xnor", "not"}:
        return False
    width = 1 if gate == "not" else 2
    expected = {(*bits, gate_expected(gate, bits)) for bits in itertools.product((0, 1), repeat=width)}
    return (isinstance(rows, list) and len(rows) == len(expected)
            and all(isinstance(r, list) and all(type(v) is int for v in r) for r in rows)
            and {tuple(r) for r in rows} == expected)


def explicit_gate_claim(text, gate):
    """Check only the explicit 'inputs one and zero, output is zero' form."""
    m = re.search(r"(?i)for inputs (zero|one|0|1) and (zero|one|0|1),?\s*(?:the )?output is (zero|one|0|1)\b", text)
    if not m or gate == "not":
        return None
    values = {"zero": 0, "one": 1, "0": 0, "1": 1}
    a, b, out = (values[x.lower()] for x in m.groups())
    return gate_expected(gate, (a, b)) == out


def python_structure(source, nodes):
    """Compare E08 locations to Python's independent parser, without executing code."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return False
    kinds = {ast.ClassDef: "class_definition", ast.FunctionDef: "function_definition",
             ast.AsyncFunctionDef: "function_definition", ast.For: "for_statement",
             ast.While: "while_statement", ast.If: "if_statement"}
    found = {(n["type"], n["start_line"]) for n in nodes}
    return all((kinds[type(n)], n.lineno) in found for n in ast.walk(tree) if type(n) in kinds)


def teaching_evidence(board, script, caption_matches):
    """Describe executed scene evidence without treating links as semantic proof."""
    objects = board.objects if board else []
    diagrams = [o.id for o in objects if o.shape in ("path", "circle")]
    text = [o.id for o in objects if o.shape == "text" and o.text]
    return {"visual_objects": diagrams, "text_objects": text,
            "visual_kind": board.motion.kind if board else "legacy_layout",
            "narration_script_present": bool(script), "caption_script_match": caption_matches,
            "rendered_pixels": "not_independently_verified", "spoken_meaning": "unverified",
            "educational_effectiveness": "requires_review"}


def audit(plan, execution, results, renders):
    """Check source text against executed render manifests and narration scripts.

    This does not recognize speech, read pixels, or certify the meaning of a claim.
    """
    tasks = {t.task_id: t for t in execution.tasks}
    blocks = {key("con", b): b for b in plan.blocks if b.source_id == "src_primary"}
    structures = {s.concept_id: s for s in plan.prepared.structures}
    concepts = {c.concept_id: c for c in plan.decision.bundle.concepts}
    scenes = plan.decision.bundle.scene_plan.scenes
    primary = [b for b in plan.blocks if b.source_id == "src_primary"]
    lesson = gate_lesson(primary)
    gate = None if lesson else inferred_gate(primary)
    teaching = {}
    if lesson:
        from ..intelligence.gate_teaching import gate_teaching_plan
        groups = gate_teaching_plan(primary, lesson)
        if groups:
            by_start = {b.start: key("con", b) for b in primary}
            by_members = {tuple(by_start[s] for s in g.starts): g for g in groups}
            teaching = {s.scene_id: by_members[tuple(s.concept_ids)] for s in scenes
                        if tuple(s.concept_ids) in by_members}
    objective_rows, checks, audiovisual, standard_inputs = {}, [], [], []
    originals = {"src_primary": plan.original.explanation, **{s.source_id: s.text for s in plan.original.supporting}}
    for scene, render_id in zip(scenes, renders, strict=True):
        manifest = results[render_id]["data"]["manifest"]
        layers = compact(" ".join(l.get("text", "") for l in manifest["layers"]))
        captions = compact(" ".join(c["text"] for c in manifest["cues"]))
        scene_tasks = [t for t in tasks.values() if t.scene_id == scene.scene_id]
        voice = next(t for t in scene_tasks if t.request.capability == "narration_specification")
        script = compact(voice.request.payload.content)
        motion = MotionPlan.model_validate(manifest["motion_plan"]) if manifest.get("motion_plan") else None
        board = Storyboard.model_validate(manifest["storyboard"]) if manifest.get("storyboard") else None
        teaching_scene = teaching.get(scene.scene_id)
        if teaching_scene and (not board or board.motion != teaching_scene.motion(lesson.gate)
                               or compact(board.narration) != compact(teaching_scene.script)):
            raise GenerationError("The gate teaching scene differs from its checked source plan.")
        if board and (board.motion != motion or set(board.concept_ids) != set(scene.concept_ids)
                      or set(board.objective_ids) != set(scene.objective_ids)
                      or compact(board.narration) != script):
            raise GenerationError("The cinematic storyboard differs from the source plan.")
        if board:
            checks.append({"scene_id": scene.scene_id, "check": "cinematic_layout",
                           **manifest.get("cinematic_validation", {})})
            if board.universal_evidence:
                evidence = board.universal_evidence
                source_text = " ".join(blocks[c].text for c in scene.concept_ids)
                if (compact(evidence.source_text) != compact(source_text) or
                        any(not 0 <= a < b <= len(evidence.source_text) for _, a, b in evidence.relations) or
                        any(not 0 <= a < b <= len(evidence.source_text) for a, b in evidence.unrepresented)):
                    raise GenerationError("Universal visual source evidence changed.")
                checks.append({"scene_id": scene.scene_id, "check": "universal_visual_source",
                    "state": "source_asserted", "relations": evidence.relations,
                    "unrepresented": evidence.unrepresented, "unrepresented_count": evidence.unrepresented_count,
                    "scope": evidence.scope,
                    "visual_objects": evidence.object_ids})
        excerpts = []
        if board and board.motion.kind == "concept":
            groups = {}
            for obj in board.objects:
                if obj.id.startswith("v.") and obj.shape == "text":
                    groups.setdefault(obj.id.rsplit(".", 1)[0], []).append(obj.text)
            excerpts = [" ".join(lines) for lines in groups.values()]
            source = compact(" ".join(blocks[c].text for c in scene.concept_ids))
            if any(compact(excerpt) not in source for excerpt in excerpts):
                raise GenerationError("A visual excerpt differs from its source.")
        standard_inputs.append((scene.scene_id, board, {c: blocks[c].text for c in scene.concept_ids},
                                manifest.get("cinematic_validation"), bool(manifest.get("cues"))))
        if motion and motion.gate:
            from ..engines.motion import gate_state
            if not verify_gate(motion.gate, motion.rows):
                raise GenerationError("The motion truth table is invalid.")
            for i, row in enumerate(motion.rows):
                if gate_state(motion, i)[-1] != row[-1]:
                    raise GenerationError("A motion state conflicts with the gate table.")
            checks.append({"scene_id": scene.scene_id, "check": "motion_gate_states",
                           "state": "passed", "states": len(motion.rows)})
        if motion and manifest["fps"] != 30:
            raise GenerationError("Vector motion timing differs from the approved frame rate.")
        voice_data = results[voice.task_id]["data"]
        cues = manifest["cues"]
        previous, gaps = 0, []
        for cue in cues:
            if not previous <= cue["start"] < cue["end"] <= manifest["frames"]:
                raise GenerationError("Rendered subtitle timing is invalid.")
            gaps.append(cue["start"] - previous)
            previous = cue["end"]
        gaps.append(manifest["frames"] - previous)
        if any(not 0 <= layer["y"] < 280 for layer in manifest["layers"]):
            raise GenerationError("A visual layer exceeds the subtitle safe area.")
        motion_events = []
        frame_checks = []
        if motion and motion.kind == "array_trace":
            from ..veim.trace import replay
            states = replay(motion.trace)
            comparisons = sum(s["op"] == "compare" for s in states)
            if not comparisons or any(c.get("layout_issues") for c in
                                      [manifest.get("cinematic_validation", {})]):
                raise GenerationError("The array trace or layout is invalid.")
            checks.append({"scene_id": scene.scene_id, "check": "array_trace_states",
                           "state": "passed", "comparisons": comparisons,
                           "scope": "Checked declarative comparisons; pixels not independently decoded."})
        if motion:
            from ..engines.motion import event_schedule
            motion_events = [{"frame": frame, "state_index": index} for frame, index in
                             event_schedule(motion, manifest["frames"], cues)]
            if teaching_scene and teaching_scene.order and [e["state_index"] for e in motion_events] != teaching_scene.order:
                raise GenerationError("Worked gate cases do not match the scheduled logical states.")
            if board and motion.gate:
                from ..engines.cinematic_state import evaluate
                events = [(e["frame"],e["state_index"]) for e in motion_events]
                anchors = manifest.get("cinematic_validation", {}).get("cue_anchors", [])
                for i,(start,index) in enumerate(events):
                    end = events[i+1][0] if i+1 < len(events) else manifest["frames"]
                    frame = (start+end)//2
                    for obj in evaluate(board,frame,manifest["frames"],events,anchors):
                        if (obj["shape"] == "circle" and obj.get("role") in ("A", "B", "Y")
                                and obj["opacity"] > .95):
                            frame_checks.append({"frame":frame,"state_index":index,"object":obj["id"],
                                "role":obj["role"],"value":obj["signal"],"x":obj["x"],"y":obj["y"],
                                "radius":obj["radius"],"stroke":obj["width"]})
        audiovisual.append({"scene_id": scene.scene_id, "narration_us": voice_data["duration_us"],
            "frames": manifest["frames"], "fps": manifest["fps"], "cue_count": len(cues),
            "motion_kind": motion.kind if motion else None, "motion_events": motion_events,
            "decoded_frame_checks":frame_checks,
            "scene_padding_us": round(manifest["frames"] * 1_000_000 / manifest["fps"]) - voice_data["duration_us"],
            "cue_intervals_frames": [[c["start"], c["end"]] for c in cues],
            "max_caption_gap_frames": max(gaps), "caption_intervals_valid": True,
            "audio_metrics": voice_data.get("metrics", {})})
        for task in scene_tasks:
            cap, data = task.request.capability, results.get(task.task_id, {}).get("data", {})
            if cap == "simulation_specification":
                valid = verify_gate(task.arguments["gate"], data.get("truth_table"))
                claim = explicit_gate_claim(" ".join(blocks[c].text for c in scene.concept_ids), task.arguments["gate"])
                if not valid or claim is False:
                    raise GenerationError("A digital gate result conflicts with the supported Boolean check.")
                checks.append({"scene_id": scene.scene_id, "check": "ideal_gate_table",
                               "state": "passed", "explicit_claim": "passed" if claim else "unverified"})
            elif cap == "math_calculation":
                evidence = results[task.task_id].get("validation", [])
                checks.append({"scene_id": scene.scene_id, "check": "polynomial_coefficients",
                               "state": "passed" if "polynomial_coefficient_check" in evidence else "unverified"})
            elif cap == "code_analysis":
                source = task.request.payload.code.text.split("\n")
                nodes = data.get("nodes", [])
                valid = not data.get("syntax_errors", True) and bool(nodes) and all(
                    1 <= n["start_line"] <= n["end_line"] <= len(source) and
                    (not n.get("name") or n["name"] in "\n".join(source[n["start_line"]-1:n["end_line"]]))
                    for n in nodes)
                if task.request.payload.code.language == "python":
                    valid = valid and python_structure(task.request.payload.code.text, nodes)
                if not valid:
                    raise GenerationError("Code structure does not match the source.")
                checks.append({"scene_id": scene.scene_id, "check": "code_source_locations", "state": "passed",
                               "runtime_behavior": "not_executed"})
            elif cap == "graph_specification":
                expected = [list(p) for p in task.arguments["points"]]
                if data.get("points") != expected:
                    raise GenerationError("Graph points differ from the source data.")
                checks.append({"scene_id": scene.scene_id, "check": "graph_points", "state": "passed"})
        for cid in scene.concept_ids:
            source = [(blocks[cid].reference(), blocks[cid].text)]
            source.extend((ref, part.text) for part in structures[cid].parts for ref in part.sources
                          if ref.source_id != "src_primary")
            for objective in concepts[cid].learning_objectives:
                rows = objective_rows.setdefault(objective.objective_id, [])
                for ref, text in source:
                    display = spoken = narration_text(text)
                    spec = None
                    if ref.source_id == "src_primary" and (lesson or gate or "|" in text):
                        rendered, narrated, spec = presentation(blocks[cid], lesson, gate)
                        if lesson or spec:
                            display, spoken = rendered, narrated
                    if motion and ref.source_id == "src_primary":
                        if motion.kind == "array_trace":
                            from ..intelligence.array_teaching import search_narration
                            spoken = search_narration(text, motion.trace, motion.trace_mode)
                        else:
                            spoken = directed_narration(motion, spoken)
                    if spec and not teaching_scene:
                        actual = manifest.get("structured_visual") or {}
                        if any(actual.get(k) != v for k, v in spec.items()):
                            raise GenerationError("The structured visual differs from the source presentation.")
                        if "gate" in spec and sorted(map(tuple, actual.get("rows", []))) != expected_rows(spec["gate"]):
                            raise GenerationError("The displayed gate rows differ from the source.")
                    expected = compact(display)
                    expected_spoken = compact(spoken)
                    locator = ref.model_dump(mode="json").get("locator") or {}
                    original = originals.get(ref.source_id, "")
                    present = (locator.get("kind") == "text_range"
                               and original[locator["start"]:locator["end"]] == text)
                    row = {"scene_id": scene.scene_id, "source": ref.model_dump(mode="json"),
                           "source_present": bool(expected and present), "extracted": True, "planned": True,
                           "render_manifest": bool(expected and expected in layers),
                           "narration_script": bool(expected_spoken and expected_spoken in script),
                           "caption_text": bool(expected_spoken and expected_spoken in captions),
                           "visual_evidence": ("source_excerpts_only" if excerpts else
                                               "checked_array_trace" if motion and motion.kind == "array_trace" else
                                               "structured_domain" if motion and motion.gate else
                                               "not_independently_verified"),
                           "visual_excerpts": excerpts,
                           "semantic_correctness": "unverified", "spoken_audio": "not_transcribed"}
                    row["teaching_evidence"] = teaching_evidence(
                        board, script, row["caption_text"])
                    if teaching_scene and ref.source_id == "src_primary":
                        # The domain adapter represents the checked source through a
                        # canonical visual and a derived script, not verbatim slides.
                        row.update(render_manifest=bool(board and motion and motion.gate == lesson.gate),
                                   narration_script=script == compact(teaching_scene.script),
                                   caption_text=captions == compact(teaching_scene.script),
                                   visual_evidence="checked_gate_" + teaching_scene.kind)
                    if not all(row[k] for k in ("source_present", "render_manifest", "narration_script", "caption_text")):
                        raise GenerationError("A source passage is missing from a rendered scene or narration script.")
                    rows.append(row)
    expected_ids = {o.objective_id for c in concepts.values() for o in c.learning_objectives}
    if set(objective_rows) != expected_ids:
        raise GenerationError("A learning objective is missing from the executed scenes.")
    metadata = []
    if lesson:
        checklist = next(b for b in primary if b.start == lesson.metadata_start)
        for start, description in lesson.objectives.items():
            block = next(b for b in primary if b.start == start)
            cid = key("con", block)
            objective = next(o for o in concepts[cid].learning_objectives if o.description == description)
            pos = checklist.text.index(description)
            related = {cid}
            if role_for(description) in ("table", "behavior"):
                # The table and each worked input pair jointly teach these objectives.
                related.update(key("con", b) for b in primary if b.kind != "code"
                               and re.search(r"(?im)^\s*when\s+A\s*=", b.text))
                related.add(key("con", next(b for b in primary if b.start == lesson.table_start)))
            metadata.append({"objective_id": objective.objective_id, "description": description,
                "source_start": checklist.start + pos, "source_end": checklist.start + pos + len(description),
                "scene_ids": [s.scene_id for s in scenes if related.intersection(s.concept_ids)]})
    from .quality_standards import assess_scene
    standards = {sid: [c.model_dump() for c in assess_scene(board, sources,
        layout=layout.get("layout_issues", []) if layout else None, timing=timing,
        domain_checks=[c["check"] for c in checks if c["scene_id"] == sid and c.get("state") == "passed"
                       and c["check"] != "cinematic_layout"])]
        for sid, board, sources, layout, timing in standard_inputs}
    return {"objectives": objective_rows, "objective_metadata": metadata, "domain_checks": checks,
            "quality_standards": standards, "audiovisual": audiovisual,
            "scope": "Manifest and script evidence; rendered pixels and spoken meaning are not independently verified."}
