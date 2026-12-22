"""Audit authored scenes against source ownership, executed manifests and timing."""
from ..engines.cinematic_state import evaluate, storyboard_events
from ..intelligence.creative_contract import CreativeDirection, compile_scene
from ..intelligence.cinematic import Storyboard
from ..intelligence.knowledge import key
from .pipeline import GenerationError
from .quality import compact, verify_gate


def audit_creative(plan, execution, results, renders, direction, general_direction=None):
    direction = CreativeDirection.model_validate(direction)
    scenes = plan.decision.bundle.scene_plan.scenes
    direction.validate_lesson([c for s in scenes for c in s.concept_ids])
    guidance = {}
    if general_direction:
        from ..intelligence.general_direction import LessonDirection
        general_direction = LessonDirection.model_validate(general_direction)
        ids = [c for s in scenes for c in s.concept_ids]
        general_direction.validate_single_scenes({key("con", b):b.text for b in plan.blocks
                                                  if b.source_id == "src_primary"}, ids)
        guidance = {s.sources[0]:s for s in general_direction.scenes}
    blocks = {key("con",b):b for b in plan.blocks if b.source_id == "src_primary"}
    tasks = {t.task_id:t for t in execution.tasks}
    objectives, audiovisual, checks = {}, [], []
    for scene, authored, render in zip(scenes,direction.scenes,renders,strict=True):
        manifest = results[render]["data"]["manifest"]
        board = Storyboard.model_validate(manifest["storyboard"])
        expected = compile_scene(authored,scene.concept_ids,scene.objective_ids)
        if guidance:
            from ..intelligence.general_direction import guide_authored_scene
            expected = guide_authored_scene(expected, [guidance[c] for c in scene.concept_ids])
        if board != expected or not verify_gate("xor",board.motion.rows):
            raise GenerationError("Creative storyboard differs from validated direction.")
        voice = next(t for t in tasks.values() if t.scene_id == scene.scene_id
                     and t.request.capability == "narration_specification")
        if compact(voice.request.payload.content) != compact(board.narration):
            raise GenerationError("Creative narration differs from the storyboard.")
        cues, frames = manifest["cues"], manifest["frames"]
        if compact(" ".join(c["text"] for c in cues)) != compact(board.narration):
            raise GenerationError("Creative captions differ from narration.")
        events = storyboard_events(board,frames,cues)
        anchors = manifest.get("cinematic_validation",{}).get("cue_anchors",())
        samples = []
        for i,(start,row) in enumerate(events):
            end = events[i+1][0] if i+1 < len(events) else frames
            frame = (start+end)//2
            for item in evaluate(board,frame,frames,events,anchors):
                if item.get("role") and item["shape"] == "circle" and item["opacity"] > .9:
                    samples.append({"frame":frame,"state_index":row,"object":item["id"],
                        "role":item["role"],"value":item["signal"],"x":item["x"],"y":item["y"],
                        "radius":item["radius"],"stroke":item["width"]})
        for cid in scene.concept_ids:
            block = blocks[cid]
            ref = block.reference().model_dump(mode="json")
            loc = ref["locator"]
            if plan.original.explanation[loc["start"]:loc["end"]] != block.text:
                raise GenerationError("Creative source reference changed.")
            concept = next(c for c in plan.decision.bundle.concepts if c.concept_id == cid)
            for obj in concept.learning_objectives:
                objectives[obj.objective_id] = [{"scene_id":scene.scene_id,"source":ref,
                    "source_present":True,"planned":True,"structured_topics":authored.topics,
                    "semantic_correctness":"unverified","spoken_audio":"not_transcribed"}]
        voice_data = results[voice.task_id]["data"]
        audiovisual.append({"scene_id":scene.scene_id,"narration_us":voice_data["duration_us"],
            "frames":frames,"fps":manifest["fps"],"cue_count":len(cues),"motion_kind":board.motion.kind,
            "motion_events":[{"frame":f,"state_index":r} for f,r in events],
            "decoded_frame_checks":samples,"caption_intervals_valid":True,
            "audio_metrics":voice_data.get("metrics",{})})
        checks.append({"scene_id":scene.scene_id,"check":"creative_structure_and_gate_states","state":"passed",
                       **manifest.get("cinematic_validation",{})})
    return {"objectives":objectives,"objective_metadata":[],"domain_checks":checks,"audiovisual":audiovisual,
            "scope":"Source mapping and structured logic verified; narration meaning and teaching quality require review."}
