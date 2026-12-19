"""Isolated local Kokoro worker. Reads only a validated experiment invocation."""
import json
import resource
import sys
import time
import wave
from pathlib import Path


def main():
    started = time.perf_counter()
    import numpy as np
    import torch
    import espeakng_loader
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    from kokoro import KModel, KPipeline

    data = json.load(sys.stdin)
    text = data["text"]
    root = Path(data["model_dir"])
    if not isinstance(text, str) or not 1 <= len(text) <= 2000:
        raise ValueError("Invalid narration")
    torch.set_num_threads(4)
    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    model = KModel(config=str(root / "config.json"), model=str(root / "kokoro-v1_0.pth")).to("cpu").eval()
    pipeline = KPipeline(lang_code="a", model=model, repo_id="hexgrad/Kokoro-82M")
    total, energy, peak = 0, 0.0, 0.0
    token_timing = []
    timing_available = True
    with wave.open(data["output"], "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for result in pipeline(text, voice=str(root / "voices/af_heart.pt")):
            audio = result.audio
            samples = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
            offset = total * 1_000_000 / 24000
            duration = samples.size * 1_000_000 / 24000
            for token in (result.tokens or []) if timing_available else []:
                if token.text and token.start_ts is not None and token.end_ts is not None:
                    start = max(0, min(duration, token.start_ts * 1_000_000))
                    end = max(start, min(duration, token.end_ts * 1_000_000))
                    token_timing.append({"text": token.text, "start_us": round(offset + start),
                                         "end_us": round(offset + end)})
            if len(token_timing) > 2000:
                token_timing = []
                timing_available = False
            total += samples.size
            if total > 24000*180:
                raise ValueError("Narration exceeds duration limit")
            energy += float(np.sum(samples.astype("float64") ** 2))
            peak = max(peak, float(np.max(np.abs(samples))))
            out.writeframes((np.clip(samples, -1, 1)*32767).astype("<i2").tobytes())
    if not total:
        raise ValueError("No audio generated")
    print(json.dumps({"worker_elapsed_s": round(time.perf_counter()-started, 4),
                      "worker_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                      (1 if sys.platform == "darwin" else 1024),
                      "rms": (energy/total)**0.5, "peak": peak, "token_timing": token_timing}))


if __name__ == "__main__":
    main()
