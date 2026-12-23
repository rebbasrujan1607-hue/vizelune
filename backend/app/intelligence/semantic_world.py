"""Source assertions for a small, topic-independent visual grammar.

This parses explicit relationships only. It never infers a scientific law or
executes source text. A parsed assertion is not independently verified truth.
"""
import hashlib
import re
from typing import Literal

from pydantic import Field, model_validator

from ..contracts.common import Model

RelationKind = Literal["cause", "contains", "transfer", "transform", "compare", "covary", "requires"]
PHRASE = r"[A-Za-z][\w'-]*(?:\s+[A-Za-z][\w'-]*){0,5}"
VERBS = {
    "causes": "cause", "leads to": "cause", "produces": "cause", "triggers": "cause",
    "contains": "contains", "includes": "contains", "consists of": "contains", "is composed of": "contains",
    "transforms into": "transform", "changes into": "transform",
    "is greater than": "compare", "is less than": "compare",
    "requires": "requires", "depends on": "requires",
}
VERB_PATTERN = "|".join(sorted(map(re.escape, VERBS), key=len, reverse=True))
SIMPLE = re.compile(rf"(?P<s>{PHRASE})\s+(?P<v>{VERB_PATTERN})\s+(?P<o>{PHRASE})", re.I)
TRANSFER = re.compile(rf"(?P<s>{PHRASE})\s+(?P<v>moves|flows|travels|passes)\s+from\s+"
                      rf"(?P<a>{PHRASE})\s+to\s+(?P<b>{PHRASE})", re.I)
COVARY = re.compile(rf"(?P<s>{PHRASE})\s+(?P<v>increases|decreases|rises|falls)\s+"
                    rf"(?:as|when|while)\s+(?P<o>{PHRASE})\s+(?P<w>increases|decreases|rises|falls)", re.I)


class Span(Model):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str = Field(min_length=1, max_length=240)

    @model_validator(mode="after")
    def valid(self):
        if self.end - self.start != len(self.text):
            raise ValueError("Invalid source span")
        return self


class Entity(Model):
    id: str
    label: str = Field(min_length=1, max_length=60)
    evidence: list[Span] = Field(min_length=1, max_length=20)


class Relation(Model):
    id: str
    kind: RelationKind
    subject: str
    objects: list[str] = Field(min_length=1, max_length=3)
    predicate: str = Field(min_length=1, max_length=40)
    evidence: Span
    verification: Literal["source_asserted"] = "source_asserted"


class SemanticWorld(Model):
    version: Literal["1.0.0"] = "1.0.0"
    entities: list[Entity] = Field(max_length=12)
    relations: list[Relation] = Field(max_length=8)
    unparsed: list[Span] = Field(max_length=20)
    unrepresented_count: int = Field(default=0, ge=0)

    def verify_source(self, text):
        ids = {e.id for e in self.entities}
        if len(ids) != len(self.entities) or len({r.id for r in self.relations}) != len(self.relations):
            raise ValueError("Duplicate world identity")
        for e in self.entities:
            if any(text[s.start:s.end] != s.text for s in e.evidence):
                raise ValueError("Entity source differs")
        for r in self.relations:
            if (r.subject not in ids or not set(r.objects) <= ids or r.subject in r.objects
                    or text[r.evidence.start:r.evidence.end] != r.evidence.text):
                raise ValueError("Relationship source differs")
        if any(text[s.start:s.end] != s.text for s in self.unparsed):
            raise ValueError("Unparsed source differs")
        return self


def identity(text):
    return re.sub(r"^(?:the|a|an)\s+", "", " ".join(text.casefold().split()))


def stable_id(prefix, text):
    return prefix + "_" + hashlib.sha256(text.encode()).hexdigest()[:16]


def extract_world(text):
    """Extract explicit, bounded prose relations with exact offsets in this block."""
    entities, relations, unparsed = {}, [], []
    unrepresented = 0

    def span(a, b):
        return Span(start=a, end=b, text=text[a:b])

    def entity(a, b):
        raw = text[a:b]
        key = identity(raw)
        eid = stable_id("ent", key)
        if eid not in entities:
            entities[eid] = Entity(id=eid, label=raw, evidence=[span(a, b)])
        elif len(entities[eid].evidence) < 20:
            entities[eid].evidence.append(span(a, b))
        return eid

    for m in re.finditer(r"[^.!?\n]+[.!?]?", text):
        raw = m.group().strip()
        if not raw or raw.startswith(("#", "`", "|")):
            continue
        a = m.start() + len(m.group()) - len(m.group().lstrip())
        sentence = raw.rstrip(".!?").rstrip()
        match = TRANSFER.fullmatch(sentence) or COVARY.fullmatch(sentence) or SIMPLE.fullmatch(sentence)
        if re.search(r"\b(?:not|never|no|if|unless|may|might|could|can|should)\b", sentence, re.I):
            match = None
        if not match or len(raw) > 240 or len(relations) >= 8:
            unrepresented += 1
            if len(raw) <= 240 and len(unparsed) < 20:
                unparsed.append(span(a, a+len(raw)))
            continue
        groups = match.groupdict()
        pairs = [("s", match.span("s"))]
        if "a" in groups:
            kind, predicate = "transfer", groups["v"].lower() + " from"
            targets = [match.span("a"), match.span("b")]
        elif "w" in groups:
            kind, predicate = "covary", groups["v"].lower() + " as " + groups["w"].lower()
            targets = [match.span("o")]
        else:
            predicate = groups["v"].lower()
            kind = VERBS[predicate]
            targets = [match.span("o")]
            if kind == "contains":
                start, end = targets[0]
                targets = [(start+n.start(), start+n.end()) for n in
                           re.finditer(r"[^,]+?(?=\s+and\s+|,|$)", sentence[start:end])]
                trimmed = []
                for lo, hi in targets:
                    while lo < hi and sentence[lo].isspace():
                        lo += 1
                    if lo < hi:
                        trimmed.append((lo, hi))
                # Split conjunctions without treating the conjunction as an entity.
                targets = []
                for lo, hi in trimmed:
                    if sentence[lo:hi].startswith("and "):
                        lo += 4
                    if lo < hi:
                        targets.append((lo, hi))
                if not 1 <= len(targets) <= 3:
                    continue
        names = [sentence[lo:hi] for lo, hi in [pairs[0][1], *targets]]
        keys = {identity(n) for n in names}
        if len(keys) != len(names) or len(set(entities) | {stable_id("ent", k) for k in keys}) > 12:
            unrepresented += 1
            continue
        subject = entity(a+match.start("s"), a+match.end("s"))
        objects = [entity(a+lo, a+hi) for lo, hi in targets]
        relations.append(Relation(id=stable_id("rel", f"{a}:{sentence}"), kind=kind, subject=subject,
            objects=objects, predicate=predicate, evidence=span(a, a+len(raw))))
    return SemanticWorld(entities=list(entities.values()), relations=relations, unparsed=unparsed,
                         unrepresented_count=unrepresented).verify_source(text)
