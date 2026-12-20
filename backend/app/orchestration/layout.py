"""Bounded layout for the authored counter demonstration, not semantic scene generation."""
from ..contracts.timelines import TimelineSpec
import textwrap


def text_scene_layout(scene_id, plan_id, text, duration_us, audio, cues=(), field="layers", kind="text", gate=None, gate_table=None, result=None, image=False):
    """Source based pages; timings follow measured audio, captions remain estimated."""
    if not text.strip() or len(text) > 1200 or not 0 < duration_us <= 30_000_000 or kind not in ("text", "code", "formula"):
        raise ValueError("Source scene exceeds local rendering bounds")
    lines = []
    for line in text.splitlines():
        lines.extend(textwrap.wrap(line, width=22 if image else 48, replace_whitespace=False, drop_whitespace=False) or [""])
    page_count = (len(lines) + 3) // 4
    page_size = (len(lines) + page_count - 1) // page_count if page_count else 1
    pages = [lines[i:i+page_size] for i in range(0, len(lines), page_size)]
    if not pages or len(pages) > 8:
        raise ValueError("Source scene exceeds page limit")
    layers = []
    weights = [sum(max(1, len(line.strip())) for line in page) for page in pages]
    total, elapsed = sum(weights), 0
    for i, page in enumerate(pages):
        start, end = round(elapsed * duration_us / total), round((elapsed + weights[i]) * duration_us / total)
        elapsed += weights[i]
        for j, line in enumerate(page):
            if line.strip():
                layers.append({"kind": kind, "text": line, "x": 160 if image else 320, "y": 62 + j*38,
                               "start_us": start, "end_us": end})
    if gate:
        if (not isinstance(gate_table, list) or not 1 <= len(gate_table) <= 4
                or any(not isinstance(row, list) or len(row) not in (2, 3)
                       or any(type(bit) is not int or bit not in (0, 1) for bit in row) for row in gate_table)):
            raise ValueError("Invalid ideal gate table")
        labels = [gate.upper() + " gate (ideal)", "A | OUT" if gate == "not" else "A  B | OUT",
                  *["   ".join(map(str, row)) for row in gate_table]]
        half = duration_us // 2
        layers = [{**layer, "start_us": half + layer["start_us"] // 2,
                   "end_us": half + layer["end_us"] // 2} for layer in layers]
        if gate == "xor":
            # Step through the ideal rows; the marker identifies the current
            # input pair without inventing physical propagation timing.
            for row_index in range(len(gate_table)):
                start = round(row_index * half / len(gate_table))
                end = round((row_index + 1) * half / len(gate_table))
                shown = labels[:2] + [("> " if i == row_index else "  ") + row
                                      for i, row in enumerate(labels[2:])]
                layers += [{"kind": "text", "text": label, "x": 160 if image else 320,
                            "y": 30 + i*45, "start_us": start, "end_us": end}
                           for i, label in enumerate(shown)]
        else:
            layers += [{"kind": "text", "text": label, "x": 160 if image else 320, "y": 30 + i*45,
                        "start_us": 0, "end_us": half} for i, label in enumerate(labels)]
    if result is not None:
        if not isinstance(result, str) or not 1 <= len(result) <= 48:
            raise ValueError("Calculated result exceeds display bounds")
        layers.append({"kind": "formula", "text": "Result: " + result, "x": 160 if image else 320, "y": 245,
                       "start_us": 0, "end_us": duration_us})
    def event(key, track, start, end, asset=None, content=None):
        return {"event_id": "event_" + key, "scene_id": scene_id,
                "content": {"kind": track, "description": track, "text": content}, "asset_id": asset,
                "start": {"kind": "absolute", "time_us": start}, "end": {"kind": "absolute", "time_us": end}}
    tracks = [{"track_id": "track_visual", "kind": "visual", "events": [event("visual", "visual", 0, duration_us)]},
              {"track_id": "track_voice", "kind": "narration", "events": [event("voice", "narration", 0, duration_us, audio)]}]
    if cues:
        tracks.append({"track_id": "track_subtitles", "kind": "subtitle", "events": [
            event("cue_" + str(i), "subtitle", c["start_us"], c["end_us"], content=c["text"]) for i, c in enumerate(cues)]})
    import hashlib
    tid = "timeline_" + hashlib.sha256(scene_id.encode()).hexdigest()[:16]
    timeline = TimelineSpec.model_validate({"contract_version": "1.0.0", "timeline_id": tid,
        "scene_plan_id": plan_id, "state": "resolved", "scene_bounds": [{"scene_id": scene_id,
        "start_us": 0, "end_us": duration_us}], "tracks": tracks})
    return {"layers": layers, "timeline": timeline.model_dump(mode="json"), "duration_us": duration_us,
            "audio_key": audio, "cues": list(cues)}[field]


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
