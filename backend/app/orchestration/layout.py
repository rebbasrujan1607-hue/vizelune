"""Bounded layout for the authored counter demonstration, not semantic scene generation."""
from ..contracts.timelines import TimelineSpec


def counter_layout(scene_id, plan_id, counter, duration_us, audio, cues=(), field="layers", heading="Two-bit counter"):
    if not 0 < duration_us <= 30_000_000 or not 2 <= len(counter) <= 64:
        raise ValueError("Counter layout exceeds bounds")
    states = [row["state"] for row in counter]
    if any(type(n) is not int or not 0 <= n <= 3 for n in states):
        raise ValueError("Expected two-bit states")
    if not isinstance(heading, str) or not 1 <= len(heading) <= 60:
        raise ValueError("Invalid counter heading")
    layers = [{"kind": "text", "text": heading, "x": 320, "y": 48,
               "start_us": 0, "end_us": duration_us}]
    for i, state in enumerate(states):
        layers.append({"kind": "box", "text": format(state, "02b"), "x": 160, "y": 160,
                       "start_us": round(i*duration_us/len(states)),
                       "end_us": round((i+1)*duration_us/len(states)), "highlight": True})
    def event(key, kind, start, end, asset=None, text=None):
        return {"event_id": "event_" + key, "scene_id": scene_id,
                "content": {"kind": kind, "description": kind, "text": text}, "asset_id": asset,
                "start": {"kind": "absolute", "time_us": start}, "end": {"kind": "absolute", "time_us": end}}
    tracks = [{"track_id": "track_visual", "kind": "visual",
               "events": [event("visual", "visual", 0, duration_us)]},
              {"track_id": "track_voice", "kind": "narration",
               "events": [event("voice", "narration", 0, duration_us, audio)]}]
    if cues:
        tracks.append({"track_id": "track_subtitles", "kind": "subtitle", "events": [
            event("cue_" + str(i), "subtitle", c["start_us"], c["end_us"], text=c["text"])
            for i, c in enumerate(cues)]})
    timeline = TimelineSpec.model_validate({"contract_version": "1.0.0", "timeline_id": "timeline_counter",
        "scene_plan_id": plan_id, "state": "resolved",
        "scene_bounds": [{"scene_id": scene_id, "start_us": 0, "end_us": duration_us}], "tracks": tracks})
    values = {"layers": layers, "timeline": timeline.model_dump(mode="json"), "duration_us": duration_us,
              "audio_key": audio, "cues": list(cues)}
    return values[field]
