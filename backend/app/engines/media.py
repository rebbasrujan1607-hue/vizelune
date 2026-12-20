"""E12, E17–E20 and E23: local, manually specified multimedia experiments."""
import json
import re
import math
import subprocess
import wave
from fractions import Fraction

from ..contracts.timelines import TimelineSpec, units_to_us, us_to_units
from .common import ExperimentError, run
from .visual import NODE


def wav_duration(path):
    with wave.open(str(path), "rb") as audio:
        return units_to_us(audio.getnframes(), audio.getframerate())


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                             "-of", "json", str(path)], capture_output=True, text=True,
                            timeout=30, check=True)
    if len(result.stdout) > 100_000:
        raise ExperimentError("Media metadata exceeds limit")
    return json.loads(result.stdout)


def verify_video(path, manifest, expect_audio=False):
    info = probe(path)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    audio = any(s["codec_type"] == "audio" for s in info["streams"])
    expected = Fraction(manifest["frames"], manifest["fps"])
    size = ((1920, 1080) if manifest.get("motion_plan") else
            (960, 540) if (manifest.get("structured_visual") or {}).get("gate") else (640, 360))
    if (not video or (video["width"], video["height"]) != size
            or Fraction(video["r_frame_rate"]) != manifest["fps"]
            or abs(Fraction(video["duration"])-expected) > Fraction(1, manifest["fps"])
            or (expect_audio and not audio)):
        raise ExperimentError("Rendered video properties differ from the manifest", "validation_failed")
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"],
                   capture_output=True, timeout=60, check=True)
    return info


def voiceover(request, context, model_dir):
    def operation(req, ctx, publish):
        import importlib.util
        import os
        import sys
        from pathlib import Path
        model_dir_path = ctx.source("model_config").parent if model_dir is None else model_dir
        config = model_dir_path / "config.json"
        weights = model_dir_path / "kokoro-v1_0.pth"
        voice = model_dir_path / "voices/af_heart.pt"
        if not all(p.is_file() for p in (config, weights, voice)):
            raise ExperimentError("Local Kokoro model files are missing", "missing_dependency")
        if req.payload.language not in {"en-US", "en"} or len(req.payload.content) > 2000:
            raise ExperimentError("Only short English narration is supported", "unsupported_capability")
        if any(importlib.util.find_spec(name) is None for name in ("kokoro", "espeakng_loader", "en_core_web_sm")):
            raise ExperimentError("Kokoro runtime or English model is unavailable", "missing_dependency")
        # The worker cannot download models or modify the parent environment.
        env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PIP_NO_INDEX": "1"}
        path = ctx.destination("wav")
        result = subprocess.run(
            [sys.executable, "-m", "backend.app.engines.voice_worker"],
            input=json.dumps({"text": req.payload.content, "model_dir": str(model_dir_path.resolve()), "output": str(path)}),
            text=True, capture_output=True, timeout=180, env=env,
            cwd=Path(__file__).resolve().parents[3])
        if result.returncode or not path.is_file():
            raise ExperimentError("Local Kokoro synthesis failed", "execution_failed")
        duration = wav_duration(path)
        metrics = json.loads(result.stdout.splitlines()[-1])
        token_timing = metrics.pop("token_timing", [])
        publish(path, "narration_audio", "wav", "audio/wav")
        return {"duration_us": duration, "sample_rate": 24000, "timing": "measured", "metrics": metrics,
                "token_timing": token_timing}
    return run(request, context, "narration_specification", operation)


def subtitle_cues(text, duration_us, max_chars=42):
    if not text.strip() or len(text) > 10000 or not 12 <= max_chars <= 80 or duration_us <= 0:
        raise ExperimentError("Invalid subtitle input")
    words = text.split()
    if any(len(word) > max_chars for word in words):
        raise ExperimentError("Word exceeds subtitle line limit")
    lines, current = [], ""
    if max_chars >= 60:
        # Prefer complete phrases over cutting immediately before a short tail.
        start = 0
        while start < len(words):
            end, width = start, 0
            while end < len(words) and width + len(words[end]) + (end > start) <= max_chars:
                width += len(words[end]) + (end > start)
                end += 1
            sentence, phrase = [], []
            for i in range(start + 1, min(end + 1, len(words))):
                chunk = " ".join(words[start:i])
                if len(chunk) < 20:
                    continue
                if re.search(r"[.!?;:]$", words[i-1]):
                    sentence.append(i)
                elif words[i-1].endswith(",") or words[i].casefold() in {"and", "or", "but", "so"}:
                    phrase.append(i)
            if sentence:
                end = sentence[-1]
            elif end < len(words) and phrase:
                end = min(phrase, key=lambda i: abs(len(" ".join(words[start:i])) - max_chars * .75))
            lines.append(" ".join(words[start:end]))
            start = end
    else:
        for word in words:
            if current and len(current)+1+len(word) > max_chars:
                lines.append(current)
                current = ""
            current = (current + " " + word).strip()
        if current:
            lines.append(current)
    weight = sum(len(line) for line in lines)
    if duration_us < len(lines)*1000:
        raise ExperimentError("Duration too short for cues")
    cues, consumed, start = [], 0, 0
    for line in lines:
        consumed += len(line)
        end = round(Fraction(consumed*duration_us, weight))
        cues.append({"start_us": start, "end_us": end, "text": line})
        start = end
    return cues


def timestamp(us, separator):
    ms = round(Fraction(us, 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}{separator}{ms:03}"


def aligned_cues(text, duration_us, tokens, max_chars=42):
    """Use model-predicted token durations only when they match the complete source."""
    fallback = subtitle_cues(text, duration_us, max_chars)
    if not tokens or len(tokens) > 2000:
        return fallback, "estimated proportional text allocation"
    chars, times = [], []
    previous = 0
    for token in tokens:
        if (not isinstance(token, dict) or not isinstance(token.get("text"), str)
                or type(token.get("start_us")) is not int or type(token.get("end_us")) is not int):
            return fallback, "estimated proportional text allocation"
        start, end = token["start_us"], token["end_us"]
        if not previous <= start < end <= duration_us:
            return fallback, "estimated proportional text allocation"
        previous = end
        compact = "".join(token["text"].split())
        chars.append(compact)
        times.extend([(start, end)] * len(compact))
    if "".join(chars) != "".join(text.split()):
        return fallback, "estimated proportional text allocation"
    cues, pos, last = [], 0, 0
    for cue in fallback:
        size = len("".join(cue["text"].split()))
        if not size:
            return fallback, "estimated proportional text allocation"
        start, end = times[pos][0], times[pos+size-1][1]
        if not last <= start < end <= duration_us:
            return fallback, "estimated proportional text allocation"
        cues.append({"text": cue["text"], "start_us": start, "end_us": end})
        pos, last = pos+size, end
    return cues, "model predicted token timing"


def subtitles(request, context, duration_us, max_chars=42, token_timing=None):
    def operation(req, ctx, publish):
        cues, timing = aligned_cues(req.payload.text, duration_us, token_timing, max_chars)
        if any(round(c["end_us"]/1000) <= round(c["start_us"]/1000) for c in cues):
            raise ExperimentError("Cue duration is below export precision")
        ids = []
        for fmt, sep in (("srt", ","), ("vtt", ".")):
            lines = ["WEBVTT\n"] if fmt == "vtt" else []
            for i, cue in enumerate(cues, 1):
                # Escape WebVTT markup; normalize line breaks through segmentation.
                import html
                lines.extend([str(i), timestamp(cue["start_us"], sep) + " --> " + timestamp(cue["end_us"], sep),
                              html.escape(cue["text"]), ""])
            path = ctx.destination(fmt)
            path.write_text("\n".join(lines) + "\n")
            ids.append(publish(path, "subtitles", fmt, "text/plain" if fmt == "srt" else "text/vtt"))
        return {"cues": cues, "asset_ids": ids, "timing": timing}
    return run(request, context, "subtitle_specification", operation)


def scene_manifest(layers, cues, duration_us, fps):
    if type(fps) is not int or not 12 <= fps <= 30 or not 0 < duration_us <= 30_000_000:
        raise ExperimentError("Scene exceeds frame or duration limit")
    frames = us_to_units(duration_us, fps, rounding="ceil")
    if len(layers) > 100 or len(cues) > 100:
        raise ExperimentError("Too many scene elements")
    output = []
    for layer in layers:
        if set(layer) - {"kind", "text", "start_us", "end_us", "x", "y", "toX", "toY", "highlight", "fade",
                         "points", "toPoints"}:
            raise ExperimentError("Unknown visual property")
        if not {"kind", "start_us", "end_us", "x", "y"} <= set(layer):
            raise ExperimentError("Visual event is missing required fields")
        start, end = layer["start_us"], layer["end_us"]
        if not 0 <= start < end <= duration_us or layer["kind"] not in {"box", "text", "signal", "graph", "code", "formula"}:
            raise ExperimentError("Invalid visual event")
        if len(layer.get("text", "")) > 60 or any(
            type(layer[k]) not in (int, float) or not math.isfinite(layer[k])
            or not 0 <= layer[k] <= (640 if k in {"x", "toX"} else 360)
            for k in ("x", "y", "toX", "toY") if k in layer
        ):
            raise ExperimentError("Invalid visual coordinates or text")
        if layer["kind"] == "graph":
            points = layer.get("points", [])
            target = layer.get("toPoints", points)
            if not 2 <= len(points) <= 100 or len(target) != len(points) or any(
                len(p) != 2 or any(type(v) not in (int, float) or not -200 <= v <= 200 for v in p)
                for p in [*points, *target]
            ):
                raise ExperimentError("Invalid graph animation points")
        item = {k: v for k, v in layer.items() if k not in {"start_us", "end_us"}}
        item.update(start=us_to_units(start, fps), end=us_to_units(end, fps))
        if item["end"] <= item["start"]:
            raise ExperimentError("Event is shorter than a frame")
        output.append(item)
    rendered_cues = []
    previous_end = 0
    for cue in cues:
        if not previous_end <= cue["start_us"] < cue["end_us"] <= duration_us or len(cue["text"]) > 100:
            raise ExperimentError("Invalid subtitle interval")
        previous_end = cue["end_us"]
        start, end = (us_to_units(cue[k], fps) for k in ("start_us", "end_us"))
        if start >= end:
            raise ExperimentError("Subtitle is shorter than a frame")
        rendered_cues.append({"start": start, "end": end, "text": cue["text"]})
    return {"layers": output, "cues": rendered_cues, "frames": frames, "fps": fps}


def render_scene(ctx, manifest, audio_key=None, diagram_key=None):
    path = ctx.destination("mp4")
    audio = str(ctx.source(audio_key)) if audio_key else None
    if diagram_key and (diagram_key not in ctx.published or ctx.published[diagram_key].suffix != ".svg"
                        or ctx.source(diagram_key) != ctx.published[diagram_key]):
        raise ExperimentError("Only generated diagram assets may be rendered")
    if audio and wav_duration(audio) > units_to_us(manifest["frames"], manifest["fps"]) + 1000:
        raise ExperimentError("Audio exceeds scene duration")
    result = subprocess.run(["node", str(NODE / "render.mjs")],
                            input=json.dumps({"scene": manifest, "audioPath": audio,
                                              "diagramPath": str(ctx.source(diagram_key)) if diagram_key else None,
                                              "output": str(path)}),
                            text=True, capture_output=True, timeout=240)
    if result.returncode or not path.is_file():
        path.unlink(missing_ok=True)
        raise ExperimentError("Local Remotion render failed: " + result.stderr[-1000:], "execution_failed")
    return path


def animation(request, context, layers, duration_us, fps=24, motion_plan=None, storyboard=None):
    def operation(req, ctx, publish):
        manifest = scene_manifest(layers, [], duration_us, fps)
        if motion_plan:
            manifest["motion_plan"] = motion_plan.model_dump()
            if storyboard:
                from .cinematic_render import render_cinematic
                if storyboard.motion != motion_plan:
                    raise ExperimentError("Storyboard and motion states differ")
                manifest["storyboard"] = storyboard.model_dump()
                path, manifest["cinematic_validation"] = render_cinematic(
                    ctx, storyboard, manifest, None, ctx.destination("mp4"))
            else:
                from .motion import render_motion
                path = render_motion(ctx, motion_plan, manifest, None, ctx.destination("mp4"))
        else:
            path = render_scene(ctx, manifest)
        size = (1920, 1080) if motion_plan else (640, 360)
        publish(path, "animation", "mp4", "video/mp4", {"width": size[0], "height": size[1]})
        return {"manifest": manifest, "media": verify_video(path, manifest)}
    return run(request, context, "animation_specification", operation)


def composition(request, context, timeline: TimelineSpec, layers, cues, duration_us, fps=24,
                audio_key=None, diagram_key=None):
    def operation(req, ctx, publish):
        if timeline.timeline_id != req.payload.timeline_id or timeline.state == "planned":
            raise ExperimentError("Composition requires the referenced resolved timeline")
        validate_scene_intervals(timeline, layers, cues, duration_us, audio_key)
        if audio_key and wav_duration(ctx.source(audio_key)) > duration_us + 1000:
            raise ExperimentError("Narration exceeds scene duration")
        if diagram_key and diagram_key not in ctx.published:
            raise ExperimentError("Diagram must be a generated asset")
        return {"timeline": timeline.model_dump(mode="json"),
                "manifest": scene_manifest(layers, cues, duration_us, fps),
                "audio_asset_id": audio_key, "diagram_asset_id": diagram_key}
    return run(request, context, "composition_specification", operation)


def validate_scene_intervals(timeline, layers, cues, duration_us, audio_key=None):
    if not timeline.scene_bounds or min(b.start_us for b in timeline.scene_bounds) != 0 or max(
        b.end_us for b in timeline.scene_bounds
    ) != duration_us:
        raise ExperimentError("Scene duration differs from timeline bounds")
    bounds = [(b.start_us, b.end_us) for b in timeline.scene_bounds]
    for item in [*layers, *cues]:
        if not any(start <= item["start_us"] < item["end_us"] <= end for start, end in bounds):
            raise ExperimentError("Content exceeds scene boundaries")
    anchors = {a.anchor_id: a.position for a in timeline.anchors}
    def resolve(ref):
        if ref is None:
            raise ExperimentError("Unresolved timeline position")
        if ref.kind == "absolute":
            return ref.time_us
        return resolve(anchors[ref.anchor_id]) + ref.offset_us
    subtitle_intervals = {(resolve(e.start), resolve(e.end)) for track in timeline.tracks
                          if track.kind == "subtitle" for e in track.events}
    if any((c["start_us"], c["end_us"]) not in subtitle_intervals for c in cues):
        raise ExperimentError("Subtitle cues differ from timeline tracks")
    if audio_key and not any(e.asset_id == audio_key for track in timeline.tracks
                             if track.kind == "narration" for e in track.events):
        raise ExperimentError("Narration asset is absent from timeline")


def measure_marker(path, x, y):
    """Measure the first purple marker in a controlled 640x360 experiment render."""
    if not 4 <= x < 636 or not 4 <= y < 356:
        raise ExperimentError("Marker is outside the frame")
    metadata = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
         "-show_entries", "frame=best_effort_timestamp_time", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30, check=True)
    frames = json.loads(metadata.stdout)["frames"]
    if len(frames) > 900:
        raise ExperimentError("Video exceeds measurement limit")
    pixels = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"crop=8:8:{x-4}:{y-4}",
         "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, timeout=30, check=True).stdout
    stride = 8*8*3
    if len(pixels) != len(frames)*stride:
        raise ExperimentError("Frame and timestamp counts differ")
    for index, frame in enumerate(frames):
        chunk = pixels[index*stride:(index+1)*stride]
        matches = sum(1 for j in range(0, stride, 3)
                      if chunk[j+2] > 140 and chunk[j+2] > chunk[j+1]*1.35 and chunk[j] > chunk[j+1]*1.2)
        if matches >= 32:
            return round(Fraction(frame["best_effort_timestamp_time"])*1_000_000)
    return None


def synchronization(request, context, timeline: TimelineSpec, audio_key=None,
                    cues=(), fps=24, marker=None):
    def operation(req, ctx, publish):
        if timeline.timeline_id != req.payload.timeline_id:
            raise ExperimentError("Timeline identifier mismatch")
        measured = wav_duration(ctx.source(audio_key)) if audio_key else None
        aligned = []
        for cue in cues:
            start, end = cue["start_us"], cue["end_us"]
            if not 0 <= start < end or (measured is not None and end > measured):
                raise ExperimentError("Subtitle exceeds measured audio")
            first, last = us_to_units(start, fps), us_to_units(end, fps)
            if last <= first:
                raise ExperimentError("Subtitle collapses at frame rate")
            aligned.append({"start_frame": first, "end_frame": last,
                            "start_error_us": units_to_us(first, fps)-start,
                            "end_error_us": units_to_us(last, fps)-end})
        marker_result = None
        if marker:
            key, x, y, intended = marker
            observed = measure_marker(ctx.source(key), x, y)
            marker_result = {"intended_us": intended, "measured_us": observed,
                             "difference_us": None if observed is None else observed-intended}
        return {"timeline": timeline.model_dump(mode="json"), "audio_duration_us": measured,
                "cue_alignment": aligned, "marker": marker_result,
                "scene_bounds": [b.model_dump(mode="json") for b in timeline.scene_bounds],
                "timing": "measured audio" if measured is not None else timeline.state}
    return run(request, context, "timeline_specification", operation)


def render(request, context, timeline: TimelineSpec, layers, cues, duration_us, audio_key=None, fps=24,
           diagram_key=None, renderer="remotion", image_key=None, diagram_data=None, structured_visual=None,
           motion_plan=None, storyboard=None):
    def operation(req, ctx, publish):
        if timeline.timeline_id != req.payload.timeline_id or timeline.state == "planned":
            raise ExperimentError("Rendering requires the referenced resolved timeline")
        validate_scene_intervals(timeline, layers, cues, duration_us, audio_key)
        manifest = scene_manifest(layers, cues, duration_us, fps)
        if structured_visual:
            from .teaching_visuals import validate_visual
            if renderer != "ffmpeg" or image_key or diagram_key:
                raise ExperimentError("Structured visuals require the local text renderer and a free panel")
            manifest["structured_visual"] = validate_visual(structured_visual)
        if motion_plan:
            if renderer != "ffmpeg" or image_key or diagram_key or diagram_data or not audio_key:
                raise ExperimentError("Vector motion requires an independent narrated scene")
            if motion_plan.gate and (not structured_visual or motion_plan.gate != manifest["structured_visual"]["gate"]
                                     or motion_plan.rows != manifest["structured_visual"]["rows"]):
                raise ExperimentError("Motion and simulation states differ")
            manifest["motion_plan"] = motion_plan.model_dump()
            if storyboard:
                from .cinematic_render import render_cinematic
                if storyboard.motion != motion_plan:
                    raise ExperimentError("Storyboard and motion states differ")
                manifest["storyboard"] = storyboard.model_dump()
                path, manifest["cinematic_validation"] = render_cinematic(
                    ctx, storyboard, manifest, audio_key, ctx.destination("mp4"))
            else:
                from .motion import render_motion
                path = render_motion(ctx, motion_plan, manifest, audio_key, ctx.destination("mp4"))
        elif renderer == "ffmpeg":
            from .text_render import render_text
            if diagram_key and (diagram_key not in ctx.published or ctx.source(diagram_key).suffix != ".svg"):
                raise ExperimentError("Only generated diagram assets may be rendered")
            if bool(diagram_key) != bool(diagram_data):
                raise ExperimentError("Diagram data and asset must be supplied together")
            path = render_text(ctx, manifest, audio_key, image_key, diagram_data)
        elif renderer == "remotion":
            if image_key:
                raise ExperimentError("Image panels require the text renderer")
            path = render_scene(ctx, manifest, audio_key, diagram_key)
        else:
            raise ExperimentError("Unknown renderer")
        info = verify_video(path, manifest, bool(audio_key))
        size = ((1920, 1080) if motion_plan else
                (960, 540) if (manifest.get("structured_visual") or {}).get("gate") else (640, 360))
        aid = publish(path, "video_segment", "mp4", "video/mp4", {"width": size[0], "height": size[1]})
        return {"asset_id": aid, "manifest": manifest, "media": info}
    return run(request, context, "render_manifest", operation)
