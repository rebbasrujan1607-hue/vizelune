"""Capability inventory boundary: a registered engine is not a prepared task."""
from typing import Literal
from .contracts import Capability
from ..contracts.common import Model

# These restrictions are intentionally narrower than registry availability.
REQUIREMENTS = {
    "screen_content": ("E16", "Validated source-linked display text"),
    "code_analysis": ("E08", "Supported language and valid syntax tree; no execution"),
    "code_trace": ("E09", "Only the trusted built-in trace fixture, never arbitrary code"),
    "math_calculation": ("E11", "Bounded canonical expression and matching expression tree"),
    "simulation_specification": ("E10", "Supported ideal gate or counter with explicit states"),
    "animation_specification": ("E12", "Trusted declarative objects and timed states"),
    "diagram_specification": ("E14", "Explicit bounded nodes and edges"),
    "graph_specification": ("E14", "Explicit bounded numeric points, axes and units"),
}


class CapabilityEvidence(Model):
    capability: Capability
    engine: str
    state: Literal["prepared", "needs_input", "unavailable"]
    requirement: str


def assess_capabilities(needed, snapshot, prepared=()):
    """Caller supplies independently validated prepared capabilities, never model claims."""
    results = []
    for cap in sorted(set(needed)):
        engine, requirement = REQUIREMENTS[cap]
        reg = snapshot.entries.get(cap)
        state = ("unavailable" if not reg or not reg.available or reg.engine_id != engine else
                 "prepared" if cap in prepared else "needs_input")
        results.append(CapabilityEvidence(capability=cap, engine=engine, state=state, requirement=requirement))
    return results
