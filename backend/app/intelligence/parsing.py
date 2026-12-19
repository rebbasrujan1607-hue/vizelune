"""Lossless, bounded structural parsing. This is not a semantic truth checker."""
import re

from .models import Block, IntelligenceInput

FENCE = re.compile(r"^\s*(`{3,}|~{3,})([^\n]*)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
LANGUAGES = {"py": "python", "js": "javascript", "c++": "cpp", "c#": "csharp"}
SUPPORTED_CODE = {"python", "java", "c", "cpp"}


class ParseLimit(ValueError):
    pass


def classify(text, fenced, language):
    s = text.lstrip()
    if fenced:
        return "code", language
    if HEADING.match(s):
        return "heading", None
    if re.match(r"(?i)(definition|define|meaning)\s*[:—-]", s):
        return "definition", None
    if re.match(r"(?i)(example|for example|e\.g\.)\s*[:,—-]?", s):
        return "example", None
    if s.startswith(("$$", "\\[")) or re.match(r"(?i)(calculation|equation|derivation|simplify|differentiate|integrate)\s*:", s):
        return "calculation", None
    return "explanation", None


def blocks(text, source_id, max_chars=3500):
    """Partition every code point, including whitespace; offsets are Python code points."""
    spans, start, pos, fence, language = [], 0, 0, None, None
    for line in text.splitlines(keepends=True):
        if len(spans) > 1000:
            raise ParseLimit("Source exceeds the structural block limit")
        match = FENCE.match(line)
        if fence:
            if match and match.group(1).startswith(fence) and not match.group(2).strip():
                end = pos + len(line)
                spans.append((start, end, True, language))
                start, fence, language = end, None, None
        elif match:
            if start < pos:
                spans.append((start, pos, False, None))
            start, fence = pos, match.group(1)
            lang = match.group(2).strip().split()
            language = LANGUAGES.get(lang[0].lower(), lang[0].lower()) if lang and len(lang[0]) <= 32 else "unknown"
        elif not line.strip() or HEADING.match(line):
            if start < pos:
                spans.append((start, pos, False, None))
                start = pos
            if HEADING.match(line):
                spans.append((pos, pos + len(line), False, None))
                start = pos + len(line)
        pos += len(line)
    if start < len(text):
        spans.append((start, len(text), bool(fence), language))
    # Attach whitespace-only spans to a neighbor; never discard source characters.
    merged = []
    for a, b, code, lang in spans:
        if not text[a:b].strip() and merged:
            old = merged[-1]
            merged[-1] = (old[0], b, old[2], old[3])
        elif not text[a:b].strip():
            merged.append((a, b, False, None))
        else:
            if merged and not text[merged[-1][0]:merged[-1][1]].strip():
                a = merged.pop()[0]
            merged.append((a, b, code, lang))
    result = []
    for a, b, code, lang in merged:
        kind, lang = classify(text[a:b], code, lang)
        offset = a
        while offset < b:
            if len(result) >= 1000:
                raise ParseLimit("Source exceeds the structural block limit")
            end = min(b, offset + max_chars)
            if end < b and not code:
                boundary = text.rfind(" ", offset + max_chars // 2, end)
                if boundary > offset:
                    end = boundary + 1
            result.append(Block(source_id=source_id, start=offset, end=end, text=text[offset:end],
                                kind=kind, language=lang, continued=offset != a))
            offset = end
    joined = []
    for block in result:
        if (joined and joined[-1].kind == "heading" and block.kind != "heading"
                and len(joined[-1].text) + len(block.text) <= max_chars):
            head = joined.pop()
            block = block.model_copy(update={"start": head.start, "text": head.text + block.text})
        joined.append(block)
    return joined


def parse_input(data: IntelligenceInput, max_chars=3500):
    primary = blocks(data.explanation, "src_primary", max_chars)
    if len(primary) > 200:
        raise ParseLimit("Primary explanation exceeds the 200 concept planning limit")
    starts = {b.start for b in primary}
    selected, problems = {}, []
    for source in data.supporting:
        if not set(source.primary_starts) <= starts:
            problems.append("Unknown primary block in supporting source " + source.source_id)
        if not source.primary_starts:
            continue
        if source.kind == "unavailable" or not source.text.strip():
            problems.append("Supporting source unavailable: " + source.source_id)
            continue
        for block in blocks(source.text, source.source_id):
            for start in source.primary_starts:
                if start in starts:
                    selected.setdefault(start, []).append(block)
                    if sum(map(len, selected.values())) > 1000:
                        raise ParseLimit("Selected supporting mappings exceed the planning limit")
    return primary, selected, problems


def title(block):
    line = block.text.strip().splitlines()[0] if block.text.strip() else ""
    line = re.sub(r"^\s*#{1,6}\s+", "", line)
    if block.kind == "code":
        line = f"{block.language or 'unknown'} code at offset {block.start}"
    line = " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", line).split())
    return (line[:75].strip() or f"Content at offset {block.start}")


def code_body(block):
    lines = block.text.splitlines(keepends=True)
    while lines and not FENCE.match(lines[0]):
        lines = lines[1:]
    if lines and FENCE.match(lines[0]):
        lines = lines[1:]
    for i, line in enumerate(lines):
        if FENCE.match(line):
            return "".join(lines[:i])
    return "".join(lines)


def closed_fence(block):
    fences = [m for line in block.text.splitlines() if (m := FENCE.match(line))]
    return (len(fences) >= 2 and fences[-1].group(1).startswith(fences[0].group(1))
            and not fences[-1].group(2).strip())
