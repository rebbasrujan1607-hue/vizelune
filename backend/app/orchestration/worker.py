"""Private subprocess entry point. Only typed, allowlisted adapters are callable."""
import json
import math
import os
import resource
import sys
from pathlib import Path

from ..contracts.engines import EngineRequest
from ..engines.common import Context
from .adapters import invoke


def main():
    folder = Path(sys.argv[1]).resolve()
    raw = json.loads((folder / "request.json").read_text())
    file_limit = raw["file_bytes"]
    resource.setrlimit(resource.RLIMIT_FSIZE, (file_limit, file_limit))
    seconds = math.ceil(raw["seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (seconds + 2, seconds + 3))
    ctx = Context(folder)
    for key, rel in raw["files"].items():
        path = (folder / rel).resolve()
        if not path.is_relative_to(folder / "inputs") or not path.is_file():
            raise ValueError("Invalid input path")
        ctx.files[key] = path
        if key in raw["generated"]:
            ctx.published[key] = path
    request = EngineRequest.model_validate(raw["request"])
    result = invoke(request, ctx, raw["arguments"])
    math_verified = False
    if request.capability == "math_calculation" and result.response.status == "succeeded":
        from .math_validation import verify
        math_verified = verify(raw["arguments"], result.data)
    body = {"response": result.response.model_dump(mode="json"), "data": result.data,
            "math_verified": math_verified,
            "assets": [a.model_dump(mode="json") for a in result.assets],
            "paths": {k: str(v.relative_to(folder)) for k, v in result.paths.items()},
            "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
            (1 if sys.platform == "darwin" else 1024)}
    encoded = json.dumps(body, allow_nan=False).encode()
    if len(encoded) > raw["result_bytes"]:
        raise ValueError("Result exceeds limit")
    (folder / "result.json").write_bytes(encoded)


if __name__ == "__main__":
    main()
