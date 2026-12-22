"""Experimental boundary adapters; never registered with the production executor."""
from ..engines.technical import LANGUAGES
from .trace import Trace, replay, correct_comparison


def analyze_source(trace):
    """E08 parser vocabulary, bounded syntax evidence only; no execution."""
    import importlib
    from tree_sitter import Language, Parser

    trace = Trace.model_validate(trace)
    module, entry = LANGUAGES["python"]
    parser = Parser(Language(getattr(importlib.import_module(module), entry)()))
    tree = parser.parse("\n".join(trace.source_lines).encode())
    return {"engine": "E08", "syntax_errors": tree.root_node.has_error,
            "scope": "syntax only; trace semantics checked separately"}


def trace_evidence(trace):
    """E09 experimental declarative replay; no source evaluation."""
    trace = Trace.model_validate(trace)
    return {"engine": "E09", "states": replay(trace), "execution": "declarative_only"}


def correction_evidence(raw, index):
    """E22 output requires a subsequent decoded-frame check by E21."""
    trace, evidence = correct_comparison(raw, index)
    return trace, {"engine": "E22", **evidence}
