"""Predeclared conservative research gate. No production approval is implied."""
import argparse
import json
from pathlib import Path


def decide(validation, development):
    if validation["adapter_sha256"] != development["adapter_sha256"]:
        raise ValueError("Evaluation used different adapters")
    checks = {}
    for name, report in (("validation", validation), ("development", development)):
        base, tuned = report["summary"]["base"], report["summary"]["tuned"]
        checks[name + "_validity"] = tuned["valid"] >= base["valid"]
        for metric in ("intent", "content_method", "content_visual"):
            checks[name + "_" + metric] = tuned[metric]["correct"] >= base[metric]["correct"]
        checks[name + "_capabilities"] = tuned["content_capabilities"]["exact"] >= base["content_capabilities"]["exact"]
    b, t = validation["summary"]["base"]["outcome_proxy"], validation["summary"]["tuned"]["outcome_proxy"]
    checks["fine_intent"] = t["fine_intent_correct"] >= b["fine_intent_correct"]
    checks["outcome_overlap"] = t["mean_token_jaccard"] >= b["mean_token_jaccard"]
    checks["no_more_false_content"] = t["unsupported_content_claims"] <= b["unsupported_content_claims"]
    checks["no_more_unmarked_examples"] = t["unmarked_suggested_examples"] <= b["unmarked_suggested_examples"]
    checks["some_pedagogy_gain"] = (t["fine_intent_correct"] > b["fine_intent_correct"] or
        validation["summary"]["tuned"]["content_method"]["correct"] >
        validation["summary"]["base"]["content_method"]["correct"])
    return {"adapter_sha256": validation["adapter_sha256"], "checks": checks,
            "eligible_for_one_shot_sealed": all(checks.values()),
            "decision": "research_only_no_deployment"}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("validation", "development", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    result = decide(json.loads(a.validation.read_text()), json.loads(a.development.read_text()))
    with a.output.open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result, indent=2))
