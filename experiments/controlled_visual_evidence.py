"""Summarize the saved synthetic experiment without invoking any model."""
import argparse
import json
import re
from pathlib import Path

from pydantic import ValidationError

from backend.app.intelligence.visual_intelligence import compile_proposal, rejection_reason
from .controlled_visual import TeachingPlan, request


def failure(exc):
    if isinstance(exc, ValidationError):
        return {"category": "visual_geometry_or_schema", "errors": [
            {"location": list(e["loc"]), "type": e["type"],
             "reason": str(e.get("ctx", {}).get("error", ""))[:120]}
            for e in exc.errors(include_input=False, include_url=False)[:8]]}
    return {"category": rejection_reason(exc), "message": str(exc)[:160]}


def inspect_scene(scene, excerpt):
    visual, source = scene.visual, excerpt.text
    def canonical(text):
        match = re.search(re.escape(text), source, re.IGNORECASE) if text else None
        return match.group() if match else ""

    labels = [canonical(o.label) for o in visual.objects]
    issues = []
    for i, link in enumerate(visual.links):
        evidence = canonical(link.evidence)
        if max(link.a, link.b) >= len(labels) or link.a == link.b:
            issues.append({"link": i, "issue": "invalid_reference"})
        elif not evidence or any(not labels[n] or labels[n] not in evidence for n in (link.a, link.b)):
            issues.append({"link": i, "issue": "endpoint_labels_not_in_same_exact_evidence",
                           "endpoint_labels": [labels[link.a], labels[link.b]]})
    for i, obj in enumerate(visual.objects):
        if obj.label and not labels[i]:
            issues.append({"object": i, "issue": "label_not_in_source"})
        if any(abs(v) > 1 for pt in obj.points + obj.target_points for v in pt):
            issues.append({"object": i, "issue": "vector_coordinates_outside_normalized_range"})
        if obj.shape in ("polygon", "path", "arrow") and obj.shape != "diamond" and len(obj.points) < 2:
            issues.append({"object": i, "issue": "missing_vector_points"})
    for i, action in enumerate(visual.actions):
        if any(action.target in (l.a, l.b) for l in visual.links) and action.kind in (
                "move", "scale", "rotate", "transform"):
            issues.append({"action": i, "issue": "transform_of_linked_object"})
        if action.target < len(visual.objects):
            obj = visual.objects[action.target]
            if action.kind == "transform" and not (
                obj.shape == "polygon" and obj.target_points
                or obj.shape in ("rectangle", "diamond") and action.target_shape):
                issues.append({"action": i, "issue": "unsupported_transform_shape"})
    for anchor in visual.anchors:
        if anchor.casefold() not in scene.narration.casefold():
            issues.append({"issue": "anchor_not_in_narration"})
    try:
        compile_proposal(visual, source, scene.narration, ["con_control"], excerpt.objective_ids)
        compilation = {"accepted": True}
    except (ValueError, TypeError, IndexError, StopIteration) as exc:
        compilation = {"accepted": False, **failure(exc)}
    return {"source_id": scene.source_id, "first_compilation": compilation,
            "additional_preflight_findings": issues,
            "note": "Preflight findings are independent checks; compilation stops at its first error."}


def summarize_qwen(trace):
    from backend.app.veim.visual_generate import indexed_words
    offset, rows = 0, []
    for item, result in zip(trace["inputs"], trace["results"], strict=True):
        attempts = []
        for attempt in result["attempts"]:
            record = trace["attempt_records"][offset]
            offset += 1
            detail = record.get("detail", "").splitlines()
            # Repeat the span checks for diagnostics only; never repair the proposal.
            words = indexed_words(item["source"])
            candidate = json.loads(record["raw"])
            issues, offsets = [], []
            for i, obj in enumerate(candidate.get("objects", [])):
                span = obj["span"]
                a, b = span[0], span[-1]
                if not 0 <= a <= b < len(words) or b-a > 5 or (
                    len(span) > 2 and span != list(range(a, b+1))):
                    issues.append({"object": i, "issue": "invalid_word_indices", "span": span})
                    offsets.append(None)
                else:
                    start, end = words[a].start(), words[b].end()
                    if end-start > 40:
                        issues.append({"object": i, "issue": "label_too_long", "span": span})
                    offsets.append((start, end))
            for i, link in enumerate(candidate.get("links", [])):
                if max(link["a"], link["b"]) >= len(offsets):
                    issues.append({"link": i, "issue": "invalid_reference"})
                    continue
                pair = [offsets[link["a"]], offsets[link["b"]]]
                if not all(pair):
                    continue
                start, end = min(p[0] for p in pair), max(p[1] for p in pair)
                if re.search(r"[.!?\n]", item["source"][start:end]) or end-start > 160:
                    issues.append({"link": i, "issue": "cross_sentence_or_long_span"})
            attempts.append({"stage": record["stage"], "error": detail[0][:160] if detail else None,
                "reported_reason": attempt["reason"], "generated_tokens": attempt["tokens"],
                "prompt_tokens": attempt["prompt_tokens"], "preflight_findings": issues})
        rows.append({"scene_id": item["id"], "attempts": attempts,
                     "accepted": result["proposal"] is not None})
    return rows


def qwen_proposals(trace):
    offset, scenes = 0, []
    for item, result in zip(trace["inputs"], trace["results"], strict=True):
        proposals = []
        for _ in result["attempts"]:
            proposals.append(trace["attempt_records"][offset]["raw"])
            offset += 1
        scenes.append({"scene_id": item["id"], "source": item["source"], "proposals": proposals})
    return scenes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-result", type=Path, required=True)
    parser.add_argument("--qwen-trace", type=Path, required=True)
    parser.add_argument("--qwen-whole", type=Path, required=True)
    parser.add_argument("--controls", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qwen-proposals-output", type=Path)
    args = parser.parse_args()
    raw = (args.live_result / "provider-output.json").read_text()
    plan = TeachingPlan.model_validate_json(raw)
    req, _ = request()
    result = json.loads((args.live_result / "result.json").read_text())
    trace = json.loads(args.qwen_trace.read_text())
    whole = json.loads(args.qwen_whole.read_text())
    controls = json.loads(args.controls.read_text())
    report = {"scope": "Synthetic development inputs only; no model invoked by this command.",
        "luna": {"schema_valid": True, "plan": plan.model_dump(mode="json"), "execution": result,
                 "compilation": [inspect_scene(s, e) for s, e in zip(plan.scenes, req.excerpts, strict=True)]},
        "qwen": {"kind": "local_reproduction_not_original_capture", "scenes": summarize_qwen(trace),
                 "same_full_excerpts": summarize_qwen(whole)},
        "manual_controls": [{k: c[k] for k in ("kind", "media", "seconds", "validation")} for c in controls]}
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    if args.qwen_proposals_output:
        raw_report = {"kind": "local_reproduction_not_original_capture",
                      "segmented": qwen_proposals(trace), "same_full_excerpts": qwen_proposals(whole)}
        args.qwen_proposals_output.write_text(json.dumps(raw_report, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
