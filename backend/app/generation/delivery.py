"""Validate and join only E07-produced scene videos into a private delivery file."""
import asyncio
import os
import shutil
import tempfile
from pathlib import Path

from ..engines.media import probe
from ..orchestration.assets import digest
from .pipeline import GenerationError

MAX_VIDEO_BYTES = 500_000_000
# Two video frames plus one AAC packet at the normalized output settings.
SYNC_TOLERANCE_SECONDS = 2 / 24 + 1024 / 24000


async def command(args, cwd, cancel, timeout=180):
    proc = await asyncio.create_subprocess_exec(*args, cwd=cwd, stdout=asyncio.subprocess.DEVNULL,
                                                stderr=asyncio.subprocess.DEVNULL, start_new_session=True)
    try:
        async with asyncio.timeout(timeout):
            while proc.returncode is None:
                if cancel.is_set():
                    raise asyncio.CancelledError()
                try:
                    await asyncio.wait_for(proc.wait(), 0.2)
                except TimeoutError:
                    pass
        if proc.returncode:
            raise GenerationError("Local media assembly or validation failed.")
    finally:
        if proc.returncode is None:
            from ..orchestration.executor import stop_process
            await stop_process(proc)


async def deliver(job_id, root, run_root, report, results, renders, cancel):
    assets = {a["asset_id"]: a for a in report.assets}
    video_root = Path(root).resolve() / "videos"
    video_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    final = video_root / str(job_id)
    if final.exists():
        raise GenerationError("A delivery already exists for this job.")
    with tempfile.TemporaryDirectory(prefix=f".delivery-{job_id}-", dir=video_root) as temp:
        staging = Path(temp)
        names, total, expected_seconds, high_resolution, premium = [], 0, 0.0, False, False
        for i, task in enumerate(renders):
            aid = results[task]["assets"][0]["asset_id"]
            entry = assets[aid]
            source = (run_root / entry["storage_path"]).resolve()
            if (not source.is_relative_to(run_root.resolve()) or source.suffix != ".mp4"
                    or entry["kind"] != "generated" or digest(source) != entry["sha256"]):
                raise GenerationError("A rendered scene failed integrity validation.")
            streams = probe(source)["streams"]
            video = next((s for s in streams if s["codec_type"] == "video"), None)
            audio = next((s for s in streams if s["codec_type"] == "audio"), None)
            if not video or not audio or not 0 < float(video.get("duration", 0)) <= 31:
                raise GenerationError("A rendered scene has invalid media streams.")
            high_resolution |= (video.get("width"), video.get("height")) == (960, 540)
            premium |= (video.get("width"), video.get("height")) == (1920, 1080)
            expected_seconds += max(float(video["duration"]), float(audio.get("duration", 0)))
            total += source.stat().st_size
            if total > MAX_VIDEO_BYTES:
                raise GenerationError("Video exceeds the local output limit.")
            name = f"scene_{i:03d}.mp4"
            try:
                os.link(source, staging / name)
            except OSError:
                shutil.copyfile(source, staging / name)
            names.append(name)
        if not names:
            raise GenerationError("No rendered scenes are available.")
        # Scene renderers can produce different MP4 time bases. Stream-copy
        # concatenation misinterprets their timestamps, so normalize each input.
        inputs = [arg for name in names for arg in ("-threads", "2", "-i", name)]
        filters = []
        width, height = (1920, 1080) if premium else (960, 540) if high_resolution else (640, 360)
        fps = 30 if premium else 24
        for i in range(len(names)):
            filters.extend([f"[{i}:v]fps={fps},scale={width}:{height},setsar=1,setpts=PTS-STARTPTS[v{i}]",
                f"[{i}:a]aresample=24000,aformat=channel_layouts=mono,asetpts=PTS-STARTPTS[a{i}]"])
        pairs = "".join(f"[v{i}][a{i}]" for i in range(len(names)))
        filters.append(f"{pairs}concat=n={len(names)}:v=1:a=1[v][a]")
        await command(["ffmpeg", "-v", "error", *inputs, "-filter_complex_threads", "2", "-filter_complex",
            ";".join(filters), "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
            "-preset", "ultrafast" if premium else "veryfast" if high_resolution else "ultrafast",
            *(["-crf", "18"] if premium else []),
            "-pix_fmt", "yuv420p", "-threads", "2", "-r", str(fps), "-video_track_timescale", "24000",
            "-c:a", "aac", "-ar", "24000", "-ac", "1", "-movflags", "+faststart", "video.mp4"],
            staging, cancel, timeout=600 if premium else 300)
        output = staging / "video.mp4"
        if not output.is_file() or output.stat().st_size > MAX_VIDEO_BYTES:
            raise GenerationError("Final video exceeds the local output limit.")
        info = await asyncio.to_thread(probe, output)
        streams = info["streams"]
        if not any(s["codec_type"] == "video" for s in streams) or not any(s["codec_type"] == "audio" for s in streams):
            raise GenerationError("Final video is missing required streams.")
        video_duration = float(next(s["duration"] for s in streams if s["codec_type"] == "video"))
        audio_duration = float(next(s["duration"] for s in streams if s["codec_type"] == "audio"))
        if (abs(video_duration - expected_seconds) > SYNC_TOLERANCE_SECONDS
                or abs(audio_duration - video_duration) > SYNC_TOLERANCE_SECONDS):
            raise GenerationError("Final video timing differs from the scene timelines.")
        await command(["ffmpeg", "-v", "error", "-i", "video.mp4", "-f", "null", "-"], staging, cancel)
        if cancel.is_set():
            raise asyncio.CancelledError()
        final.mkdir(mode=0o700)
        try:
            output.rename(final / "video.mp4")
        except BaseException:
            final.rmdir()
            raise
        return {"duration_seconds": float(info["format"]["duration"]), "size_bytes": (final / "video.mp4").stat().st_size,
                "video_duration_seconds": video_duration, "audio_duration_seconds": audio_duration,
                "end_drift_seconds": round(audio_duration - video_duration, 6),
                "video_codec": next(s["codec_name"] for s in streams if s["codec_type"] == "video"),
                "audio_codec": next(s["codec_name"] for s in streams if s["codec_type"] == "audio")}
