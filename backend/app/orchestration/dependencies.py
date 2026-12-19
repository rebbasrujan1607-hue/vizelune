"""Validate graph structure and distinguish ordering from data dependencies."""
from graphlib import CycleError, TopologicalSorter
from types import UnionType
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel

ASSET_PRODUCERS = {"source_inventory", "code_trace", "animation_specification", "mind_map_specification",
                   "diagram_specification", "graph_specification", "source_asset_specification",
                   "screen_content", "narration_specification", "subtitle_specification", "render_manifest"}

# Shapes of the Phase 4 normalized outputs used in inter-task links.
OUTPUT_SHAPES = {"blocks": list, "concepts": list, "sections": list, "nodes": (list, dict),
                 "edges": list, "events": list, "stdout": list, "counter": list, "states": list,
                 "truth_table": list, "points": list, "duration_us": int, "sample_rate": int,
                 "cues": list, "timeline": dict, "scene_bounds": list, "manifest": dict,
                 "media": dict, "heading": str, "asset_id": str, "source_id": str,
                 "derived_asset_id": str, "report": dict, "checks": list, "timing": str,
                 "syntax_errors": bool, "exact": str, "approximate_points": list}


def accepts_shape(annotation, shape):
    if annotation is Any:
        return True
    origin = get_origin(annotation)
    if origin in (Union, UnionType):
        return any(accepts_shape(a, shape) for a in get_args(annotation))
    expected = origin or annotation
    if isinstance(expected, type) and issubclass(expected, BaseModel):
        expected = dict
    return expected is shape


def check_argument_links(task, by_id):
    from .adapters import ARGUMENTS
    fields = ARGUMENTS[task.request.capability].model_fields
    for name, value in task.arguments.items():
        if name not in fields or not isinstance(value, dict):
            continue
        shapes = None
        if "$asset" in value:
            shapes = (str,)
        elif "$ref" in value:
            path = value.get("path", [])
            if not path:
                shapes = (dict,)
            elif len(path) == 1 and path[0] in OUTPUT_SHAPES:
                shape = OUTPUT_SHAPES[path[0]]
                shapes = shape if isinstance(shape, tuple) else (shape,)
        elif "$layout" in value:
            shapes = (dict,) if value["$layout"].get("field") == "timeline" else (list,)
        if shapes and not any(accepts_shape(fields[name].annotation, shape) for shape in shapes):
            raise ValueError("Incompatible producer and argument shapes")


def references(value):
    if isinstance(value, dict):
        if "$ref" in value:
            yield value["$ref"], "data"
        elif "$asset" in value:
            yield value["$asset"], "data"
        else:
            for child in value.values():
                yield from references(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from references(child)


def links(value):
    if isinstance(value, dict):
        if "$ref" in value:
            if set(value) - {"$ref", "path"} or not isinstance(value.get("path", []), list):
                raise ValueError("Invalid data reference")
            yield value["$ref"], "data", value.get("path", [])
        elif "$asset" in value:
            if set(value) - {"$asset", "index"} or type(value.get("index", 0)) is not int or value.get("index", 0) < 0:
                raise ValueError("Invalid asset reference")
            yield value["$asset"], "asset", []
        else:
            for child in value.values():
                yield from links(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from links(child)


def ordered(tasks):
    by_id = {t.task_id: t for t in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("Duplicate task identifier")
    for task in tasks:
        deps = {d.task_id: d.kind for d in task.dependencies}
        if len(deps) != len(task.dependencies) or task.task_id in deps or not set(deps) <= set(by_id):
            raise ValueError("Invalid task dependency")
        if any(deps.get(key) != kind for key, kind in references(task.arguments)):
            raise ValueError("Data reference requires a declared data dependency")
        from .validation import FIELDS
        for key, kind, path in links(task.arguments):
            if key not in by_id or deps.get(key) != "data":
                raise ValueError("Missing data producer")
            cap = by_id[key].request.capability
            if kind == "asset" and cap not in ASSET_PRODUCERS:
                raise ValueError("Producer does not produce assets")
            if path and (not isinstance(path[0], str) or path[0] not in FIELDS[cap] | {
                "exact", "approximate_points", "counter", "truth_table", "duration_us",
                "source_catalog", "embedded_asset_ids", "limitations", "asset_id", "media", "checks"
            }):
                raise ValueError("Unknown producer output field")
        if any(by_id[key].standby for key in deps):
            raise ValueError("Standby tasks cannot be ordinary prerequisites")
        check_argument_links(task, by_id)
    try:
        sorter = TopologicalSorter({k: sorted(d.task_id for d in by_id[k].dependencies) for k in sorted(by_id)})
        return list(sorter.static_order())
    except CycleError as exc:
        raise ValueError("Task dependency cycle") from exc


def resolve(value, results):
    if isinstance(value, dict):
        if "$layout" in value:
            if set(value) != {"$layout"}:
                raise ValueError("Invalid layout reference")
            from .layout import counter_layout, text_scene_layout
            args = resolve(value["$layout"], results)
            mode = args.pop("mode", "counter")
            if mode not in ("counter", "text"):
                raise ValueError("Unknown layout mode")
            return (text_scene_layout if mode == "text" else counter_layout)(**args)
        if "$ref" in value:
            if set(value) - {"$ref", "path"}:
                raise ValueError("Invalid data reference")
            obj = results[value["$ref"]]["data"]
            for key in value.get("path", []):
                obj = obj[key]
            return obj
        if "$asset" in value:
            if set(value) - {"$asset", "index"}:
                raise ValueError("Invalid asset reference")
            return results[value["$asset"]]["assets"][value.get("index", 0)]["asset_id"]
        return {k: resolve(v, results) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, results) for v in value]
    return value
