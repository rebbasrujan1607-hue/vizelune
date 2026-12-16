import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = sorted((ROOT / "examples" / "contracts").glob("*.json"))


@pytest.fixture
def example_data():
    return json.loads((ROOT / "examples" / "contracts" / "java-multithreading.json").read_text())
