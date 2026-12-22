"""Source-only retrieval for a single blueprint; no network or cross-job index."""
import re
from .contracts import Span


def retrieve(blueprint, query, limit=5):
    if not 1 <= limit <= 20:
        raise ValueError("Retrieval limit must be between 1 and 20")
    terms = set(re.findall(r"\w+", query.casefold()))
    ranked = []
    for span in blueprint.spans:
        if span.kind not in ("content", "code"):
            continue
        words = set(re.findall(r"\w+", blueprint.source[span.start:span.end].casefold()))
        score = len(terms & words)
        if score:
            ranked.append((-score, span.start, span))
    return [Span.model_validate(s) for _, _, s in sorted(ranked)[:limit]]
