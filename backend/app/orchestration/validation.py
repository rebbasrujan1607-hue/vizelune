"""Validate actual adapter responses and minimum structured output fields."""
from ..contracts.engines import EngineResponse

FIELDS = {
    "source_inventory": {"blocks"}, "knowledge_index": {"concepts", "sections"},
    "code_analysis": {"nodes", "syntax_errors"}, "code_trace": {"events", "stdout"},
    "simulation_specification": {"truth_table", "counter", "states"},
    "math_calculation": {"operation"}, "animation_specification": {"manifest", "media"},
    "mind_map_specification": {"nodes", "edges"}, "diagram_specification": {"nodes", "edges"},
    "graph_specification": {"points"}, "source_asset_specification": {"source_id", "derived_asset_id"},
    "screen_content": {"heading"}, "narration_specification": {"duration_us", "sample_rate", "token_timing"},
    "subtitle_specification": {"cues", "timing"}, "composition_specification": {"timeline", "manifest"},
    "timeline_specification": {"timeline", "scene_bounds"}, "validation_report": {"report", "checks"},
    "render_manifest": {"asset_id", "manifest", "media"},
}


def validate_result(task, body):
    evidence = ["contract", "correlation", "required_fields"]
    response = EngineResponse.model_validate(body["response"])
    if (response.request_id != task.task_id or response.engine_id != task.request.engine_id
            or response.status != "succeeded" or response.output.kind != task.request.output_kind
            or response.execution_metadata.synthetic):
        raise ValueError("Invalid response correlation or state")
    if set(response.asset_ids) != {a["asset_id"] for a in body["assets"]}:
        raise ValueError("Response asset mismatch")
    data = body["data"]
    if not isinstance(data, dict) or not FIELDS[task.request.capability] <= set(data):
        raise ValueError("Required output fields missing")
    if task.request.capability == "math_calculation" and not ({"exact", "approximate_points"} & set(data)):
        raise ValueError("Mathematical result missing")
    if task.request.capability == "math_calculation" and body.get("math_verified"):
        evidence.append("polynomial_coefficient_check")
    if task.request.capability == "validation_report" and data["report"]["state"] != "passed":
        raise ValueError("Deterministic validation did not pass")
    if task.request.capability == "validation_report":
        evidence.append("deterministic_report_passed")
    if task.request.capability in {"source_inventory", "knowledge_index", "source_asset_specification"}:
        allowed = set(task.request.payload.source_ids)
        if task.request.capability == "source_inventory":
            referenced = {block["source"]["source_id"] for block in data["blocks"]}
        elif task.request.capability == "knowledge_index":
            referenced = set(data["source_catalog"])
        else:
            referenced = {data["source_id"]}
        if not referenced <= allowed:
            raise ValueError("Unexpected source reference")
        evidence.append("source_references")
    if task.request.capability == "code_analysis" and data["syntax_errors"]:
        raise ValueError("Code contains syntax errors")
    if task.request.capability == "code_analysis":
        evidence.append("syntax")
    if task.request.capability == "simulation_specification":
        states, counter = data["states"], data["counter"]
        if (not states or len(states) > 256 or len(counter) < 2 or len(counter) > 2305
                or any(type(r["state"]) is not int or not 0 <= r["state"] < len(states) for r in counter)):
            raise ValueError("Invalid simulation states")
        evidence.append("simulation_state_bounds")
    if task.request.capability == "code_trace" and not 1 <= len(data["events"]) <= 500:
        raise ValueError("Invalid trace")
    if task.request.capability == "code_trace":
        evidence.append("trace_bounds")
    if task.request.capability == "subtitle_specification":
        end = 0
        for cue in data["cues"]:
            if not end <= cue["start_us"] < cue["end_us"] or len(cue["text"]) > 80:
                raise ValueError("Invalid subtitle intervals")
            end = cue["end_us"]
        evidence.append("subtitle_intervals")
    if task.request.capability in ("animation_specification", "render_manifest"):
        if not data["media"].get("streams"):
            raise ValueError("Media streams missing")
        evidence.append("media_streams_present")
    return evidence
