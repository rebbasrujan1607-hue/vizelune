"""Isolated smoke experiment. Never reads production jobs or loads a production model."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import resource
import time
from types import SimpleNamespace

from .contracts import Example
from .evaluate import ROOT, SEED, load_examples, primary_method
from .propose import propose

EXPANSION = ROOT / "data/veim/expansion_v2.jsonl"

# Topic groups used for conservative exclusion, not model features.
CATEGORIES = {
    "fraction_addition": "process", "stack": "definition", "heat_transfer": "process",
    "cell_membrane": "definition", "linear_equation": "formula", "list_syntax": "other",
    "probability": "definition", "queue": "definition", "energy": "definition",
    "evaporation": "process", "database_index": "definition", "geometric_similarity": "comparison",
    "xor_reserved": "definition", "binary_search_reserved": "process", "market_prices": "definition",
    "distance_plot": "other", "network_links": "definition",
}
RELATED = {
    "fraction_addition": "fractions", "fraction_reciprocal": "fractions",
    "stack": "linear_containers", "queue": "linear_containers",
    "cell_membrane": "cell_boundary", "osmosis": "cell_boundary",
    "probability": "probability", "conditional_probability": "probability",
    "distance_plot": "motion_graph", "velocity_axes": "motion_graph",
    "xor_reserved": "boolean_gates", "boolean_not": "boolean_gates", "nand_relation": "boolean_gates",
    "boolean_or": "boolean_gates", "half_adder": "boolean_gates", "counter_steps": "boolean_gates",
}
TARGETS = ("intent", "category", "method", "visual_form", "capabilities")


def group(row):
    return RELATED.get(row["family"], row["family"])


def read_rows():
    seed = [e.model_dump() for e in load_examples(SEED)]
    for row in seed:
        row["category"] = CATEGORIES[row["family"]] if row["intent"] != "instruction_only" else "unknown"
    expansion = []
    for line in EXPANSION.read_text().splitlines():
        row = json.loads(line)
        category = row.pop("category")
        expansion.append({**Example.model_validate(row).model_dump(), "category": category})
    return seed, expansion


def target(row, name):
    return (row[name] or "none") if name != "capabilities" else sorted(set(row[name]))


def rule_prediction(text):
    b = propose(text)
    method = primary_method(b)
    visual = method if method in ("sequence", "comparison", "formula", "code", "diagram", "graph") else (
        "text" if method else "none")
    return {"intent": b.intent, "method": method or "none", "visual_form": visual,
            "capabilities": sorted({c for o in b.objectives for c in o.required_capabilities})}


def train_models(rows):
    if not rows or any(r["review"] != "author_checked" or r["split"] != "train" for r in rows):
        raise ValueError("Smoke fitting is restricted to author-checked original training rows")
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.multiclass import OneVsRestClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import MultiLabelBinarizer

    texts = [r["source"] for r in rows]
    models = {}
    for name in TARGETS:
        labels = [target(r, name) for r in rows]
        encoder = None
        if name == "capabilities":
            encoder = MultiLabelBinarizer()
            labels = encoder.fit_transform(labels)
            estimator = OneVsRestClassifier(LogisticRegression(max_iter=1000, random_state=42))
        else:
            estimator = LogisticRegression(max_iter=1000, random_state=42)
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True), estimator)
        model.fit(texts, labels)
        models[name] = (model, encoder)
    return models


def predict(models, texts):
    result = [{} for _ in texts]
    for name, (model, encoder) in models.items():
        values = model.predict(texts)
        if encoder is not None:
            values = [list(x) for x in encoder.inverse_transform(values)]
        for row, value in zip(result, values):
            row[name] = value
    return result


def metrics(truth, predictions, names):
    from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                                 precision_recall_fscore_support)
    from sklearn.preprocessing import MultiLabelBinarizer
    result = {}
    for name in names:
        y = [target(r, name) for r in truth]
        p = [r[name] for r in predictions]
        if name == "capabilities":
            enc = MultiLabelBinarizer().fit(y + p)
            yt, yp = enc.transform(y), enc.transform(p)
            if not len(enc.classes_):
                result[name] = {"exact_match": 1.0, "labels": [], "per_class": {}}
                continue
            precision, recall, f1, support = precision_recall_fscore_support(yt, yp, zero_division=0)
            per_class = {label: {"precision": float(p), "recall": float(r), "f1": float(f), "support": int(s)}
                         for label, p, r, f, s in zip(enc.classes_, precision, recall, f1, support)}
            averages = {}
            for average in ("micro", "macro"):
                p, r, f, _ = precision_recall_fscore_support(yt, yp, average=average, zero_division=0)
                averages[average] = {"precision": float(p), "recall": float(r), "f1": float(f)}
            result[name] = {"exact_match": float(accuracy_score(yt, yp)), "per_class": per_class,
                            "labels": list(enc.classes_), "averages": averages}
        else:
            labels = sorted(set(y + p))
            result[name] = {"accuracy": float(accuracy_score(y, p)), "labels": labels,
                            "confusion_matrix": confusion_matrix(y, p, labels=labels).tolist(),
                            "per_class": classification_report(y, p, labels=labels, output_dict=True, zero_division=0)}
    return result


def parameter_fingerprint(models):
    """Stable fitted parameters, independent of pickle object serialization."""
    def estimator_params(est):
        if hasattr(est, "estimators_"):
            return {"classes": est.classes_.tolist(), "estimators": [estimator_params(e) for e in est.estimators_]}
        return {"classes": getattr(est, "classes_", []).tolist() if hasattr(est, "classes_") else [],
                "coef": est.coef_.tolist() if hasattr(est, "coef_") else [],
                "intercept": est.intercept_.tolist() if hasattr(est, "intercept_") else [],
                "constant": est.y_.tolist() if hasattr(est, "y_") else []}
    params = {}
    for name, (pipeline, encoder) in models.items():
        vectorizer, estimator = pipeline.steps[0][1], pipeline.steps[1][1]
        params[name] = {"vocabulary": vectorizer.vocabulary_, "idf": vectorizer.idf_.tolist(),
                        "estimator": estimator_params(estimator),
                        "labels": encoder.classes_.tolist() if encoder is not None else []}
    return hashlib.sha256(json.dumps(params, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run(output=None, compare_report=None):
    import joblib
    import numpy, scipy, sklearn, threadpoolctl
    from sklearn.metrics import precision_recall_fscore_support
    from .evaluate import legacy_method
    from ..orchestration.registry import registry
    snapshot = registry()
    seed, expanded = read_rows()
    training = [r for r in seed if r["split"] == "train"]
    groups = {group(r) for r in training}
    start = time.perf_counter()
    models = train_models(training)
    fit_seconds = time.perf_counter() - start
    report = {"version": "2.0.0", "status": "smoke_test_only", "training_source": "original author-checked synthetic seed only",
              "training_rows": len(training), "training_groups": sorted(groups), "fit_seconds": fit_seconds,
              "versions": {"scikit-learn": sklearn.__version__, "numpy": numpy.__version__, "scipy": scipy.__version__,
                           "joblib": joblib.__version__, "threadpoolctl": threadpoolctl.__version__},
              "evaluation": {}}
    for label, pool in (("original_validation", [r for r in seed if r["split"] == "validation"]),
                        ("original_test", [r for r in seed if r["split"] == "test"]),
                        ("expanded_validation", [r for r in expanded if r["split"] == "validation"]),
                        ("expanded_test", [r for r in expanded if r["split"] == "test"]),
                        ("reserved_acceptance", [r for r in seed if r["split"] == "acceptance"])):
        selected = [r for r in pool if group(r) not in groups]
        if not selected:
            continue
        texts = [r["source"] for r in selected]
        start = time.perf_counter()
        predictions = predict(models, texts)
        elapsed = time.perf_counter() - start
        rules = [rule_prediction(t) for t in texts]
        # Abstention is scored only against instruction-only intent, not factual safety.
        actual_abstain = [r["intent"] == "instruction_only" for r in selected]
        def abstention(predicted):
            p, r, f, _ = precision_recall_fscore_support(actual_abstain, predicted, average="binary", zero_division=0)
            return {"precision": float(p), "recall": float(r), "f1": float(f),
                    "positive_support": sum(actual_abstain)}
        content = [r for r in selected if r["intent"] in ("content", "mixed")]
        legacy = [legacy_method(SimpleNamespace(**r), snapshot) for r in content]
        legacy_result = {"content_rows": len(content), "method_correct": sum(m == r["method"] for m, r in zip(legacy, content)),
                         "no_feasible_mapping": sum(m is None for m in legacy),
                         "scope": "mapped E04 profile, not rendered quality"}
        report["evaluation"][label] = {"rows": len(selected), "families": len({group(r) for r in selected}),
            "excluded_related_to_training": len(pool) - len(selected), "review_status": sorted({r["review"] for r in selected}),
            "batch_prediction_seconds": elapsed, "model": metrics(selected, predictions, TARGETS),
            "rules": metrics(selected, rules, ("intent", "method", "visual_form", "capabilities")),
            "legacy_e04": legacy_result, "instruction_abstention": {
                "model": abstention([p["intent"] in ("instruction_only", "unknown") for p in predictions]),
                "rules": abstention([p["intent"] in ("instruction_only", "unknown") for p in rules])}}
    from .audit_v2 import PROBES
    probes = [p for p in PROBES if p[3]]
    model_caps = predict(models, [p[1] for p in probes])
    report["capability_probes"] = [{"id": p[0], "required": p[3], "model": m["capabilities"],
        "rules_requested": propose(p[1]).requested_capabilities,
        "model_missing": sorted(set(p[3]) - set(m["capabilities"]))}
        for p, m in zip(probes, model_caps)]
    # Peak process RSS is bytes on macOS and KiB on Linux; it includes imported libraries.
    import sys
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["peak_process_rss_bytes"] = rss if sys.platform == "darwin" else rss * 1024
    artifact = {"version": "2.0.0", "purpose": "offline_smoke_test", "models": models}
    report["parameter_sha256"] = parameter_fingerprint(models)
    if compare_report:
        previous = json.loads(Path(compare_report).read_text())
        if report["parameter_sha256"] != previous["parameter_sha256"]:
            raise ValueError("Refitted parameters differ from the supplied report")
        if "artifact_sha256" in previous:
            report["artifact_sha256"] = previous["artifact_sha256"]
        report["refit_parameters_match"] = True
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            joblib.dump(artifact, f)
        report["artifact_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", help="New local joblib path; never overwrite")
    parser.add_argument("--compare-report", help="Check fitted parameters against an earlier JSON report")
    parser.add_argument("--report", help="Write evaluation JSON (overwrites report only)")
    args = parser.parse_args()
    report = run(args.output, args.compare_report)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    else:
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
