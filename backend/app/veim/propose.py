"""Conservative, offline rule baseline. Proposals are never production instructions."""
import re
from .contracts import Blueprint, Objective, SceneRequirement, Span

# Anchor to a directive, rather than treating every occurrence of 'explain' as intent.
DIRECTIVE = re.compile(r"(?i)^\s*(?:(?:please\s+)?(?:explain|describe|teach|show|demonstrate|illustrate|compare|calculate|derive|create|generate|make|visualize|trace|draw|render|run|execute|simulate|animate|give|list|solve|find|write|differentiate|integrate)\b|(?:a|an)\s+(?:lesson|explanation|demonstration|tutorial)\s+(?:on|about|of)\b[^\n]*\bplease[.!]?\s*$)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def source_spans(text):
    """Partition at lines, preserving fenced code as one span even when long."""
    spans, offset, fence, code_start = [], 0, None, None
    for line in text.splitlines(keepends=True):
        end = offset + len(line)
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not line[marker.end():].strip():
                spans.append(Span(start=code_start, end=end, kind="code"))
                fence = None
        elif marker:
            fence, code_start = marker[1], offset
        else:
            # Split simple sentence boundaries so a request and its explanation
            # on the same line do not become one instruction.
            parts = [line] if HEADING.match(line) else re.split(r"(?<=[.!?])(?=\s+[A-Z])", line)
            cursor = offset
            for part in parts:
                stop = cursor + len(part)
                kind = ("heading" if HEADING.match(part) else "instruction" if DIRECTIVE.match(part)
                        else "unknown" if not part.strip() else "content")
                if spans and spans[-1].kind == kind and spans[-1].end == cursor:
                    spans[-1] = Span(start=spans[-1].start, end=stop, kind=kind)
                else:
                    spans.append(Span(start=cursor, end=stop, kind=kind))
                cursor = stop
        offset = end
    if fence:
        spans.append(Span(start=code_start, end=len(text), kind="unknown"))
    return spans


def intent_of(spans):
    kinds = {s.kind for s in spans}
    content = bool(kinds & {"content", "code"})
    instruction = "instruction" in kinds
    return "mixed" if content and instruction else "content" if content else "instruction_only" if instruction else "unknown"


def choose_method(text, kind):
    if kind == "code":
        return "code", ["code_analysis"]
    if re.search(r"(?i)\b(?:horizontal axis|vertical axis|x-axis|y-axis)\b", text):
        return "graph", ["graph_specification"]
    if re.search(r"(?i)\b(?:diagram|network)\b.*\b(?:nodes|links|edges)\b", text):
        return "diagram", ["diagram_specification"]
    if re.search(r"(?i)\b(?:compare|versus|whereas|unlike|difference between|differs from)\b", text):
        return "comparison", ["screen_content"]
    if re.search(r"(?i)\b(?:first|then|repeat|until|algorithm|iteration|step by step)\b", text):
        return "sequence", ["screen_content"]
    if re.search(r"\b\w\s*=\s*[^\n]+", text):
        return "formula", ["screen_content"]  # no calculation claimed
    if re.search(r"(?i)\b(?:for example|for instance|e\.g\.)", text):
        return "worked_example", ["screen_content"]
    return "definition", ["screen_content"]


def propose(text, available=("screen_content", "code_analysis"), instructions=""):
    from .quality import missing_example, opposing_claims
    if not text or len(text) > 1_000_000 or len(instructions) > 10_000:
        raise ValueError("Input exceeds the blueprint limits or is empty")
    spans = source_spans(text)
    intent = intent_of(spans)
    objectives, unresolved = [], []
    for s in spans:
        if s.kind not in ("content", "code") or not text[s.start:s.end].strip():
            continue
        fragment = text[s.start:s.end]
        method, caps = choose_method(fragment, s.kind)
        visual = method if method in ("sequence", "comparison", "formula", "code", "diagram", "graph") else "text"
        # Long passages and code retain their source range rather than truncating.
        outcome = (f"Explain: {fragment.strip()}" if s.kind == "content" and len(fragment.strip()) <= 220
                   else f"Explain source passage {s.start}:{s.end}")
        example = fragment.strip() if method == "worked_example" and len(fragment.strip()) <= 240 else None
        objectives.append(Objective(id=f"obj_{len(objectives)}", outcome=outcome,
            evidence=[s], method=method, visualization=visual, worked_example=example, required_capabilities=caps))
        missing = set(caps) - set(available)
        if missing:
            unresolved.append("Unavailable capabilities: " + ", ".join(sorted(missing)))
    if any(s.kind == "unknown" and text[s.start:s.end].strip() for s in spans):
        unresolved.append("Unclosed code fence or unknown source requires review.")
    directives = "\n".join([instructions, *(text[s.start:s.end] for s in spans if s.kind == "instruction")]).strip()
    requested = []
    if re.search(r"(?i)\b(?:trace|simulate|execute|run)\b.*\b(?:code|program|algorithm|execution)\b", directives):
        requested.append("code_trace")
    if re.search(r"(?i)\b(?:animate|animation)\b", directives):
        requested.append("animation_specification")
    if re.search(r"(?i)\b(?:calculate|compute|differentiate|integrate)\b", directives):
        requested.append("math_calculation")
    if re.search(r"(?i)\b(?:draw|render)\b.*\bdiagram\b", directives):
        requested.append("diagram_specification")
    if re.search(r"(?i)\b(?:draw|render)\b.*\bgraph\b", directives):
        requested.append("graph_specification")
    missing = set(requested) - set(available)
    if missing:
        unresolved.append("Unavailable capabilities: " + ", ".join(sorted(missing)))
    if missing_example(text, spans, instructions):
        unresolved.append("A worked example needs source evidence or an independently checked example.")
    if opposing_claims(text, spans):
        unresolved.append("Directly opposing source claims need review.")
    if intent in ("instruction_only", "unknown") or not objectives:
        return Blueprint(source=text, instructions=instructions, intent=intent, spans=spans, status="needs_content",
                         requested_capabilities=requested,
                         unresolved=[*unresolved, "Supply educational content or a reviewed reference."])
    if directives:
        unresolved.append("Interpret requested teaching outcomes before execution.")
    # Generic sequence labels do not establish an execution trace.
    if any(o.method == "sequence" for o in objectives):
        unresolved.append("Verify step states and required visualization with a domain adapter.")
    status = "needs_capability" if any(x.startswith("Unavailable") for x in unresolved) else (
        "needs_review" if unresolved else "proposed")
    scenes = [SceneRequirement(objective_ids=[o.id], visual=o.visualization,
                               state_evidence_required=o.method == "sequence") for o in objectives]
    return Blueprint(source=text, instructions=instructions, intent=intent, spans=spans, objectives=objectives,
                     requested_capabilities=requested, scene_requirements=scenes, unresolved=unresolved, status=status)
