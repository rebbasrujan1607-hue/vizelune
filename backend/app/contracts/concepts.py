"""Subject-independent knowledge representation."""
from typing import Literal

from pydantic import Field, model_validator

from .common import (
    ConceptId, Contract, Coverage, Key, Lines, Model, Name, Objective,
    Provenance, SourceId, SourceReference, Text,
)


class Domain(Model):
    name: Name
    tags: list[Name] = Field(default_factory=list)


class Definition(Model):
    term: Name
    text: Text
    provenance: Provenance


class ContentBlock(Model):
    text: Text
    provenance: Provenance


class ConceptExample(Model):
    description: Text
    provenance: Provenance


class MathContent(Model):
    expression_id: Key
    notation: Literal["latex", "text"]
    expression: Text
    symbols: dict[Name, Text] = Field(default_factory=dict)
    source: SourceReference | None = None


class CodeContent(Model):
    language: Name
    text: Text | None = None
    source: SourceReference | None = None
    symbol: Name | None = None
    lines: Lines | None = None
    purpose: Text

    @model_validator(mode="after")
    def content_present(self):
        if self.text is None and self.source is None:
            raise ValueError("code requires text or a source")
        return self


class Column(Model):
    name: Key
    type: Literal["string", "integer", "number", "boolean"]
    unit: Name | None = None


class DataTable(Model):
    dataset_id: Key
    columns: list[Column] = Field(min_length=1)
    rows: list[list[str | int | float | bool | None]]
    sources: list[SourceReference] = Field(default_factory=list)

    @model_validator(mode="after")
    def typed_rows(self):
        if len({c.name for c in self.columns}) != len(self.columns):
            raise ValueError("duplicate column names")
        types = {"string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,)}
        for row in self.rows:
            if len(row) != len(self.columns):
                raise ValueError("row width differs from columns")
            for value, column in zip(row, self.columns):
                if value is not None and type(value) not in types[column.type]:
                    raise ValueError("cell type differs from column type")
        return self


class ConceptSpec(Contract):
    concept_id: ConceptId
    title: Name
    description: Text
    domain: Domain | None = None
    definitions: list[Definition] = Field(default_factory=list)
    explanatory_content: list[ContentBlock] = Field(default_factory=list)
    examples: list[ConceptExample] = Field(default_factory=list)
    related_concepts: list[ConceptId] = Field(default_factory=list)
    prerequisites: list[ConceptId] = Field(default_factory=list)
    dependencies: list[ConceptId] = Field(default_factory=list)
    learning_objectives: list[Objective] = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list)
    resource_references: list[SourceId] = Field(default_factory=list)
    mathematics: list[MathContent] = Field(default_factory=list)
    programming: list[CodeContent] = Field(default_factory=list)
    structured_data: list[DataTable] = Field(default_factory=list)
    importance: Literal["core", "supporting", "contextual"] = "supporting"
    coverage: Coverage

    @model_validator(mode="after")
    def no_self_dependency(self):
        if self.concept_id in self.prerequisites + self.dependencies:
            raise ValueError("concept cannot depend on itself")
        return self
