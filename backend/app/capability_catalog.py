"""Single versioned source for decision operations and registered engine capabilities."""
import hashlib
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[2] / "shared/orchestration/capabilities.json"


def load_catalog():
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate capability catalog key")
            result[key] = value
        return result
    return json.loads(CATALOG.read_text(), object_pairs_hook=unique_object)


def catalog_digest():
    return hashlib.sha256(CATALOG.read_bytes()).hexdigest()
