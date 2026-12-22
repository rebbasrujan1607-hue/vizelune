"""Optional local training scaffold. Requires separately reviewed data and scikit-learn.

This command never downloads models and never accesses production submissions.
"""
import argparse
from pathlib import Path
from .evaluate import load_examples


def train(path, output):
    examples = load_examples(path)
    if any(e.review != "expert_reviewed" for e in examples):
        raise ValueError("Training requires independently expert-reviewed examples")
    groups = {s: {e.family for e in examples if e.split == s} for s in ("train", "validation", "test")}
    if len(groups["train"]) < 5 or not groups["validation"] or not groups["test"]:
        raise ValueError("At least five training families and separate validation/test families are required")
    try:
        from sklearn.pipeline import make_pipeline
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        import joblib
    except ImportError:
        raise ValueError("Install an approved local scikit-learn environment before training") from None
    # Intent and method are separate targets; no test examples are used for fitting.
    training = [e for e in examples if e.split == "train"]
    models = {}
    for target in ("intent", "method"):
        subset = [e for e in training if getattr(e, target) is not None]
        labels = [getattr(e, target) for e in subset]
        if len(set(labels)) < 2:
            raise ValueError("Insufficient training classes for " + target)
        model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=1),
                              LogisticRegression(max_iter=1000, random_state=42))
        model.fit([e.source for e in subset], labels)
        models[target] = model
    scores = {}
    for split in ("validation", "test"):
        scores[split] = {}
        for target, model in models.items():
            subset = [e for e in examples if e.split == split and getattr(e, target) is not None]
            if not subset:
                raise ValueError("Missing evaluation examples for " + target)
            predictions = model.predict([e.source for e in subset])
            scores[split][target] = {"correct": sum(p == getattr(e, target) for p, e in zip(predictions, subset)),
                                     "total": len(subset)}
    output = Path(output)
    # New output only; do not overwrite an existing artifact.
    with output.open("xb") as f:
        joblib.dump({"version": "1.0.0", "models": models, "scores": scores}, f)
    return scores


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        print(train(args.dataset, args.output))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
