"""Local-only MLX inference process. Accepts prompts, not commands or paths."""
import contextlib
import json
import os
import sys
import time


def main():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_DATASETS_OFFLINE="1", VIZELUNE_ENABLE_LIVE_AI="0")
    wire = sys.stdout

    def send(value):
        wire.write(json.dumps(value, ensure_ascii=True) + "\n")
        wire.flush()

    try:
        from backend.app.veim.v5_resources import configure_mlx, enforce, sample
        from backend.app.veim.pretrained import MODEL_PATH, REVISION
        from scripts.veim_fetch_model import verify_local
        initial = sample()
        enforce(initial, initial)
        verify_local()
        with contextlib.redirect_stdout(sys.stderr):
            import mlx.core as mx
            from mlx_lm import load, stream_generate
            from mlx_lm.sample_utils import make_sampler
            configure_mlx(mx)
            model, tokenizer = load(str(MODEL_PATH), tokenizer_config={"trust_remote_code": False},
                                    trust_remote_code=False)
        metrics = sample(mx)
        enforce(metrics, initial)
        send({"ready": True, "revision": REVISION, "metrics": metrics})
        for line in sys.stdin:
            request = json.loads(line)
            if set(request) != {"system", "data", "max_tokens"} or not 1 <= request["max_tokens"] <= 320:
                raise ValueError("invalid_request")
            started = time.monotonic()
            enforce(sample(mx), initial)
            with contextlib.redirect_stdout(sys.stderr):
                prompt = tokenizer.apply_chat_template(
                    [{"role": "system", "content": request["system"]},
                     {"role": "user", "content": request["data"]}],
                    tokenize=False, add_generation_prompt=True, enable_thinking=False)
                chunks, last = [], None
                for response in stream_generate(model, tokenizer, prompt=prompt,
                        max_tokens=request["max_tokens"], sampler=make_sampler(temp=0.0)):
                    chunks.append(response.text)
                    last = response
                    if getattr(response, "generation_tokens", 0) % 64 == 0:
                        enforce(sample(mx), initial)
            metrics = sample(mx)
            enforce(metrics, initial)
            send({"text": "".join(chunks).strip(),
                  "prompt_tokens": getattr(last, "prompt_tokens", None),
                  "generated_tokens": getattr(last, "generation_tokens", None),
                  "seconds": round(time.monotonic()-started, 3), "metrics": metrics})
    except Exception as exc:
        # Exception messages may contain paths or environment data.
        send({"error": "worker_" + type(exc).__name__})
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
