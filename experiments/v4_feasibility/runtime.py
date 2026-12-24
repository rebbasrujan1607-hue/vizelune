"""Experimental host-owned tool runtime. Model output is data, never executable code."""
import hashlib
import json
import tempfile
import time
from typing import Literal
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.app.engines.cinematic_render import universal_preview
from backend.app.engines.common import Context
from backend.app.contracts.engines import EngineRequest
from backend.app.contracts.validation import CorrectionRequest, CorrectionResult, DetectedIssue
from backend.app.intelligence.semantic_visual_intent import (
    EvidenceRef, IntentAction, IntentConnection, IntentEntity, IntentError, IntentObject,
    IntentObjective, IntentRelation, Placement, compile_intent, passages_for, resolve_ref,
)
from backend.app.orchestration.adapters import invoke


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ModelCall(Args):
    tool: str = Field(min_length=1, max_length=24)
    args: dict = Field(default_factory=dict)


class Call(ModelCall):
    version: int = Field(strict=True, ge=0)


class Inspect(Args):
    section: Literal["source", "capabilities", "scene"]


class Entity(Args):
    passage: str
    term: str = Field(min_length=1, max_length=40)
    kind: Literal["concept", "object", "quantity", "process", "state", "agent", "location"]
    role: Literal["subject", "reference", "example", "condition", "result"]


class Relation(Args):
    source: str
    target: str
    kind: Literal["cause", "contains", "transfer", "transform", "compare", "covary", "requires", "association"]
    passages: list[str] = Field(min_length=1, max_length=4)


class Object(Args):
    entity: str
    shape: Literal["circle", "rectangle", "diamond", "text", "math"]
    placement: Placement
    show_label: bool = True


class Group(Args):
    members: list[str] = Field(min_length=2, max_length=12)


class Connection(Args):
    relation: str
    source: str
    target: str
    directed: bool = True


class Objective(Args):
    description: str = Field(min_length=5, max_length=160)
    passages: list[str] = Field(min_length=1, max_length=4)
    objects: list[str] = Field(min_length=1, max_length=12)
    requires_motion: bool = True


class Narration(Args):
    passages: list[str] = Field(min_length=1, max_length=8)


class Place(Args):
    object_id: str
    placement: Placement


class Remove(Args):
    id: str


class Empty(Args):
    pass


TOOLS = {"inspect": Inspect, "entity": Entity, "relation": Relation, "object": Object,
         "group": Group, "connection": Connection, "action": IntentAction,
         "objective": Objective, "narration": Narration, "place": Place, "remove": Remove,
         "preview": Empty, "finalize": Empty}
SLOTS = {"entity": ("entities", "e", 12), "relation": ("relationships", "r", 12),
         "object": ("objects", "v", 16), "group": ("groups", "g", 8),
         "connection": ("connections", "c", 12), "action": ("actions", "a", 24),
         "objective": ("objectives", "o", 12)}

# Compact model-facing descriptions; Pydantic remains the authority.
TOOL_HELP = {
    "inspect": "section: source|capabilities|scene",
    "entity": "passage, term (exact source words), kind: concept|object|quantity|process|state|agent|location, role: subject|reference|example|condition|result",
    "relation": "source and target entity IDs, kind: cause|contains|transfer|transform|compare|covary|requires|association, passages: ID list",
    "object": "entity ID, shape: circle|rectangle|diamond|text|math, placement: {zone: left|center|right|top|bottom|auto} OR {relative_to: object ID, side: left|right|above|below, gap: 16..100}",
    "group": "members: object ID list",
    "connection": "relation ID, source and target object IDs, directed: boolean",
    "action": "target object ID, kind: create|move|scale|transform|highlight|reveal|fade, start and end in 0..1; move needs destination placement, scale needs scale, transform may use target_shape",
    "objective": "description, passages: ID list, objects: object ID list, requires_motion: boolean",
    "narration": "passages: source passage ID list in source order; host copies exact text",
    "place": "object_id, placement; uses one revision",
    "remove": "id; remove only unreferenced item, uses one revision",
    "preview": "no arguments; validate and render a low-resolution preview",
    "finalize": "no arguments; request host finalization after a valid preview",
}


class Reject(ValueError):
    def __init__(self, code, hint):
        self.code, self.hint = code, hint
        super().__init__(code)


def packed(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def contains_value(value, needle):
    if isinstance(value, dict):
        return any(contains_value(v, needle) for v in value.values())
    if isinstance(value, list):
        return any(contains_value(v, needle) for v in value)
    return value == needle


class Runtime:
    """Versioned draft with host-owned IDs, evidence, preview and finalization."""
    def __init__(self, source, source_id, *, max_calls=40, max_revisions=2, seconds=600):
        if not 1 <= max_calls <= 40 or not 0 <= max_revisions <= 2 or not 1 <= seconds <= 600:
            raise ValueError("invalid_limits")
        self.source, self.source_id = source, source_id
        self.passages = {p.id: p for p in passages_for(source, source_id)}
        if len(source) > 1200:
            raise ValueError("source_outside_scene_bounds")
        self.max_calls, self.max_revisions = max_calls, max_revisions
        self.deadline, self.cancelled = time.monotonic() + seconds, False
        self.calls = self.revisions = 0
        self._versions = [packed({**{slot: {} for slot, _, _ in SLOTS.values()}, "narration": []})]
        self._serial = {tool: 0 for tool in SLOTS}
        self.preview_version = None
        self.board = None
        self.finalized = False
        self.trace = []
        self.job_id = uuid4()
        self.pending_issue = None
        self.corrections = []
        self.validation_id = None

    @property
    def version(self):
        return len(self._versions) - 1

    def snapshot(self):
        return json.loads(self._versions[-1])

    def cancel(self):
        self.cancelled = True
        self.board, self.preview_version = None, None

    def guard(self):
        if self.cancelled:
            raise Reject("cancelled", "Stop this composition.")
        if time.monotonic() >= self.deadline:
            raise Reject("deadline", "Stop this composition.")
        if self.finalized:
            raise Reject("finalized", "This composition is closed.")
        if self.calls >= self.max_calls:
            raise Reject("tool_budget", "No tool calls remain.")

    def _commit(self, draft):
        self._versions.append(packed(draft))
        self.board, self.preview_version, self.validation_id = None, None, None
        for correction in self.corrections:
            old = correction["result"]
            if old.status == "resolved":
                correction["result"] = CorrectionResult(contract_version="1.0.0",
                    correction_id=old.correction_id, job_id=self.job_id, status="applied", affected=old.affected)

    def _validate_preview(self, covered, report):
        """Use the existing E07 adapter and E21 checks for this exact draft."""
        results = []
        checks = (
            ("concept_coverage", [("required_ids", sorted(covered), sorted(self.passages))]),
            ("visual_quality", [("equal", report["preview_issues"], [])]),
        )
        with tempfile.TemporaryDirectory(prefix="vizelune-v4-check-") as temp:
            context = Context(Path(temp))
            for category, tests in checks:
                req = EngineRequest.model_validate({
                    "contract_version": "1.0.0", "request_id": "req_" + uuid4().hex,
                    "job_id": self.job_id, "engine_id": "E21", "capability": "validation_report",
                    "payload": {"kind": "validation", "target": {"kind": "scene", "id": "scene_v4"},
                        "criteria": [{"category": category, "criterion": "Check bounded preview evidence"}]},
                    "constraints": {}, "output_kind": "report", "trace_id": "trace_v4",
                })
                result = invoke(req, context, {"category": category, "checks": tests})
                self._require(result.response.status == "succeeded" and result.data["report"]["state"] == "passed",
                              "validation_failed", "Inspect the source links and preview geometry.")
                results.append(result.data["report"]["validation_id"])
        return results

    def _record_correction(self, tool):
        if self.pending_issue is None:
            return
        issue = self.pending_issue
        request = CorrectionRequest(contract_version="1.0.0", correction_id="corr_" + uuid4().hex,
            job_id=self.job_id, target={"kind": "scene", "id": "scene_v4"}, issue_ids=[issue.issue_id],
            requested_change="Apply the selected " + tool + " edit", attempt=len(self.corrections) + 1,
            max_attempts=self.max_revisions,
            previous_correction_id=self.corrections[-1]["request"].correction_id if self.corrections else None)
        result = CorrectionResult(contract_version="1.0.0", correction_id=request.correction_id,
            job_id=self.job_id, status="applied", affected=[request.target])
        self.corrections.append({"request": request, "result": result})
        self.pending_issue = None

    def _require(self, condition, code, hint):
        if not condition:
            raise Reject(code, hint)

    def _evidence(self, ids):
        self._require(len(ids) == len(set(ids)) and set(ids) <= self.passages.keys(),
                      "unknown_passage", "Use unique passage IDs from inspect source.")

    def _intent(self, d):
        narration = d["narration"]
        return {"scope": "conceptual_illustration",
                **{slot: list(d[slot].values()) for slot, _, _ in SLOTS.values()},
                "narration": " ".join(self.passages[p].text for p in narration),
                "narration_evidence": narration}

    def _preview(self, d):
        missing = [k for k in ("entities", "relationships", "objects", "connections", "actions",
                                "objectives", "narration") if not d[k]]
        self._require(not missing, "missing_requirements", "Add: " + ", ".join(missing))
        covered = {p for o in d["objectives"].values() for p in o["passages"]}
        self._require(covered == self.passages.keys(), "objective_coverage",
                      "Link objectives to all source passages.")
        self._require(set(d["narration"]) == self.passages.keys(), "narration_coverage",
                      "Select every source passage for narration.")
        self._require(any(a["kind"] in ("move", "scale", "transform", "reveal")
                          for a in d["actions"].values()), "motion_missing",
                      "Add a meaningful supported motion or reveal.")
        board, _, audit = compile_intent(self._intent(d), self.source, self.source_id)
        board, report = universal_preview(board)
        self._require(not self.cancelled and time.monotonic() < self.deadline,
                      "deadline_or_cancelled", "Stop this composition.")
        validations = self._validate_preview(covered, report)
        self._require(not self.cancelled and time.monotonic() < self.deadline,
                      "deadline_or_cancelled", "Stop this composition.")
        self.validation_id = validations[-1]
        for correction in self.corrections:
            old = correction["result"]
            if old.status == "applied":
                correction["result"] = CorrectionResult(contract_version="1.0.0",
                    correction_id=old.correction_id, job_id=self.job_id, status="resolved",
                    affected=old.affected, followup_validation_id=self.validation_id)
        self.pending_issue = None
        self.board, self.preview_version = board, self.version
        return {"preview": report, "evidence_checks": len(audit),
                "validation_ids": validations,
                "scope": "sampled geometry and source checks; not semantic truth"}

    def _perform(self, call, d):
        tool, raw = call.tool, call.args
        self._require(tool in TOOLS, "unknown_tool", "Use a listed tool.")
        args = TOOLS[tool].model_validate(raw)
        if tool == "inspect":
            if args.section == "source":
                return {"passages": [p.model_dump() for p in self.passages.values()]}
            if args.section == "capabilities":
                from backend.app.intelligence.semantic_visual_intent import intent_catalog
                return {"catalog": intent_catalog(), "tools": TOOL_HELP}
            return {"scene": d, "preview_valid": self.preview_version == self.version}
        if tool == "preview":
            self.board, self.preview_version = None, None
            return self._preview(d)
        if tool == "finalize":
            self._require(self.board is not None and self.preview_version == self.version,
                          "preview_required", "Preview the current version first.")
            self.finalized = True
            return {"finalized": True, "scope": "host source and geometry checks only"}
        if tool in ("place", "remove"):
            self._require(self.revisions < self.max_revisions, "revision_budget",
                          "No revisions remain.")
            if tool == "place":
                self._require(args.object_id in d["objects"], "unknown_object", "Use a current object ID.")
                d["objects"][args.object_id]["placement"] = args.placement.model_dump()
            else:
                slot = next((s for s, _, _ in SLOTS.values() if args.id in d[s]), None)
                self._require(slot is not None, "unknown_id", "Use a current scene ID.")
                if slot == "groups":
                    for member in d[slot][args.id]["members"]:
                        d["objects"][member].pop("group", None)
                del d[slot][args.id]
                self._require(not contains_value(d, args.id),
                              "referenced_id", "Remove dependent items first.")
            self.revisions += 1
            self._record_correction(tool)
            self._commit(d)
            return {"revisions": self.revisions}
        if tool == "narration":
            self._evidence(args.passages)
            order = list(self.passages)
            self._require(args.passages == sorted(args.passages, key=order.index), "passage_order",
                          "Use source order.")
            self._require(not d["narration"], "narration_exists", "Keep the existing narration.")
            d["narration"] = args.passages
            self._commit(d)
            return {}
        slot, prefix, limit = SLOTS[tool]
        self._require(len(d[slot]) < limit, "draft_limit", "This object limit is reached.")
        values = args.model_dump()
        if tool == "entity":
            ref = EvidenceRef(passage_id=args.passage, quote=args.term)
            resolve_ref(ref, self.passages)
            values = IntentEntity(id="temp", kind=args.kind, role=args.role, term=ref,
                                  label=args.term).model_dump()
        elif tool == "relation":
            self._evidence(args.passages)
            self._require(args.source in d["entities"] and args.target in d["entities"],
                          "unknown_entity", "Use entity IDs from the scene.")
        elif tool == "object":
            self._require(args.entity in d["entities"], "unknown_entity", "Create the entity first.")
        elif tool == "group":
            self._require(len(set(args.members)) == len(args.members) and all(
                v in d["objects"] and not d["objects"][v].get("group") for v in args.members),
                "invalid_members", "Use distinct ungrouped object IDs.")
        elif tool == "connection":
            self._require(args.relation in d["relationships"] and args.source in d["objects"]
                          and args.target in d["objects"], "unknown_reference",
                          "Create the relation and both objects first.")
        elif tool == "action":
            self._require(args.target in d["objects"] or args.target in d["groups"], "unknown_target",
                          "Use an existing object or group.")
        elif tool == "objective":
            self._evidence(args.passages)
            self._require(set(args.objects) <= d["objects"].keys(), "unknown_object",
                          "Use current object IDs.")
        self._serial[tool] += 1
        ident = prefix + str(self._serial[tool])
        if tool != "action":
            values["id"] = ident
        if tool == "group":
            for member in args.members:
                d["objects"][member]["group"] = ident
        d[slot][ident] = values
        self._commit(d)
        return {"id": ident}

    def submit(self, raw, *, host_version=None):
        """One model response equals one attempt, including malformed responses."""
        self.guard()
        self.calls += 1
        event = {"attempt": self.calls, "version_before": self.version}
        self.trace.append(event)
        try:
            if not isinstance(raw, str) or len(raw) > 12000:
                raise Reject("invalid_json", "Return one compact JSON tool call.")
            try:
                if host_version is None:
                    call = Call.model_validate_json(raw)
                else:
                    proposal = ModelCall.model_validate_json(raw)
                    call = Call(version=host_version, **proposal.model_dump())
            except ValidationError as exc:
                errors = exc.errors(include_input=False)
                code = "invalid_json" if any(e["type"] == "json_invalid" for e in errors) else "invalid_envelope"
                fields = [str(e["loc"][0]) for e in errors if e["loc"]][:4]
                hint = ("Return one JSON object with tool and args; the host adds the version."
                        if host_version is not None else "Return tool, args and an integer version.")
                if fields:
                    hint += " Check fields: " + ", ".join(fields)
                raise Reject(code, hint) from None
            event["call"] = call.model_dump()
            self._require(call.version == self.version, "stale_version", "Use the current version.")
            result = self._perform(call, self.snapshot())
            reply = {"ok": True, **result}
        except Reject as exc:
            reply = {"ok": False, "error": exc.code, "hint": exc.hint}
        except IntentError as exc:
            hint = {
                "objects_overlap": "Use place to separate the listed objects.",
                "invalid_connection_geometry": "Separate connection endpoints using place.",
                "connection_needs_closed_outline": "Remove reveal actions from connected objects; use a supported motion.",
                "relationship_entailment_unverified": "Use an explicit source relationship or leave it unresolved.",
            }.get(exc.code, "Inspect source and scene; revise only supported evidence or geometry.")
            reply = {"ok": False, "error": exc.category + ":" + exc.code,
                     "location": exc.location, "hint": hint}
        except ValidationError as exc:
            reply = {"ok": False, "error": "invalid_arguments",
                     "fields": [".".join(map(str, e["loc"])) for e in exc.errors(include_input=False)[:4]],
                     "hint": "Check the tool argument types."}
        except ValueError:
            reply = {"ok": False, "error": "preview_rejected", "hint": "Inspect geometry and source links."}
        if event.get("call", {}).get("tool") == "preview" and not reply["ok"]:
            category = ("concept_coverage" if reply["error"] in ("objective_coverage", "narration_coverage",
                        "missing_requirements", "motion_missing") else "visual_quality")
            self.pending_issue = DetectedIssue(issue_id="issue_" + uuid4().hex, category=category,
                severity="error", description=reply["error"], affected=[{"kind": "scene", "id": "scene_v4"}])
        event.update(reply=reply, version_after=self.version)
        return {**reply, "version": self.version}

    def view(self):
        return {"version": self.version, "scene": self.snapshot(), "preview_valid": self.preview_version == self.version,
                "calls_remaining": self.max_calls-self.calls, "revisions_remaining": self.max_revisions-self.revisions}

    def digest(self):
        return hashlib.sha256(self._versions[-1]).hexdigest()

    def correction_records(self):
        return [{k: v.model_dump(mode="json") for k, v in c.items()} for c in self.corrections]
