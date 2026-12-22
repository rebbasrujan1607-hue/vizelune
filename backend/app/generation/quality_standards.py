"""Cross subject quality evidence. A pass is never a subjective quality score."""
from typing import Literal

from pydantic import Field

from ..contracts.common import Model


class QualityCheck(Model):
    criterion: str
    state: Literal["passed", "partial", "unverified", "failed", "not_applicable"]
    evidence: list[str] = Field(default_factory=list)


CRITERIA = (
    "conceptual_accuracy", "educational_clarity", "content_completeness",
    "visual_hierarchy", "graphics_quality", "animation_relevance", "text_readability",
    "spatial_composition", "object_overlap", "scene_continuity", "narration_quality",
    "audiovisual_synchronization", "practical_relevance",
)


def assess_scene(board, source_texts, *, layout=None, timing=None, domain_checks=()):
    """Report only what the executed manifest and deterministic checks establish."""
    result = {name: QualityCheck(criterion=name, state="unverified") for name in CRITERIA}

    def record(name, state, *evidence):
        result[name] = QualityCheck(criterion=name, state=state, evidence=list(evidence))

    if board:
        ids = set(board.concept_ids)
        source_ids = set(source_texts)
        record("content_completeness", "partial" if ids == source_ids else "failed",
               "Scene references compared with source concepts; semantic coverage requires review.")
        if layout is not None:
            record("text_readability", "partial" if not layout else "failed",
                   "Sampled text bounds and overlaps; perceptual readability requires review.")
            record("object_overlap", "partial" if not layout else "failed",
                   "Text overlap sampled; graphical overlap is not fully checked.")
            record("spatial_composition", "partial" if not layout else "failed",
                   "Sampled text bounds; aesthetic composition requires review.")
        if timing:
            record("audiovisual_synchronization", "partial",
                   "Segment timing and caption intervals available; no word alignment verified.")
        if domain_checks:
            record("conceptual_accuracy", "partial",
                   *[str(c) for c in domain_checks],
                   "Domain checks do not establish general factual correctness.")
    return [result[name] for name in CRITERIA]
