from .models import Classification, Structure
from ..contracts.concepts import ConceptSpec


def classify(concept: ConceptSpec, structure: Structure) -> Classification:
    found = {}

    def add(feature, evidence):
        found.setdefault(feature, []).append(evidence)

    if concept.description.strip() or concept.explanatory_content:
        add("description", "Concept description or explanatory content")
    if concept.definitions:
        add("definition", "Structured definitions")
    if concept.programming:
        add("code", "Structured programming content")
    if concept.mathematics:
        add("math", "Structured mathematical content")
    if concept.structured_data:
        add("data", "Structured data tables")
    if concept.prerequisites or concept.dependencies:
        add("interconnection", "Explicit prerequisite or dependency references")
    if concept.related_concepts:
        add("interconnection", "Explicit related concept references")
    if structure.source_asset_ids:
        add("illustration", "Supplied source asset references")
    if structure.diagram and structure.diagram.edges:
        add("interconnection", "Explicit diagram edges")
    if structure.graph:
        add("data", "Bounded graph points")
    if structure.motion_states:
        add("temporal", "Explicit ordered motion states")
    if structure.logic:
        add("state", "Bounded ideal logic inputs")
    for item in structure.features:
        add(item.feature, "Supplied evidence: " + item.evidence)
    ambiguity = []
    missing = ["Unsupported characteristic: " + x for x in structure.unsupported_characteristics]
    for feature, present in (("code", bool(concept.programming)), ("math", bool(concept.mathematics)),
                             ("data", bool(concept.structured_data))):
        if feature in found and not present:
            missing.append("Structured " + feature + " content is missing.")
    if not structure.features and not (concept.definitions or concept.programming or concept.mathematics
                                       or concept.structured_data or concept.dependencies or concept.prerequisites):
        ambiguity.append("Only descriptive evidence is available; process and relationship semantics are unknown.")
    return Classification(concept_id=concept.concept_id, features=found,
                          rationale="Features follow structured fields and explicitly supplied evidence.",
                          ambiguities=ambiguity, unresolved_requirements=missing)
