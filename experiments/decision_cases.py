"""Manually authored Phase 5 fixtures. No uploaded content is executed."""
import json
from pathlib import Path

from backend.app.decision.models import DecisionInput
from backend.app.engines.technical import TRACE_FIXTURE

ROOT = Path(__file__).resolve().parents[1]
JOB = "00000000-0000-0000-0000-000000000005"

# Authored example inputs, not inferred relationships or engine outputs.
DIAGRAMS = {
    "objects": ["Class", "Instance"], "threads": ["Thread", "Lock"],
    "walkthrough": ["Initialize total", "Add next item"],
    "and_gate": ["Both inputs high", "Output high"],
    "flip_flop": ["Clock edge", "Sample D"],
    "counter": ["State 0", "State 1", "State 2", "State 3"],
    "state_machine": ["Red", "Green", "Amber"],
    "timing": ["Clock edge", "Sampled value"], "equation": ["Subtract 3", "Divide by 2"],
    "multistep": ["Expand", "Collect", "Solve"],
    "water_cycle": ["Evaporation", "Condensation", "Precipitation"],
    "chronology": ["First event", "Second event", "Third event"],
    "hierarchy": ["Living things", "Plants", "Animals"],
    "relationships": ["Plants", "Herbivores", "Predators"], "image": ["Image", "Labeled region"],
}
TREES = {
    "arithmetic": ["int", 5], "equation": ["add", ["mul", ["int", 2], ["symbol", "x"]], ["int", -4]],
    "derivative": ["add", ["pow", ["symbol", "x"], 3], ["mul", ["int", 2], ["symbol", "x"]]],
    "function_graph": ["pow", ["symbol", "x"], 2],
    "multistep": ["add", ["pow", ["symbol", "x"], 2], ["int", -4]],
}


def cases():
    return json.loads((ROOT / "examples/decision/cases.json").read_text())


def make_input(case):
    name = case["name"]
    cid, oid = "con_" + name, "obj_" + name
    concept = {
        "contract_version": "1.0.0", "concept_id": cid, "title": name.replace("_", " "),
        "description": case["description"], "importance": "core",
        "domain": {"name": case["domain"]}, "coverage": {"required": True, "minimum_objectives": 1},
        "learning_objectives": [{"objective_id": oid, "description": case["description"],
                                 "target_concept_ids": [cid]}],
    }
    if "code" in case or case.get("trusted"):
        concept["programming"] = [{"language": case.get("language", "python"),
                                    "text": TRACE_FIXTURE if case.get("trusted") else case["code"],
                                    "purpose": "Inspect the supplied code"}]
    if "math" in case:
        concept["mathematics"] = [{"expression_id": "expression", "notation": "text",
                                   "expression": case["math"]}]
    if case.get("data"):
        concept["structured_data"] = [{"dataset_id": "samples", "columns": [
            {"name": "x", "type": "number"}, {"name": "y", "type": "number"}],
            "rows": [[0, 0], [1, 1], [2, 4]]}]
    structure = {
        "concept_id": cid, "features": [{"feature": f, "evidence": case["description"]}
                                        for f in case.get("features", [])],
        "required_operations": case.get("ops", []), "ready_operations": case.get("ready", []),
        "trusted_fixture": case.get("trusted", False), "alternatives": case.get("alternatives", []),
    }
    ready = set(case.get("ready", []))
    if "digital_logic" in ready:
        structure["logic"] = {"gate": "and" if name == "and_gate" else "xor",
                              "bits": 2, "ticks": 4}
    if "polynomial_math" in ready:
        structure["math_input"] = {"expression": case["math"], "tree": TREES[name]}
    if ready & {"diagram", "mind_map"}:
        labels = DIAGRAMS[name]
        nodes = {str(i): label for i, label in enumerate(labels)}
        edges = ([("0", "1", ""), ("0", "2", "")] if name == "hierarchy" else
                 [(str(i), str(i + 1), "") for i in range(len(labels) - 1)])
        structure["diagram"] = {"nodes": nodes, "edges": edges}
    if "numeric_graph" in ready:
        structure["graph"] = {"points": [[-1, 1], [0, 0], [1, 1]] if name == "function_graph"
                              else [[0, 0], [1, 1], [2, 0]]}
    if "animation" in ready:
        structure["motion_states"] = DIAGRAMS[name]
    if "pdf_text" in ready:
        structure["document_format"] = "pdf"
    if case.get("parts"):
        structure["parts"] = [{"text": p, "objective_ids": [oid]} for p in case["parts"]]
        if "math" in case:
            structure["parts"].append({"text": case["math"], "objective_ids": [oid]})
    sources, assets = [], []
    if case.get("resource"):
        kind = case["resource"]
        sid = "src_" + name
        source = {"source_id": sid, "kind": kind, "label": "Synthetic " + kind + " reference", "job_id": JOB}
        concept["source_references"] = [{"source_id": sid}]
        if kind == "image":
            aid = "asset_" + name
            source["asset_id"] = aid
            structure["source_asset_ids"] = [aid]
            assets.append({"contract_version": "1.0.0", "asset_id": aid, "job_id": JOB,
                           "category": "image", "source_id": sid, "media_format": "png",
                           "content_type": "image/png", "provenance": {
                               "origin": "synthetic", "sources": [{"source_id": sid}]}})
        sources.append(source)
    if case.get("prereq"):
        concept["prerequisites"] = ["con_foundation"]
    concepts = [concept]
    if case.get("prereq"):
        concepts.append({"contract_version": "1.0.0", "concept_id": "con_foundation",
                         "title": "State", "description": "A state records the current condition.",
                         "coverage": {"required": True}, "importance": "core",
                         "learning_objectives": [{"objective_id": "obj_foundation",
                                                  "description": "Define state",
                                                  "target_concept_ids": ["con_foundation"]}]})
    instructions = dict(case.get("instructions", {}))
    if instructions:
        sources.append({"source_id": "src_instructions", "kind": "instructions",
                        "label": "Synthetic structured instructions", "job_id": JOB})
        instructions["sources"] = [{"source_id": "src_instructions"}]
    return DecisionInput.model_validate({
        "job_id": JOB, "concepts": concepts, "structures": [structure], "sources": sources,
        "assets": assets, "instructions": instructions,
        "available_dependencies": ["visual_local", "python_local", "remotion_local", "kokoro_local"], "language": "en",
    })
