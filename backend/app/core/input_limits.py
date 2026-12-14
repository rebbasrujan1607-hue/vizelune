import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
INPUT_LIMITS = json.loads((PROJECT_ROOT / "shared" / "input_limits.json").read_text(encoding="utf-8"))
