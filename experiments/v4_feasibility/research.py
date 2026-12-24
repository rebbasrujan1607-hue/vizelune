"""Offline research fixtures. No network, filesystem or provider access."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Claim(Record):
    id: str
    text: str
    source_id: str
    passage_id: str
    contradicts: tuple[str, ...] = ()


class Source(Record):
    id: str
    title: str
    provenance: Literal["original_synthetic_fixture"] = "original_synthetic_fixture"
    review: Literal["unreviewed"] = "unreviewed"
    passages: dict[str, str]


class Lookup(Record):
    source_ids: list[str] = Field(min_length=1, max_length=4)


class ResearchDenied(ValueError):
    pass


class FixtureResearch:
    """IDs refer to a host-owned catalog, never a URL or local path."""
    def __init__(self, sources: list[Source], claims: list[Claim]):
        self.sources = {s.id: s for s in sources}
        self.claims = tuple(claims)
        if len(self.sources) != len(sources) or any(
            c.source_id not in self.sources or c.passage_id not in self.sources[c.source_id].passages
            for c in claims
        ):
            raise ValueError("invalid_fixture_provenance")

    def lookup(self, request: Lookup):
        if len(set(request.source_ids)) != len(request.source_ids):
            raise ResearchDenied("duplicate_source")
        if any(s not in self.sources for s in request.source_ids):
            raise ResearchDenied("source_not_approved")
        claims = [c for c in self.claims if c.source_id in request.source_ids]
        conflicts = sorted({c.id for c in claims if c.contradicts})
        return {
            "sources": [self.sources[s].model_dump() for s in request.source_ids],
            "claims": [c.model_dump() for c in claims],
            "conflicting_claims": conflicts,
            "status": "contradiction_requires_review" if conflicts else "unreviewed",
        }


def example_research():
    return FixtureResearch(
        [Source(id="fixture_heat", title="Synthetic teaching passage",
                passages={"heat_p1": "Heat causes expansion."}),
         Source(id="fixture_counter", title="Synthetic contradictory passage",
                passages={"counter_p1": "Heat does not cause expansion."})],
        [Claim(id="heat_c", text="Heat causes expansion.", source_id="fixture_heat",
               passage_id="heat_p1"),
         Claim(id="counter_c", text="Heat does not cause expansion.", source_id="fixture_counter",
               passage_id="counter_p1", contradicts=("heat_c",))],
    )
