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
    with wave.open(data["output"], "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for _, _, audio in pipeline(text, voice=str(root / "voices/af_heart.pt")):
            samples = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
            total += samples.size
            if total > 24000*180:
                raise ValueError("Narration exceeds duration limit")
            energy += float(np.sum(samples.astype("float64") ** 2))
            peak = max(peak, float(np.max(np.abs(samples))))
            out.writeframes((np.clip(samples, -1, 1)*32767).astype("<i2").tobytes())
    if not total:
        raise ValueError("No audio generated")
    print(json.dumps({"worker_elapsed_s": round(time.perf_counter()-started, 4),
                      "worker_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "rms": (energy/total)**0.5, "peak": peak}))


if __name__ == "__main__":
    main()
