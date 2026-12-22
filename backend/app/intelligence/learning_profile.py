"""Evidence based E04/E06 teaching profiles; domain adapters remain separate.

These are structural inferences, not a certification of subject or truth.
"""
from typing import Literal
import re

from pydantic import Field

from ..contracts.common import Model

Method = Literal["statement", "sequence", "comparison", "relationship", "logic", "formula", "code", "graph"]


class LearningProfile(Model):
    concept_id: str
    subject: str
    topic: str
    objectives: list[str]
    prerequisites: list[str]
    relationships: list[str]
    complexity: str
    depth: str
    methods: list[Method]
    applications: list[str]
    evidence: list[str]
    teaching_goals: list[str]
    learner_assumptions: list[str]
    verification: Literal["structural_only"] = "structural_only"


def profile(concept, structure, decision) -> LearningProfile:
    """Prefer structured evidence; lexical cues select presentation, never facts."""
    features = set(decision.classification.features)
    text = concept.description
    evidence = sorted(features)
    if structure.logic or re.search(r"(?i)\b(?:xor|xnor|nand|nor|and|or|not) gate\b", text):
        subject, first = "digital logic", "logic"
    elif concept.programming:
        subject, first = "programming", "code"
    elif concept.mathematics:
        subject, first = "mathematics", "formula"
    elif structure.graph:
        subject, first = "quantitative data", "graph"
    else:
        # Explicit subject labels take precedence; broad vocabulary only supplies
        # a tentative domain hint and never determines a visual state.
        explicit = re.search(r"(?im)^\s*(?:subject|domain)\s*:\s*([\w ,/-]{2,60})", text)
        vocab = {
            "biology": ("cell", "organism", "protein", "photosynthesis", "gene"),
            "physics": ("force", "velocity", "acceleration", "energy", "momentum"),
            "chemistry": ("molecule", "reaction", "atom", "chemical", "bond"),
            "economics": ("market", "supply", "demand", "inflation", "price"),
            "computer science": ("algorithm", "array", "stack", "queue", "recursion"),
        }
        words = set(re.findall(r"\w+", text.casefold()))
        scores = sorted(((len(words.intersection(terms)), name) for name, terms in vocab.items()), reverse=True)
        subject = (explicit[1].strip() if explicit else scores[0][1]
                   if scores[0][0] >= 2 and scores[0][0] > scores[1][0] else "unspecified")
        first = "statement"
    methods = [first]
    comparison = re.search(r"(?i)\b(?:compared with|whereas|versus|unlike)\b", text)
    sequence = re.search(r"(?is)\bfirst\b.+?\b(?:then|next|finally)\b|(?m:^\s*1[.)]\s+.+\n\s*2[.)]\s+)", text)
    if "comparison" in features or comparison:
        methods.append("comparison")
    if features & {"procedure", "sequence", "temporal"} or sequence:
        methods.append("sequence")
    if concept.prerequisites or concept.dependencies or (structure.diagram and structure.diagram.edges):
        methods.append("relationship")
    applications = [e.description for e in concept.examples]
    if not applications:
        applications = re.findall(r"(?i)\b(?:for example|for instance|in practice)[:,]?\s+[^.!?\n]+[.!?]?", text)
    if comparison:
        evidence.append("source comparison cue")
    if sequence:
        evidence.append("source sequence cue")
    goals = ["Explain the source concept"]
    if "definition" in features:
        goals.append("Identify the defining properties")
    if "comparison" in methods:
        goals.append("Compare the source described alternatives")
    if "sequence" in methods:
        goals.append("Follow the source described steps")
    if "relationship" in methods:
        goals.append("Explain the explicit dependencies")
    if applications:
        goals.append("Connect the concept to its supplied example")
    assumptions = re.findall(r"(?im)^\s*(?:learner knows|assumes|prerequisite knowledge)\s*:\s*([^\n]+)", text)
    return LearningProfile(concept_id=concept.concept_id, subject=subject, topic=concept.title,
        objectives=[o.objective_id for o in concept.learning_objectives],
        prerequisites=sorted(set(concept.prerequisites + concept.dependencies)),
        relationships=sorted(set(concept.related_concepts + concept.dependencies + concept.prerequisites)),
        complexity=decision.complexity.level, depth=decision.complexity.depth,
        methods=list(dict.fromkeys(methods)), applications=applications, evidence=evidence,
        teaching_goals=goals, learner_assumptions=assumptions)
