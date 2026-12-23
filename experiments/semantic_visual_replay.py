"""Replay public synthetic proposals without modifying them or calling a model."""
import argparse
import json
import re
from pathlib import Path

from backend.app.intelligence.semantic_visual_intent import (
    IntentError, compile_intent, passages_for,
)
from backend.app.intelligence.semantic_world import extract_world, identity
from backend.app.veim.visual_generate import indexed_words
from .controlled_visual import sources

ROOT = Path("docs/quality")


def translate(proposal, source, source_id, *, words=False, narration=""):
    passages = passages_for(source, source_id)
    issues, audit, entities, objects, relations, connections, actions = [], [], [], [], [], [], []
    labels = {}
    word_index = indexed_words(source) if words else []

    def issue(category, code, location):
        issues.append({"category":category, "code":code, "location":location})

    if proposal.get("mode") != "visual":
        issue("educational_incomplete", "legacy_not_visual", "scene")
    for i, obj in enumerate(proposal.get("objects", [])):
        label = obj.get("label", "")
        explicit_span = None
        if words:
            span = obj.get("span", [])
            if (not span or not 0 <= span[0] <= span[-1] < len(word_index)
                    or span[-1]-span[0] > 5 or len(span) > 2 and span != list(range(span[0], span[-1]+1))):
                issue("mechanical", "invalid_word_indices", f"object_{i}")
                continue
            label = source[word_index[span[0]].start():word_index[span[-1]].end()]
            explicit_span = (word_index[span[0]].start(), word_index[span[-1]].end())
        matches = []
        for p in passages:
            for m in re.finditer(r"(?<!\w)"+re.escape(label)+r"(?!\w)", p.text, re.I) if label else []:
                if not explicit_span or (p.start+m.start(),p.start+m.end()) == explicit_span:
                    matches.append((p, m))
        if len(matches) != 1:
            issue("evidence_unresolved", "ambiguous_or_missing_entity_term", f"object_{i}")
        else:
            p, m = matches[0]
            eid = f"entity_{i}"
            occurrences = list(re.finditer(r"(?<!\w)"+re.escape(label)+r"(?!\w)", p.text, re.I))
            occurrence = next(j for j,n in enumerate(occurrences) if n.start() == m.start())
            entities.append({"id":eid,"kind":"unknown","role":"unknown","label":m.group(),
                             "term":{"passage_id":p.id,"quote":m.group(),"occurrence":occurrence}})
            labels[i] = (eid, m.group())
            audit.append({"object":i,"normalization":"source_case_resolution","passage":p.id,
                          "span":[p.start+m.start(),p.start+m.end()]})
        shape = obj.get("shape")
        if shape not in ("circle","rectangle","diamond","polygon","path","text","math"):
            issue("unsupported", "legacy_shape", f"object_{i}")
            continue
        points, targets = obj.get("points", []), obj.get("target_points", [])
        geometry = None
        if shape in ("polygon","path"):
            if (len(points) < 2 or any(len(p) != 2 or any(not -1 <= n <= 1 for n in p)
                    for p in [*points,*targets]) or targets and len(points) != len(targets)):
                issue("geometry", "invalid_declared_normalized_path", f"object_{i}")
            else:
                geometry = {"space":"normalized_box","vertices":points,"target_vertices":targets}
                audit.append({"object":i,"normalization":"legacy_normalized_path_preserved"})
        elif points or targets:
            issue("geometry", "unexpected_vector_geometry", f"object_{i}")
        w,h = 8+4*obj.get("w", 0), 8+3*obj.get("h", 0)
        if shape == "circle":
            w = h = min(w,h)
        if not (0 <= obj.get("x", -1) <= 100 and 0 <= obj.get("y", -1) <= 100):
            issue("geometry", "invalid_inset_position", f"object_{i}")
        objects.append({"id":f"object_{i}","entity":f"entity_{i}","shape":shape,
            "placement":{"canvas":{"space":"inset_percent","x":obj.get("x"),"y":obj.get("y")}},
            "dimensions":[w,h],"geometry":geometry})
        audit.append({"object":i,"normalization":"legacy_inset_percent_and_dimensions",
                      "dimensions":[w,h]})

    for i, link in enumerate(proposal.get("links", [])):
        a,b = link.get("a"), link.get("b")
        if not isinstance(a, int) or not isinstance(b, int) or a == b or not (
                0 <= a < len(proposal.get("objects",[])) and 0 <= b < len(proposal.get("objects",[]))):
            issue("mechanical", "invalid_link_endpoint", f"link_{i}")
            continue
        if a not in labels or b not in labels:
            issue("evidence_unresolved", "endpoint_identity_unresolved", f"link_{i}")
            continue
        if not link.get("directed", False):
            issue("evidence_unresolved", "legacy_relationship_kind_unspecified", f"link_{i}")
            continue
        evidence = link.get("evidence")
        candidates = [p for p in passages if (not evidence or evidence.casefold() in p.text.casefold())]
        matches = []
        for p in candidates:
            world = extract_world(p.text)
            names = {e.id:identity(e.label) for e in world.entities}
            matches.extend((r.kind,p.id) for r in world.relations if len(r.objects) == 1 and
                names[r.subject] == identity(labels[a][1]) and names[r.objects[0]] == identity(labels[b][1]))
        if len(matches) != 1:
            issue("evidence_unresolved", "legacy_relationship_entailment_unverified", f"link_{i}")
            continue
        kind,pid = matches[0]
        relations.append({"id":f"rel_{i}","source":labels[a][0],"target":labels[b][0],
                          "kind":kind,"passages":[pid]})
        connections.append({"id":f"link_{i}","relation":f"rel_{i}",
                            "source":f"object_{a}","target":f"object_{b}","directed":True})
        audit.append({"link":i,"normalization":"unique_explicit_source_grammar","passage":pid,"kind":kind})

    for i, action in enumerate(proposal.get("actions", [])):
        target, kind = action.get("target"), action.get("kind")
        if target not in labels:
            issue("evidence_unresolved", "action_target_identity_unresolved", f"action_{i}")
            continue
        if kind not in ("create","move","scale","transform","highlight","reveal","fade"):
            issue("unsupported", "legacy_action", f"action_{i}")
            continue
        a = {"target":f"object_{target}","kind":kind,"start":action.get("start"),"end":action.get("end")}
        if kind == "move":
            obj = proposal["objects"][target]
            x,y = obj["x"]+action.get("dx",0), obj["y"]+action.get("dy",0)
            a["destination"] = {"canvas":{"space":"inset_percent","x":x,"y":y}}
        if kind == "scale":
            a["scale"] = action.get("amount",1)
        if kind == "transform" and action.get("target_shape"):
            a["target_shape"] = action["target_shape"]
        actions.append(a)
        audit.append({"action":i,"normalization":"legacy_action_preserved","kind":kind})
    if not any(a["kind"] in ("move","scale","transform","reveal") for a in actions):
        issue("educational_incomplete", "required_demonstration_has_no_dynamic_action", "scene")
    if not labels:
        issue("educational_incomplete", "no_resolved_entities", "scene")
    normalize = lambda text: " ".join(text.casefold().split())
    narration_ids = []
    for start in range(len(passages)):
        for end in range(start+1, min(len(passages),start+8)+1):
            if normalize(" ".join(p.text for p in passages[start:end])) == normalize(narration):
                narration_ids = [p.id for p in passages[start:end]]
    if not narration_ids:
        issue("evidence_unresolved", "legacy_narration_entailment_unverified", "scene")
    else:
        audit.append({"normalization":"exact_narration_passages","passages":narration_ids})
    if issues:
        return None, {"status":"rejected","issues":issues,"audit":audit}
    used_passages = list(dict.fromkeys(e["term"]["passage_id"] for e in entities))
    if len(used_passages) > 4:
        issue("unsupported", "objective_evidence_exceeds_bound", "scene")
    intent = {"scope":"conceptual_illustration","entities":entities,"objects":objects,
        "relationships":relations,"connections":connections,"actions":actions,
        "objectives":[{"id":"lesson","description":"Demonstrate the requested source relationship",
            "passages":used_passages,"objects":[o["id"] for o in objects],"requires_motion":True}],
        "narration":narration, "narration_evidence":narration_ids, "cues":[]}
    # Never truncate a source narration to make the proposal eligible.
    if len(narration) > 600:
        return None, {"status":"rejected","issues":[{"category":"educational_incomplete",
            "code":"narration_exceeds_bound","location":"scene"}],"audit":audit}
    if issues:
        return None, {"status":"rejected","issues":issues,"audit":audit}
    try:
        board, spec, trace = compile_intent(intent, source, source_id)
        return (board,spec), {"status":"compiled","issues":[],"audit":audit,"compiler_audit":trace}
    except (IntentError, ValueError) as exc:
        issue(getattr(exc,"category","geometry"), getattr(exc,"code","invalid_intent"), getattr(exc,"location",""))
        return None, {"status":"rejected","issues":issues,"audit":audit}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    saved = json.loads((ROOT/"controlled_visual_evidence.json").read_text())
    qwen = json.loads((ROOT/"controlled_visual_qwen_proposals.json").read_text())
    rows = []
    for scene, (_, sid, _, source) in zip(saved["luna"]["plan"]["scenes"], sources(), strict=True):
        _, report = translate(scene["visual"], source, sid, narration=scene["narration"])
        rows.append({"model":"luna","scene":sid,**report})
    for partition in ("segmented","same_full_excerpts"):
        for scene in qwen[partition]:
            for i, raw in enumerate(scene["proposals"]):
                try:
                    proposal = json.loads(raw)
                except ValueError:
                    rows.append({"model":"qwen","partition":partition,"scene":scene["scene_id"],"attempt":i,
                        "status":"rejected","issues":[{"category":"mechanical","code":"invalid_json","location":"scene"}]})
                    continue
                _, report = translate(proposal, scene["source"], scene["scene_id"],
                    words=True, narration=scene["source"])
                rows.append({"model":"qwen","partition":partition,"scene":scene["scene_id"],"attempt":i,**report})
    args.output.write_text(json.dumps({"scope":"unchanged saved proposals; no model requests",
        "results":rows},indent=2,ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
