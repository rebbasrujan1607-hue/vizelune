"""Conservative research guard for explicit requests; no knowledge retrieval."""
import re

from .propose import source_spans, intent_of


def review_intent(source):
    """Return a routing suggestion, never authorization to execute or teach."""
    text = source.strip()
    if not text:
        return "missing_information"
    if re.search(r"(?i)^\s*(?:run|execute)\b.*\b(?:code|script|program|command)\b", text):
        return "unsupported_execution"
    spans = source_spans(source)
    has_code = any(s.kind == "code" for s in spans)
    if re.search(r"(?i)^\s*trace\b.*\b(?:code|program)\b", text) and not has_code:
        return "missing_information"
    if re.search(r"(?i)^\s*(?:calculate|compute)\b", text) and not re.search(r"\d", text):
        return "missing_information"
    intent = intent_of(spans)
    return {"content": "source_content", "mixed": "mixed", "instruction_only": "knowledge_request"}.get(
        intent, "missing_information")


def check_intent(source, predicted):
    suggestion = review_intent(source)
    return {"suggestion": suggestion, "state": "partial" if suggestion == predicted else "review",
            "scope": "explicit lexical cues only; no factual or execution authorization"}
