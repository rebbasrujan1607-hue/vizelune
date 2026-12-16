"""Match exact experimental operations against a supplied environment snapshot."""
from ..contracts.engines import BINDINGS
from ..engines.technical import TRACE_FIXTURE
from .models import CapabilityMatch


def match(operation, concept, structure, available, policy, language=None, available_capabilities=None):
    spec = policy.operations[operation]
    capability = spec.capability
    engine = BINDINGS[capability][0] if capability else None
    output = BINDINGS[capability][2] if capability else "none"
    maturity = spec.maturity
    limits = list(spec.limits)
    if capability and available_capabilities is not None and capability not in available_capabilities:
        maturity = "unavailable"
        limits.append("Capability unavailable in supplied runtime snapshot")
    missing = sorted(set(spec.dependencies) - available)
    if missing and maturity in ("verified", "partial"):
        maturity = "unavailable"
        limits.append("Missing dependencies: " + ", ".join(missing))
    if operation == "local_narration" and language not in ("en", "en-US"):
        maturity = "unavailable"
        limits.append("The verified local voice requires an explicit English language tag")
    if operation == "estimated_subtitles" and not language:
        maturity = "unavailable"
        limits.append("A language tag is required for subtitles")
    languages = {"screen_code": {"python", "javascript", "java", "c", "cpp"},
                 "code_analysis": {"python", "java", "c", "cpp"}}
    if operation in languages and not any(c.language in languages[operation] and c.text is not None
                                         for c in concept.programming):
        maturity = "unavailable"
        limits.append("Supported inline code is missing")
    if operation in languages and not any(
        c.language in languages[operation] and c.text is not None
        and (len(c.text) <= 12000 if operation == "screen_code" else len(c.text.encode()) <= 100000)
        for c in concept.programming
    ):
        maturity = "unavailable"
        limits.append("Inline code exceeds the experimental input limit")
    prose = " ".join([concept.description, *(p.text for p in structure.parts),
                      *(d.text for d in concept.definitions), *(b.text for b in concept.explanatory_content),
                      *(e.description for e in concept.examples), *(m.expression for m in concept.mathematics),
                      *(c.text for c in concept.programming if c.text)])
    if operation == "local_narration" and len(prose) > 2000:
        maturity = "unavailable"
        limits.append("Local voice supports short text only")
    if operation == "estimated_subtitles" and (len(prose) > 10000 or any(len(w) > 42 for w in prose.split())):
        maturity = "unavailable"
        limits.append("Text exceeds experimental subtitle limits")
    if operation == "trusted_trace" and not (
        structure.trusted_fixture and any(c.language == "python" and c.text == TRACE_FIXTURE
                                          for c in concept.programming)
    ):
        maturity = "unsupported"
        limits.append("Only the exact built-in trusted fixture may be traced")
    if operation == "screen_formula" and not concept.mathematics:
        maturity = "unavailable"
        limits.append("Structured formula is missing")
    if operation == "screen_formula" and any(len(m.expression) > 1000 for m in concept.mathematics):
        maturity = "unavailable"
        limits.append("Formula exceeds screen input limit")
    explicit = {"digital_logic", "polynomial_math", "numeric_graph", "diagram", "animation",
                "mind_map", "source_image", "pdf_text"}
    if operation in explicit and operation not in structure.ready_operations:
        maturity = "unavailable"
        limits.append("Required structured input has not been declared ready")
    if operation == "numeric_graph" and not (concept.structured_data or concept.mathematics):
        maturity = "unavailable"
        limits.append("Numeric data or a mathematical expression is missing")
    if operation == "polynomial_math" and not concept.mathematics:
        maturity = "unavailable"
        limits.append("Structured mathematics is missing")
    if operation == "polynomial_math" and not (
        structure.math_input and any(m.notation == "text" and m.expression == structure.math_input.expression
                                     for m in concept.mathematics)
    ):
        maturity = "unavailable"
        limits.append("A bounded polynomial tree and matching canonical expression are required")
    if operation == "digital_logic" and not structure.logic:
        maturity = "unavailable"
        limits.append("An ideal gate and bounded counter parameters are required")
    if operation in ("diagram", "mind_map") and not structure.diagram:
        maturity = "unavailable"
        limits.append("Explicit diagram nodes and edges are required")
    if operation == "mind_map" and structure.diagram and not structure.diagram.is_tree():
        maturity = "unsupported"
        limits.append("Mind maps require a rooted tree")
    if operation == "numeric_graph" and not structure.graph:
        maturity = "unavailable"
        limits.append("Bounded numeric points are required")
    if operation == "animation" and len(structure.motion_states) < 2:
        maturity = "unavailable"
        limits.append("Explicit motion states are required")
    if operation == "pdf_text" and structure.document_format != "pdf":
        maturity = "unavailable"
        limits.append("A PDF text-layer input is required")
    if operation == "source_image" and not structure.source_asset_ids:
        maturity = "unavailable"
        limits.append("Source image reference is missing")
    return CapabilityMatch(operation=operation, engine_id=engine, capability=capability,
                           maturity=maturity, input_kind=spec.input, output_kind=output,
                           dependencies=spec.dependencies, limitations=limits,
                           usable=maturity in ("verified", "partial"))
