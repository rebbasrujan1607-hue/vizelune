from .models import Visualization


def evaluate(classification, structure, matches):
    features = set(classification.features)
    if structure.visual_feasibility_unknown:
        return Visualization(necessity="unresolved", rationale="Visual feasibility needs structured evidence.")
    preferences = []
    for feature, method in (("code", "code_first"), ("math", "graph"), ("spatial", "diagram"),
                            ("interconnection", "diagram"),
                            ("state", "diagram"), ("sequence", "flowchart"), ("hierarchy", "mind_map"),
                            ("data", "graph"), ("comparison", "comparison_table"), ("illustration", "source_illustration"),
                            ("temporal", "animation")):
        if feature in features and method not in preferences:
            preferences.append(method)
    operations = {"code_first": "screen_code", "graph": "numeric_graph", "diagram": "diagram",
                  "flowchart": "diagram", "mind_map": "mind_map", "source_illustration": "source_image",
                  "animation": "animation", "comparison_table": "screen_text"}
    feasible = any(matches(operations[m]).usable for m in preferences)
    if structure.visual_required:
        visual_methods = {"diagram", "flowchart", "mind_map", "graph", "source_illustration", "animation"}
        visual_feasible = any(matches(operations[m]).usable for m in preferences if m in visual_methods)
        if not visual_feasible:
            return Visualization(necessity="unresolved", preferred=preferences, feasible=False,
                                 rationale="A required visual lacks supported structured input.")
        return Visualization(necessity="required", preferred=preferences,
                             feasible=True, rationale="Explicit visual requirement has supported input.")
    if features & {"spatial", "state", "sequence", "temporal", "code", "math", "hierarchy", "comparison"}:
        return Visualization(necessity="beneficial", preferred=preferences, feasible=feasible,
                             rationale="Structured relationships or operations can benefit from representation.")
    if features & {"interconnection", "data", "illustration"}:
        return Visualization(necessity="optional", preferred=preferences, feasible=feasible,
                             rationale="A visual may help but is not required by the supplied structure.")
    return Visualization(necessity="unnecessary", rationale="A concise textual explanation suffices for the supplied structure.")
