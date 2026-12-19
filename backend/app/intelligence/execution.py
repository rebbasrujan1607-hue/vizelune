"""Prepare supported E07 arguments from explicit plan data, without executing engines."""
import hashlib

from ..contracts.engines import BINDINGS, EngineRequest
from ..orchestration.models import Dependency, Invocation


def request_id(scene_id, capability):
    return "req_" + hashlib.sha256(f"{scene_id}:{capability}".encode()).hexdigest()[:24]


def prepare_invocations(result):
    """Return only inputs justified by the source. Other contributions stay unresolved.

    Callers can provide separately authored operational inputs to compile_intelligence.
    """
    invocations = {}
    concepts = {c.concept_id: c for c in result.prepared.concepts}
    for scene in result.decision.bundle.scene_plan.scenes:
        members = [concepts[c] for c in scene.concept_ids]
        caps = {c.capability for c in scene.contributions}
        def add(cap, payload, arguments, dependencies=()):
            engine, kind, output = BINDINGS[cap]
            req = EngineRequest(contract_version="1.0.0", request_id=request_id(scene.scene_id, cap),
                job_id=result.original.job_id, engine_id=engine, capability=cap, scene_ids=[scene.scene_id],
                concept_ids=scene.concept_ids, payload={"kind": kind, **payload}, constraints={"max_attempts": 1},
                output_kind=output, trace_id="trace_" + scene.scene_id.removeprefix("scene_"))
            invocations[(scene.scene_id, cap)] = Invocation(request=req, arguments=arguments,
                                                            dependencies=list(dependencies))
        if "screen_content" in caps:
            text = "\n".join(scene.content_requirements)
            if len(text) <= 4000:
                heading = "Scene " + str((scene.order or 0) + 1)
                add("screen_content", {"representation": "screen_content", "description": scene.purpose},
                    {"heading": heading, "text": text})
        code = [p for c in members for p in c.programming if p.text]
        if "code_analysis" in caps and len(code) == 1:
            add("code_analysis", {"code": code[0].model_dump(mode="json")}, {})
        maths = [(c.concept_id, m) for c in members for m in c.mathematics]
        if "math_calculation" in caps and len(maths) == 1:
            cid, expression = maths[0]
            structure = next(s for s in result.prepared.structures if s.concept_id == cid)
            op = result.math_operations.get(cid)
            if op and structure.math_input:
                add("math_calculation", {"expressions": [expression.model_dump(mode="json")], "requested_operations": [op]},
                    {"tree": structure.math_input.tree, "operation": op})
        if "mind_map_specification" in caps:
            diagrams = [s.diagram for s in result.prepared.structures if s.concept_id in scene.concept_ids and s.diagram]
            if len(diagrams) == 1 and diagrams[0].is_tree():
                add("mind_map_specification", {"representation": "mind_map", "description": "Explicit prerequisite relationship"},
                    {"nodes": diagrams[0].nodes, "edges": diagrams[0].edges})
        # Do not narrate code or formulas as if they were an authored speech script.
        if scene.narration and not code and not maths and scene.narration.language in ("en", "en-US"):
            script = "\n".join(scene.narration.content_requirements)
            if script.strip() and len(script) <= 2000:
                if "narration_specification" in caps:
                    add("narration_specification", {"language": scene.narration.language, "content": script}, {})
                if "subtitle_specification" in caps and (scene.scene_id, "narration_specification") in invocations:
                    voice = request_id(scene.scene_id, "narration_specification")
                    add("subtitle_specification", {"language": scene.narration.language, "text": script},
                        {"duration_us": {"$ref": voice, "path": ["duration_us"]}},
                        [Dependency(task_id=voice, kind="data")])
    return invocations
