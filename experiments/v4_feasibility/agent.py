"""A bounded in-process tool boundary for trusted, offline feasibility controls.

This is a policy dispatcher, not an OS sandbox. The caller assigns the role;
model text cannot choose it. No operation executes code, opens a supplied path,
or connects to a network.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.app.intelligence.semantic_visual_intent import (
    IntentAction, IntentConnection, IntentEntity, IntentError, IntentGroup, IntentObject,
    IntentObjective, IntentRelation, NarrationCue, Placement, compile_intent,
)
from backend.app.engines.cinematic_render import universal_preview
from .research import FixtureResearch, Lookup, ResearchDenied


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Teaching(Args):
    objectives: list[IntentObjective] = Field(min_length=1, max_length=12)
    narration: str = Field(min_length=10, max_length=600)
    narration_evidence: list[str] = Field(min_length=1, max_length=8)
    cues: list[NarrationCue] = Field(default_factory=list, max_length=8)
    unresolved: list[str] = Field(default_factory=list, max_length=12)


class PlacementRevision(Args):
    object_id: str = Field(min_length=1, max_length=24, pattern=r"^[a-z][a-z0-9_]{0,23}$")
    placement: Placement


class Empty(Args):
    pass


INPUTS = {
    "research_lookup": Lookup, "add_entity": IntentEntity, "add_relation": IntentRelation,
    "add_object": IntentObject, "add_group": IntentGroup, "add_connection": IntentConnection,
    "add_action": IntentAction,
    "set_teaching": Teaching, "revise_placement": PlacementRevision,
    "inspect": Empty, "preview": Empty, "finalize": Empty,
}
PERMISSIONS = {
    "researcher": frozenset({"research_lookup"}),
    "director": frozenset({"add_entity", "add_relation", "add_object", "add_group", "add_connection",
                            "add_action", "set_teaching", "inspect", "preview", "revise_placement"}),
    "reviewer": frozenset({"inspect", "preview", "finalize"}),
}
LIMITS = {"entities": 12, "relationships": 12, "objects": 16, "groups": 8,
          "connections": 12, "actions": 24}
FIELDS = {"add_entity": "entities", "add_relation": "relationships", "add_object": "objects",
          "add_group": "groups", "add_connection": "connections", "add_action": "actions"}


class ToolDenied(ValueError):
    pass


class FeasibilitySession:
    """One isolated source and a bounded draft → preview → finalize lifecycle."""
    @classmethod
    def model_driven(cls, source, source_id, **limits):
        """Open the incremental model interface over the same trusted compiler."""
        from .runtime import Runtime
        return Runtime(source, source_id, **limits)

    def __init__(self, source: str, research: FixtureResearch, *, max_calls=40, max_revisions=2):
        if not source.strip() or len(source) > 1200:
            raise ValueError("source_outside_control_bounds")
        if not 1 <= max_calls <= 40 or not 0 <= max_revisions <= 2:
            raise ValueError("invalid_limits")
        self.source, self.research = source, research
        self.max_calls, self.max_revisions = max_calls, max_revisions
        self.calls = self.revisions = 0
        self.state = "draft"
        self.draft = {"scope": "conceptual_illustration", **{k: [] for k in LIMITS}}
        self.trace = []
        self.board = None

    def call(self, role: Literal["researcher", "director", "reviewer"], tool: str, payload: dict):
        if self.calls >= self.max_calls:
            raise ToolDenied("tool_budget_exhausted")
        self.calls += 1
        # Never include raw payloads, source text, paths or exception messages in the trace.
        event = {"call": self.calls, "tool": tool if tool in INPUTS else "unknown"}
        self.trace.append(event)
        try:
            if tool not in PERMISSIONS.get(role, ()):
                raise ToolDenied("permission_denied")
            if self.state == "finalized":
                raise ToolDenied("session_finalized")
            args = INPUTS[tool].model_validate(payload)
            if tool == "research_lookup":
                result = self.research.lookup(args)
            elif tool in FIELDS:
                field = FIELDS[tool]
                if len(self.draft[field]) >= LIMITS[field]:
                    raise ToolDenied("draft_limit")
                if getattr(args, "id", None) in {x.get("id") for x in self.draft[field]}:
                    raise ToolDenied("duplicate_identity")
                self.draft[field].append(args.model_dump())
                self._invalidate()
                result = {"state": self.state}
            elif tool == "set_teaching":
                self.draft.update(args.model_dump())
                self._invalidate()
                result = {"state": self.state}
            elif tool == "revise_placement":
                if self.revisions >= self.max_revisions:
                    raise ToolDenied("revision_budget_exhausted")
                obj = next((o for o in self.draft["objects"] if o["id"] == args.object_id), None)
                if obj is None:
                    raise ToolDenied("unknown_object")
                obj["placement"] = args.placement.model_dump()
                self.revisions += 1
                self._invalidate()
                result = {"state": self.state, "revisions": self.revisions}
            elif tool == "inspect":
                result = {"state": self.state, "counts": {k: len(self.draft[k]) for k in LIMITS},
                          "revisions": self.revisions}
            elif tool == "preview":
                self._invalidate()
                board, _, audit = compile_intent(self.draft, self.source, "v4_control")
                board, preview = universal_preview(board)
                self.board, self.state = board, "previewed"
                result = {"state": self.state, "preview": preview, "audit_entries": len(audit)}
            else:  # finalize
                if self.state != "previewed":
                    raise ToolDenied("preview_required")
                self.state = "finalized"
                result = {"state": self.state, "verification": "geometry_and_source_checks_only"}
            event["outcome"] = "ok"
            return result
        except ValidationError:
            event["outcome"] = "invalid_arguments"
            raise ToolDenied("invalid_arguments") from None
        except IntentError as exc:
            event["outcome"] = exc.category + ":" + exc.code
            raise ToolDenied(event["outcome"]) from None
        except ResearchDenied:
            event["outcome"] = "research_denied"
            raise ToolDenied("research_denied") from None
        except ToolDenied as exc:
            event["outcome"] = str(exc)
            raise
        except ValueError:
            event["outcome"] = "preview_rejected"
            raise ToolDenied("preview_rejected") from None

    def _invalidate(self):
        self.board, self.state = None, "draft"


def tool_catalog():
    return {name: {"roles": sorted(role for role, tools in PERMISSIONS.items() if name in tools),
                   "arguments": model.model_json_schema()} for name, model in INPUTS.items()}
