"""Local knowledge organization and evidence. Never executes supplied code."""
import importlib
import ast
import re

from ..contracts.common import Source, SourceReference
from ..decision.models import DecisionInput, FeatureEvidence, Instructions, Part, Structure
from ..decision.prepared import DiagramInput, MathInput
from ..engines.technical import LANGUAGES
from ..engines.technical import DigitalAdapter
from .models import Annotation, Finding
from .parsing import SUPPORTED_CODE, closed_fence, code_body, title
from .gate_lesson import instructions_supported
import hashlib


def key(prefix, block):
    digest = hashlib.sha256(f"{block.source_id}:{block.start}:{block.end}".encode()).hexdigest()[:16]
    # Stable lexical ordering also preserves source order for planner tie breaks.
    return f"{prefix}_p{block.start:07d}_{digest}"


def syntax_check(language, code):
    """Tree-sitter syntax only, using the same allowlist as E08."""
    if language not in SUPPORTED_CODE or not code or len(code.encode()) > 100_000:
        return "unsupported"
    try:
        from tree_sitter import Language, Parser
        module, entry = LANGUAGES[language]
        parser = Parser(Language(getattr(importlib.import_module(module), entry)()))
        return "invalid" if parser.parse(code.encode()).root_node.has_error else "parsed"
    except (ImportError, ValueError, TypeError):
        return "unavailable"


def polynomial(text):
    """Translate only bounded x/y polynomial syntax to the existing E11 input type."""
    if len(text) > 1000:
        return None
    def visit(node, depth=0):
        if depth > 8:
            raise ValueError()
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return ["int", node.value]
        if isinstance(node, ast.Name) and node.id in ("x", "y"):
            return ["symbol", node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            child = visit(node.operand, depth + 1)
            return ["int", -child[1]] if child[0] == "int" else ["mul", ["int", -1], child]
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left, depth + 1), visit(node.right, depth + 1)
            if isinstance(node.op, (ast.Add, ast.Mult)):
                return ["add" if isinstance(node.op, ast.Add) else "mul", left, right]
            if isinstance(node.op, ast.Sub):
                return ["add", left, ["int", -right[1]] if right[0] == "int" else ["mul", ["int", -1], right]]
            if isinstance(node.op, ast.Pow) and right[0] == "int":
                return ["pow", left, right[1]]
        raise ValueError()
    try:
        return MathInput(expression=text, tree=visit(ast.parse(text.replace("^", "**"), mode="eval").body))
    except (ValueError, SyntaxError, RecursionError):
        return None


def organize(data, primary, selected, allow_continuations=False, lesson=None):
    sources = [Source(source_id="src_primary", kind="primary", label="Primary explanation", job_id=data.job_id)]
    sources += [Source(source_id=s.source_id, kind="code" if s.kind == "code" else "document",
                       label=s.label, job_id=data.job_id) for s in data.supporting]
    instructions = Instructions()
    if data.instructions.strip():
        sources.append(Source(source_id="src_instructions", kind="instructions", label="User instructions", job_id=data.job_id))
        refs = [SourceReference(source_id="src_instructions")]
        instructions = Instructions(sources=refs, uninterpreted=[] if instructions_supported(data.instructions, lesson) else refs)
    concepts, structures, findings, notes, math_operations = [], [], [], [], {}
    names = {}
    labels = {key("con", b): title(b) for b in primary}
    for block in primary:
        names.setdefault(title(block).casefold(), []).append(key("con", block))
    for block in primary:
        cid, oid = key("con", block), key("obj", block)
        ref = block.reference()
        label = title(block)
        provenance = {"origin": "user_provided", "sources": [ref.model_dump()]}
        explicit = [m.group(1).strip() for m in re.finditer(
            r"(?im)^\s*(?:[-*]\s*)?(?:learning\s+)?objective\s*:\s*([^\n]+)", block.text)]
        objective_texts = ([lesson.objectives[block.start]] if lesson and block.start in lesson.objectives
                           else explicit or ["Explain " + label])
        objectives = [oid if i == 0 else oid + "_" + str(i) for i in range(len(objective_texts))]
        concept = dict(contract_version="1.0.0", concept_id=cid, title=label,
                       description=block.text, importance="core", source_references=[ref],
                       coverage={"required": True, "minimum_objectives": len(objectives)},
                       learning_objectives=[{"objective_id": o, "description": t,
                                             "target_concept_ids": [cid]} for o, t in zip(objectives, objective_texts)])
        features = []
        parts = [Part(text=block.text, objective_ids=objectives, sources=[ref])]
        ready, required, math_input, diagram = [], [], None, None
        def feature(name):
            features.append(FeatureEvidence(feature=name, evidence="Source block at offset " + str(block.start)))
        def finding(category, detail):
            findings.append(Finding(concept_id=cid, category=category, detail=detail, sources=[ref]))
        feature("description")
        if block.kind == "definition":
            feature("definition")
            concept["definitions"] = [{"term": label, "text": block.text, "provenance": provenance}]
        elif block.kind == "example":
            feature("illustration")
            concept["examples"] = [{"description": block.text, "provenance": provenance}]
        elif block.kind == "calculation":
            feature("math")
            match = re.search(r"(?im)^\s*(calculation|equation|derivation|simplify|differentiate|integrate)\s*:\s*([^\n]+)", block.text)
            expression = match.group(2).strip() if match else block.text.strip()
            math_input = polynomial(expression)
            if match and match.group(1).lower() in ("simplify", "differentiate", "integrate") and not math_input:
                finding("missing_context", "Requested operation is outside the bounded polynomial parser.")
            if math_input:
                if match and match.group(1).lower() in ("simplify", "differentiate", "integrate"):
                    ready.append("polynomial_math")
                    math_operations[cid] = match.group(1).lower()
                    required.append("polynomial_math")
            else:
                expression = block.text
            concept["mathematics"] = [{"expression_id": "expression", "notation": "latex" if "$$" in block.text or "\\[" in block.text else "text",
                                       "expression": expression, "source": ref}]
            if expression != block.text:
                parts.append(Part(text=expression, objective_ids=objectives, sources=[ref]))
        elif block.kind == "code":
            feature("code")
            if not closed_fence(block):
                finding("ambiguity", "Code fence is incomplete or split; review the original source.")
            body = code_body(block)
            if body:
                concept["programming"] = [{"language": block.language or "unknown", "text": body,
                                            "source": ref, "purpose": "Explain supplied code"}]
                parts.append(Part(text=body, objective_ids=objectives, sources=[ref]))
            result = syntax_check(block.language, body)
            if result == "parsed":
                required.append("code_analysis")
                notes.append(Annotation(concept_id=cid, responsibility="E08", text="Syntax parsed locally; runtime behavior is unverified.",
                                        sources=[ref], provenance="deterministic", verification="structural_only"))
            else:
                finding("syntax", "Code syntax not verified: " + result)
        if re.search(r"(?i)\b(TODO|unknown|not specified|unclear)\b", block.text):
            finding("missing_context", "Source explicitly indicates missing or unclear context.")
        gate = re.search(r"(?i)\b(AND|OR|NAND|NOR|XOR|XNOR|NOT)\s+gate\b", block.text)
        if gate:
            name = gate.group(1).lower()
            table = DigitalAdapter().truth_table(name)
            notes.append(Annotation(concept_id=cid, responsibility="E10", text=f"Ideal {name} gate truth table: {table}; no physical timing modeled.",
                                    sources=[ref], provenance="deterministic", verification="structural_only"))
        if block.continued and (not allow_continuations or block.kind == "code"):
            finding("ambiguity", "A long block was split; interpret its continuation with the preceding source.")
        for support in selected.get(block.start, []):
            parts.append(Part(text=support.text, objective_ids=objectives, sources=[support.reference()]))
        deps = []
        for match in re.finditer(r"(?im)^\s*(?:requires|prerequisite)\s*:\s*([^\n]+)", block.text):
            name = match.group(1).strip().casefold()
            targets = names.get(name, [])
            if len(targets) == 1 and targets[0] != cid:
                deps.append(targets[0])
            else:
                finding("dependency", "Prerequisite is missing or ambiguous: " + match.group(1).strip())
        concept["prerequisites"] = sorted(set(deps))
        if re.search(r"(?im)^\s*mind map\s*:", block.text):
            if len(concept["prerequisites"]) == 1:
                parent = concept["prerequisites"][0]
                diagram = DiagramInput(nodes={parent: labels[parent], cid: label}, edges=[(parent, cid, "prerequisite")])
                ready.append("mind_map")
                required.append("mind_map")
            else:
                finding("dependency", "A requested mind map needs an explicit rooted relationship tree.")
        if block.kind not in ("code", "calculation"):
            notes.append(Annotation(concept_id=cid, responsibility="E17", text=block.text.strip(),
                                    sources=[ref], provenance="source", verification="unverified"))
        concepts.append(concept)
        structures.append(Structure(concept_id=cid, features=features, parts=parts, ready_operations=ready,
                                    required_operations=required, math_input=math_input, diagram=diagram))
    # Detect only explicit, directly opposing simple statements; absence is not verification.
    claims = {}
    for block in primary:
        for m in re.finditer(r"(?im)^\s*([\w -]{1,80})\s+is\s+(not\s+)?([\w -]{1,80})[.!]?\s*$", block.text):
            claim = (m.group(1).strip().casefold(), m.group(3).strip().casefold())
            negative = bool(m.group(2))
            if (claim, not negative) in claims:
                other = claims[(claim, not negative)]
                for b in (other, block):
                    findings.append(Finding(concept_id=key("con", b), category="possible_contradiction",
                        detail="Opposing source statements need review.", sources=[other.reference(), block.reference()]))
            claims[(claim, negative)] = block
    # Unresolved findings remain visible to the Decision Engine and block execution.
    by_id = {s.concept_id: s for s in structures}
    for f in findings:
        by_id[f.concept_id].unsupported_characteristics.append(f.detail)
    for c in concepts:
        if c["prerequisites"]:
            notes.append(Annotation(concept_id=c["concept_id"], responsibility="E13",
                text="Explicit prerequisites: " + ", ".join(c["prerequisites"]), sources=c["source_references"],
                provenance="deterministic", verification="structural_only"))
    return DecisionInput(job_id=data.job_id, concepts=concepts, structures=structures, sources=sources,
                         instructions=instructions), findings, notes, math_operations
