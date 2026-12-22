"""VEIM annotation dictionary. Unknown and not-applicable are separate from values."""
from typing import Literal
from pydantic import Field, model_validator
from ..contracts.common import Model


class Dimension(Model):
    id: str
    group: str
    purpose: str
    data_type: Literal["category", "categories", "text", "integer", "boolean"]
    allowed: list[str] = Field(default_factory=list)
    role: Literal["input", "target", "derived", "measured"]
    subjects: list[str]
    evidence: str
    dependencies: list[str] = Field(default_factory=list)
    annotation: str
    unknown: str = "Use unknown when evidence is insufficient; never infer a learner trait."
    not_applicable: str = "Use not_applicable only when the dimension does not apply."


# id;type;values;role;dependencies;purpose;evidence;subjects (empty means all)
SPECS = {
"knowledge": """
subject;category;computing,mathematics,physics,biology,chemistry,economics,other;target;;Identify the broad subject;Explicit source label or domain terms;
topic;text;;target;subject;Name the main concept;Source phrase naming the concept;
subtopic;text;;target;topic;Identify a narrower concept;Source passage naming the narrower concept;
concept_category;category;definition,process,comparison,formula,example,other;target;topic;Classify the concept form;Evidence of a definition process comparison or formula;
prerequisite_knowledge;categories;;target;topic;List required prior concepts;Explicit prerequisite or documented dependency;
concept_complexity;category;single,multiple,interdependent;derived;concept_relationships;Estimate structural complexity;Count explicit concepts and dependencies;
concept_relationships;categories;;target;topic;Identify relationships among concepts;Explicit links with endpoints;
factual_accuracy;category;verified,contradicted,unverified;measured;;Assess claims against independent evidence;Independent domain check with referenced claims;
learning_objectives;categories;;target;topic;Identify intended learning outcomes;Source objectives or explicitly labeled inference;
knowledge_depth;category;introductory,procedural,advanced;target;learning_objectives;Choose the depth of treatment;Source depth and required operations;
""",
"learner": """
education_level;category;primary,secondary,undergraduate,professional;input;;Record stated education level;Explicit learner description;
difficulty_level;category;introductory,intermediate,advanced;target;education_level;Estimate task difficulty;Prerequisites and task demands;
prior_knowledge;categories;;input;;Record known prior knowledge;Explicit learner statement only;
learning_pace;category;slow,standard,fast;input;;Record desired pace;Explicit learner preference;
cognitive_load;category;low,moderate,high;derived;information_density;Flag simultaneous demands;Count new elements per step;
common_misconceptions;categories;;target;topic;Identify plausible misconceptions;Source evidence or reviewed domain reference;
terminology_difficulty;category;low,moderate,high;derived;;Assess vocabulary burden;Explicit terms and definitions;
abstraction_level;category;concrete,representational,abstract;target;topic;Choose a representation level;Source examples and formal notation;
language_proficiency;category;beginner,intermediate,advanced;input;;Record stated language proficiency;Explicit learner statement only;
expected_learning_outcomes;categories;;target;learning_objectives;State observable outcomes;Objective with observable action;
""",
"teaching": """
teaching_methodology;categories;definition,worked_example,comparison,derivation,demonstration,practice;target;learning_objectives;Select teaching methods;Objective and source structure;
explanation_sequence;categories;;target;prerequisite_knowledge;Order teaching steps;Explicit dependency order;
concept_decomposition;categories;;target;topic;Divide a concept into teachable parts;Source parts with distinct roles;
analogy_selection;text;;target;topic;Select a bounded analogy;Source analogy and stated limits;
example_selection;text;;target;learning_objectives;Choose an example;Source example or reviewed synthetic example;
counterexamples;categories;;target;common_misconceptions;Choose a counterexample;Verified counterexample with scope;
practical_applications;categories;;target;topic;Connect to use cases;Source application evidence;
progressive_disclosure;boolean;;target;concept_complexity;Decide whether to reveal in steps;Dependent information or staged source;
theoretical_explanation;boolean;;target;learning_objectives;Require an explanation of why;Objective asks for mechanism or reasoning;
step_by_step_demonstration;boolean;;target;teaching_methodology;Require ordered worked steps;Source procedure or trace requirement;
""",
"visualization": """
visualization_necessity;category;required,optional,unnecessary;target;learning_objectives;Decide if visual evidence is needed;Objective depends on visual relationships or state;
visualization_type;categories;text,diagram,table,graph,code,formula,process;target;visualization_necessity;Select visual forms;Source structure and available adapter;
animation_necessity;category;required,optional,unnecessary;target;visualization_type;Decide if change must be shown;Objective requires changes across states;
simulation_requirements;categories;;target;animation_necessity;List required simulated states;Explicit transition rules and bounded inputs;
diagram_requirements;categories;;target;visualization_type;List required nodes and edges;Source relationships with endpoints;
graph_requirements;categories;;target;visualization_type;Specify axes and data;Source function or numeric data and units;
mathematical_representation;category;none,expression,derivation,plot;target;visualization_type;Choose mathematical representation;Explicit expression and target operation;
code_visualization;category;none,syntax,trace;target;visualization_type;Choose code evidence type;Code and independently supported trace scope;
spatial_relationships;categories;;target;diagram_requirements;Specify relative positions;Explicit spatial relations;
visual_abstraction;category;literal,schematic,symbolic;target;abstraction_level;Choose visual abstraction;Source representation and objective;
""",
"presentation": """
scene_grouping;categories;;target;explanation_sequence;Group related teaching steps;Adjacent source linked objectives;
scene_duration;integer;;derived;narration_style;Estimate scene duration in milliseconds;Measured audio or labeled estimate;
information_density;integer;;derived;scene_grouping;Count distinct items per scene;Scene object and claim count;
visual_hierarchy;categories;;target;visualization_type;Order visual emphasis;Primary objective and supporting elements;
object_continuity;categories;;target;scene_grouping;Track persistent visual identities;Matching source linked objects;
transition_strategy;category;cut,fade,transform;target;object_continuity;Choose transition type;Shared object identity or independent scene;
narration_style;category;direct,worked,question;target;teaching_methodology;Choose narration form;Teaching method and source intent;
explanation_pacing;category;slow,standard,fast;target;learning_pace;Set pacing;Explicit preference or labeled default;
audiovisual_alignment;category;measured,estimated,unverified;measured;scene_duration;Assess timing evidence;Audio timing and visual event timestamps;
accessibility;categories;;target;visualization_type;Record accessible presentation needs;Caption contrast and noncolor cues;
""",
"quality": """
objective_coverage;category;complete,partial,missing,unverified;measured;learning_objectives;Measure objective evidence;Source to scene to output mapping;
conceptual_correctness;category;verified,contradicted,unverified;measured;factual_accuracy;Check conceptual claims;Independent evidence or reviewer;
logical_consistency;category;passed,failed,unverified;measured;simulation_requirements;Check logical state transitions;Independent deterministic state checks;
mathematical_correctness;category;passed,failed,unverified;measured;mathematical_representation;Check mathematical operations;Independent bounded calculation;
code_execution_correctness;category;passed,failed,unverified;measured;code_visualization;Check execution trace correctness;Trusted trace evidence without arbitrary execution;
source_fidelity;category;passed,failed,unverified;measured;;Check source attribution;Exact source spans and output mapping;
explanation_clarity;category;reviewed,unreviewed;measured;teaching_methodology;Record independent clarity review;Identified reviewer and rubric;
visual_correctness;category;passed,failed,unverified;measured;visualization_type;Check rendered states;Decoded frames against verified state;
redundancy_detection;category;present,absent,unverified;measured;scene_grouping;Detect repeated content;Comparable scene content and objectives;
pedagogical_effectiveness;category;reviewed,unreviewed;measured;explanation_clarity;Assess learning effectiveness;Independent learner evaluation with method;
"""
}


def dimensions():
    subjects_by_id = {
        "simulation_requirements": ["computing", "physics", "chemistry", "biology"],
        "graph_requirements": ["mathematics", "physics", "chemistry", "biology", "economics", "computing"],
        "mathematical_representation": ["mathematics", "physics", "chemistry", "economics", "computing"],
        "mathematical_correctness": ["mathematics", "physics", "chemistry", "economics", "computing"],
        "code_visualization": ["computing"],
        "code_execution_correctness": ["computing"],
    }
    out = []
    for group, rows in SPECS.items():
        for line in rows.strip().splitlines():
            name, typ, values, role, deps, purpose, evidence, subjects = line.split(";")
            out.append(Dimension(id=name, group=group, purpose=purpose, data_type=typ,
                allowed=values.split(",") if values else [], role=role,
                subjects=subjects_by_id.get(name, subjects.split(",") if subjects else ["all"]),
                evidence=evidence, dependencies=deps.split(",") if deps else [],
                annotation=f"{purpose}. Record only when supported by: {evidence.lower()}."))
    return out


class DimensionAnnotation(Model):
    dimension_id: str
    state: Literal["known", "unknown", "not_applicable"]
    value: str | list[str] | int | bool | None = None
    evidence: list[str] = Field(default_factory=list)
    reviewer: Literal["synthetic_author", "expert", "unreviewed"] = "unreviewed"

    @model_validator(mode="after")
    def valid_value(self):
        catalog = {d.id: d for d in dimensions()}
        if self.dimension_id not in catalog:
            raise ValueError("Unknown educational dimension")
        dim = catalog[self.dimension_id]
        if self.state != "known":
            if self.value is not None:
                raise ValueError("Unknown and not applicable values must be empty")
            return self
        if not self.evidence:
            raise ValueError("Known annotations require evidence")
        value = self.value
        valid = {
            "text": lambda: isinstance(value, str) and bool(value.strip()),
            "integer": lambda: type(value) is int and value >= 0,
            "boolean": lambda: type(value) is bool,
            "category": lambda: isinstance(value, str) and value in dim.allowed,
            "categories": lambda: isinstance(value, list) and bool(value) and all(
                isinstance(v, str) and v.strip() and (not dim.allowed or v in dim.allowed) for v in value),
        }[dim.data_type]()
        if not valid:
            raise ValueError("Value does not match the dimension type")
        return self
