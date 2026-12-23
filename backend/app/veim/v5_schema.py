"""Deterministic schema for the experimental V5 target only."""
import argparse
import json

from .baseline import ROOT
from .v5_data import Target

PATH = ROOT / "docs/veim/target_v5.schema.json"


def schema_text():
    return json.dumps(Target.model_json_schema(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--write", action="store_true")
    a = p.parse_args()
    if a.write:
        PATH.write_text(schema_text())
    elif PATH.read_text() != schema_text():
        raise SystemExit("V5 schema drift")
    else:
        print("V5 schema matches")
