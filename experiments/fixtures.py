"""Small synthetic inputs owned by the project."""
from uuid import UUID

from backend.app.contracts.engines import BINDINGS, EngineRequest
from backend.app.contracts.timelines import TimelineSpec
from backend.app.engines.technical import TRACE_FIXTURE

JOB = UUID("2a0f301c-0f48-4f25-ae02-513a37a483ba")


def request(capability, **payload):
    engine, kind, output = BINDINGS[capability]
    return EngineRequest.model_validate({
        "contract_version": "1.0.0", "request_id": "req_" + capability, "job_id": JOB,
        "engine_id": engine, "capability": capability, "payload": {"kind": kind, **payload},
        "constraints": {}, "output_kind": output, "trace_id": "trace_experiment",
    })


def visual(capability, representation):
    return request(capability, representation=representation, description="Manually specified AND gate")


def code(capability, text=TRACE_FIXTURE, language="python"):
    return request(capability, code={"language": language, "text": text, "purpose": "Trusted experiment"})


def timeline():
    return TimelineSpec.model_validate({
        "contract_version": "1.0.0", "timeline_id": "timeline_gate", "scene_plan_id": "plan_gate",
        "state": "resolved", "scene_bounds": [{"scene_id": "scene_gate", "start_us": 0, "end_us": 1000000}],
        "tracks": [{"track_id": "track_visual", "kind": "visual", "events": [{
            "event_id": "event_gate", "scene_id": "scene_gate",
            "content": {"kind": "visual", "description": "Gate"},
            "start": {"kind": "absolute", "time_us": 0},
            "end": {"kind": "absolute", "time_us": 1000000},
        }]}],
    })


def layers(duration=1000000):
    return [
        {"kind": "text", "text": "AND gate", "x": 320, "y": 45, "start_us": 0, "end_us": duration},
        {"kind": "box", "text": "A AND B", "x": 320, "y": 170, "start_us": 0, "end_us": duration},
        {"kind": "signal", "x": 120, "y": 170, "toX": 250, "start_us": 0,
         "end_us": duration, "highlight": True},
    ]
