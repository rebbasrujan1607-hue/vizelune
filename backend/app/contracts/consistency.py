"""Cross-contract checks. JSON Schema alone cannot enforce these relationships."""
from collections import Counter
from collections.abc import Iterable
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from .assets import AssetSpec
from .common import Contract, Model, Provenance, Source, SourceReference, TargetRef, identifier
from .concepts import ConceptSpec
from .engines import ASSET_CATEGORIES, BINDINGS, EngineRequest, EngineResponse
from .scenes import ScenePlan, UnresolvedReference
from .strategies import ExplanationStrategy
from .timelines import TimelineSpec
from .validation import CorrectionRequest, CorrectionResult, ValidationRequest, ValidationResult


class ContractBundle(Contract):
    bundle_id: identifier("bundle")
    job_id: UUID
    lifecycle: Literal["draft", "resolved"]
    sources: list[Source] = Field(default_factory=list)
    concepts: list[ConceptSpec] = Field(default_factory=list)
    strategies: list[ExplanationStrategy] = Field(default_factory=list)
    scene_plan: ScenePlan
    engine_requests: list[EngineRequest] = Field(default_factory=list)
    engine_responses: list[EngineResponse] = Field(default_factory=list)
    assets: list[AssetSpec] = Field(default_factory=list)
    timelines: list[TimelineSpec] = Field(default_factory=list)
    validation_requests: list[ValidationRequest] = Field(default_factory=list)
    validation_results: list[ValidationResult] = Field(default_factory=list)
    corrections: list[CorrectionRequest] = Field(default_factory=list)
    correction_results: list[CorrectionResult] = Field(default_factory=list)
    unresolved_references: list[UnresolvedReference] = Field(default_factory=list)


class Diagnostic(Model):
    code: str
    path: str
    message: str
    severity: Literal["error"] = "error"


def walk_models(value, path=""):
    if isinstance(value, BaseModel):
        yield path, value
        for field in type(value).model_fields:
            yield from walk_models(getattr(value, field), f"{path}.{field}" if path else field)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from walk_models(item, f"{path}[{index}]")


def validate_bundle(bundle: ContractBundle) -> list[Diagnostic]:
    """Return stable diagnostics without modifying or resolving the bundle."""
    errors: list[Diagnostic] = []

    def error(code, path, message):
        errors.append(Diagnostic(code=code, path=path, message=message))

    def index(items, field, path):
        result = {}
        for i, item in enumerate(items):
            key = getattr(item, field)
            if key in result:
                error("duplicate_id", f"{path}[{i}].{field}", f"Duplicate identifier: {key}")
            else:
                result[key] = item
        return result

    sources = index(bundle.sources, "source_id", "sources")
    concepts = index(bundle.concepts, "concept_id", "concepts")
    objectives = index([o for c in bundle.concepts for o in c.learning_objectives], "objective_id", "objectives")
    strategies = index(bundle.strategies, "strategy_id", "strategies")
    scenes = index(bundle.scene_plan.scenes, "scene_id", "scene_plan.scenes")
    requests = index(bundle.engine_requests, "request_id", "engine_requests")
    responses = index(bundle.engine_responses, "request_id", "engine_responses")
    assets = index(bundle.assets, "asset_id", "assets")
    timelines = index(bundle.timelines, "timeline_id", "timelines")
    validations = index(bundle.validation_requests, "validation_id", "validation_requests")
    results = index(bundle.validation_results, "validation_id", "validation_results")
    issues = index([i for r in bundle.validation_results for i in r.issues], "issue_id", "issues")
    corrections = index(bundle.corrections, "correction_id", "corrections")
    correction_results = index(bundle.correction_results, "correction_id", "correction_results")
    tables = {"concept": concepts, "objective": objectives, "strategy": strategies, "scene": scenes,
              "source": sources, "asset": assets, "request": requests, "timeline": timelines, "issue": issues}
    targets = {"concept": concepts, "strategy": strategies, "scene": scenes, "asset": assets,
               "timeline": timelines, "engine_output": responses, "issue": issues}
    declared = set()
    for ref in bundle.unresolved_references + bundle.scene_plan.unresolved_references:
        key = (ref.kind, ref.id)
        if key in declared:
            error("duplicate_unresolved", "unresolved_references", f"Duplicate declaration: {ref.id}")
        declared.add(key)
        if ref.id in tables[ref.kind]:
            error("already_resolved", "unresolved_references", f"Reference already exists: {ref.id}")
    if bundle.lifecycle == "resolved" and (declared or bundle.scene_plan.lifecycle != "resolved"):
        error("unresolved_bundle", "lifecycle", "Resolved bundles require a resolved plan and no unresolved declarations.")
    if bundle.scene_plan.lifecycle == "resolved" and bundle.scene_plan.unresolved_references:
        error("unresolved_plan", "scene_plan", "Resolved plans cannot declare unresolved references.")
    used_declarations = set()

    def require(kind, key, path, plan=False):
        if key in tables[kind]:
            return
        ref = (kind, key)
        draft = bundle.lifecycle == "draft" and plan != "resolved" and (not plan or bundle.scene_plan.lifecycle == "draft")
        if draft and ref in declared:
            used_declarations.add(ref)
            return
        error("missing_reference", path, f"Unknown {kind}: {key}")

    def refs(kind, keys: Iterable, path, plan=False):
        for key in keys:
            require(kind, key, path, plan)

    def dag(edges, path):
        visiting, visited = set(), set()

        def visit(key):
            if key in visiting:
                error("dependency_cycle", path, f"Dependency cycle at {key}")
                return
            if key in visited or key not in edges:
                return
            visiting.add(key)
            for dep in sorted(edges[key]):
                visit(dep)
            visiting.remove(key)
            visited.add(key)

        for key in sorted(edges):
            visit(key)

    if bundle.scene_plan.job_id != bundle.job_id:
        error("job_mismatch", "scene_plan.job_id", "Scene plan belongs to another job.")
    for group in ("sources", "engine_requests", "assets", "validation_requests", "validation_results",
                  "corrections", "correction_results"):
        for i, item in enumerate(getattr(bundle, group)):
            if item.job_id != bundle.job_id:
                error("job_mismatch", f"{group}[{i}].job_id", "Record belongs to another job.")

    for key, concept in concepts.items():
        path = f"concepts.{key}"
        refs("concept", concept.related_concepts + concept.prerequisites + concept.dependencies, path)
        refs("source", concept.resource_references, path)
        for objective in concept.learning_objectives:
            refs("concept", objective.target_concept_ids, path)
    dag({k: c.prerequisites + c.dependencies for k, c in concepts.items()}, "concepts")

    for key, strategy in strategies.items():
        path = f"strategies.{key}"
        refs("concept", strategy.concept_ids + strategy.prerequisite_ids, path)
        refs("objective", strategy.learning_objectives, path)
        refs("strategy", strategy.fallback_strategy_ids, path)
        steps = index(strategy.sequence, "step_id", path + ".sequence")
        for step in steps.values():
            refs("concept", step.concept_ids, path)
            if any(dep not in steps for dep in step.prerequisite_step_ids):
                error("missing_step", path, "Unknown teaching step prerequisite.")
        dag({k: s.prerequisite_step_ids for k, s in steps.items()}, path)
    dag({k: s.fallback_strategy_ids for k, s in strategies.items()}, "strategies")

    orders = [s.order for s in scenes.values() if s.order is not None]
    if any(n > 1 for n in Counter(orders).values()):
        error("duplicate_order", "scene_plan.scenes", "Scene order values must be unique when provided.")
    for key, scene in scenes.items():
        path = f"scene_plan.scenes.{key}"
        scope = "resolved" if scene.lifecycle == "resolved" else True
        refs("concept", scene.concept_ids, path, scope)
        refs("strategy", scene.strategy_ids, path, scope)
        refs("objective", scene.objective_ids, path, scope)
        refs("scene", scene.dependency_ids, path, scope)
        refs("asset", scene.source_asset_ids + [a for v in scene.visual_requirements for a in v.source_asset_ids], path, scope)
        if scene.timing.measurement_asset_id:
            require("asset", scene.timing.measurement_asset_id, path, scope)
            measured = assets.get(scene.timing.measurement_asset_id)
            if measured and (not measured.duration or measured.duration.duration_us != scene.timing.measured_duration_us):
                error("missing_measurement", path, "Scene duration must match its measurement asset.")
        if bundle.scene_plan.lifecycle == "resolved" and scene.lifecycle != "resolved":
            error("scene_lifecycle", path, "Resolved plan requires resolved scenes.")
        if scene.order is not None and any(
            dep in scenes and scenes[dep].order is not None and scenes[dep].order >= scene.order
            for dep in scene.dependency_ids
        ):
            error("scene_order", path, "A scene must follow its ordered dependencies.")
        for sid in scene.strategy_ids:
            if sid in strategies and not set(scene.concept_ids).intersection(strategies[sid].concept_ids):
                error("strategy_mismatch", path, "Scene and strategy have no common concept.")
        contributions = index(scene.contributions, "contribution_id", path + ".contributions")
        for contribution in contributions.values():
            engine, _, output = BINDINGS[contribution.capability]
            if (contribution.engine_id, contribution.output_kind) != (engine, output):
                error("capability_mismatch", path, "Contribution conflicts with capability contract.")
            for ref in contribution.input_refs:
                require("asset" if ref.startswith("asset_") else "concept", ref, path, scope)
            if any(dep not in contributions for dep in contribution.dependency_ids):
                error("missing_contribution", path, "Unknown contribution dependency.")
        dag({k: c.dependency_ids for k, c in contributions.items()}, path + ".contributions")
    dag({k: s.dependency_ids for k, s in scenes.items()}, "scene_plan.scenes")

    for key, request in requests.items():
        path = f"engine_requests.{key}"
        refs("scene", request.scene_ids, path)
        refs("concept", request.concept_ids, path)
        refs("asset", request.input_asset_ids, path)
        refs("request", request.dependency_request_ids, path)
        payload = request.payload
        if payload.kind == "references":
            refs("source", payload.source_ids, path)
        elif payload.kind == "subtitles" and payload.narration_asset_id:
            require("asset", payload.narration_asset_id, path)
        elif payload.kind == "timeline":
            require("timeline", payload.timeline_id, path)
        elif payload.kind == "correction":
            refs("issue", payload.issue_ids, path)
    dag({k: r.dependency_request_ids for k, r in requests.items()}, "engine_requests")

    for key, response in responses.items():
        path = f"engine_responses.{key}"
        if key not in requests:
            error("missing_request", path, "Response requires an existing request.")
            continue
        request = requests[key]
        if response.engine_id != request.engine_id:
            error("engine_mismatch", path, "Response engine differs from request.")
        if response.output and response.output.kind != request.output_kind:
            error("output_mismatch", path, "Response output differs from requested type.")
        if response.execution_metadata.attempt > request.constraints.max_attempts:
            error("attempt_limit", path, "Response exceeds request attempt limit.")
        refs("asset", response.asset_ids, path)
        for aid in response.asset_ids:
            if aid in assets:
                asset = assets[aid]
                if asset.producing_request_id != key or asset.producing_engine_id != response.engine_id:
                    error("producer_mismatch", path, "Output asset producer differs from response.")
                if request.output_kind == "asset" and asset.category not in ASSET_CATEGORIES.get(request.capability, set()):
                    error("asset_category", path, "Asset category differs from the requested capability.")
                if response.execution_metadata.synthetic != (asset.provenance.origin == "synthetic"):
                    error("synthetic_mismatch", path, "Synthetic output must be labelled on both records.")
        for vid in response.validation_evidence:
            if vid not in results:
                error("missing_validation", path, f"Unknown validation result: {vid}")
        if response.output and response.output.kind == "report":
            for vid in response.output.validation_ids:
                if vid not in results:
                    error("missing_validation", path, f"Unknown validation result: {vid}")
            refs("issue", response.output.issue_ids, path)

    for key, asset in assets.items():
        path = f"assets.{key}"
        if asset.scene_id:
            require("scene", asset.scene_id, path)
        if asset.source_id:
            require("source", asset.source_id, path)
        refs("asset", asset.dependency_asset_ids, path)
        if asset.duration:
            require("asset", asset.duration.evidence_asset_id, path)
        if asset.producing_request_id:
            rid = asset.producing_request_id
            if rid not in requests or requests[rid].engine_id != asset.producing_engine_id:
                error("producer_mismatch", path, "Asset producer request or engine is invalid.")
            elif rid not in responses or responses[rid].status != "succeeded" or key not in responses[rid].asset_ids:
                error("producer_mismatch", path, "Asset is not an output of its producer response.")
    dag({k: a.dependency_asset_ids for k, a in assets.items()}, "assets")

    for key, timeline in timelines.items():
        path = f"timelines.{key}"
        if timeline.scene_plan_id != bundle.scene_plan.plan_id:
            error("plan_mismatch", path, "Timeline refers to a different scene plan.")
        refs("scene", [b.scene_id for b in timeline.scene_bounds], path)
        refs("scene", [s for t in timeline.transitions for s in (t.from_scene_id, t.to_scene_id)], path)
        refs("asset", timeline.measurement_asset_ids, path)
        for track in timeline.tracks:
            for event in track.events:
                require("scene", event.scene_id, path)
                if event.asset_id:
                    require("asset", event.asset_id, path)
        if timeline.state == "measured":
            for aid in timeline.measurement_asset_ids:
                if aid in assets and assets[aid].duration is None:
                    error("missing_measurement", path, "Measurement asset requires measured duration.")

    for key, result in results.items():
        path = f"validation_results.{key}"
        if key not in validations:
            error("missing_validation_request", path, "Result requires a validation request.")
        elif (result.target, result.category) != (validations[key].target, validations[key].category):
            error("validation_mismatch", path, "Result target or category differs from request.")
    for key, request in validations.items():
        if request.after_correction_id:
            correction = corrections.get(request.after_correction_id)
            if not correction or correction.target != request.target:
                error("correction_target", f"validation_requests.{key}", "Follow-up must identify a correction of this target.")
    for key, correction in corrections.items():
        path = f"corrections.{key}"
        refs("issue", correction.issue_ids, path)
        for iid in correction.issue_ids:
            if iid in issues and correction.target not in issues[iid].affected:
                error("correction_target", path, "Issue does not affect the correction target.")
        if correction.previous_correction_id:
            previous = corrections.get(correction.previous_correction_id)
            if not previous or previous.target != correction.target or previous.attempt + 1 != correction.attempt or previous.max_attempts != correction.max_attempts:
                error("correction_history", path, "Invalid previous correction or attempt sequence.")
    for key, result in correction_results.items():
        path = f"correction_results.{key}"
        if key not in corrections:
            error("missing_correction", path, "Result requires a correction request.")
        elif result.status == "resolved":
            vid = result.followup_validation_id
            followup = results.get(vid)
            request = validations.get(vid)
            issue_categories = {issues[i].category for i in corrections[key].issue_ids if i in issues}
            if (not followup or not request or followup.state != "passed" or request.after_correction_id != key
                or followup.target != corrections[key].target or issue_categories != {followup.category}
                or corrections[key].target not in result.affected):
                error("followup_required", path, "Resolution requires a passing subsequent validation of the target.")

    for key, source in sources.items():
        if source.asset_id:
            require("asset", source.asset_id, f"sources.{key}")
            if source.asset_id in assets and assets[source.asset_id].source_id != key:
                error("source_mismatch", f"sources.{key}", "Source and asset references disagree.")

    for path, item in walk_models(bundle):
        if isinstance(item, SourceReference):
            require("source", item.source_id, path)
            source = sources.get(item.source_id)
            if source and item.locator:
                allowed = {"page": ("document",), "slide": ("document",), "lines": ("code",),
                           "image": ("image",)}
                if item.locator.kind in allowed and source.kind not in allowed[item.locator.kind]:
                    error("locator_kind", path, "Locator does not match source kind.")
                if item.locator.kind == "image":
                    require("asset", item.locator.asset_id, path)
        elif isinstance(item, TargetRef):
            if item.id not in targets[item.kind]:
                if item.kind == "engine_output" and item.id in requests:
                    error("unfinished_output", path, "Targeted engine output has no successful response.")
                else:
                    kind = "request" if item.kind == "engine_output" else item.kind
                    require(kind, item.id, path)
            elif item.kind == "engine_output" and targets[item.kind][item.id].status != "succeeded":
                error("unfinished_output", path, "Targeted engine output has not succeeded.")
        elif isinstance(item, Provenance):
            for ref in item.derived_from:
                require("asset" if ref.startswith("asset_") else "concept", ref, path)
    for kind, key in sorted(declared - used_declarations):
        error("unused_unresolved", "unresolved_references", f"Unused declaration: {kind} {key}")
    return sorted(errors, key=lambda e: (e.path, e.code, e.message))
