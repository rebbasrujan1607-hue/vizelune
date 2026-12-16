"""Create planned Phase 3 scenes and strategies; no execution evidence is invented."""
import hashlib

from ..contracts.common import Coverage
from ..contracts.engines import BINDINGS
from ..contracts.scenes import (
    Contribution, NarrationRequirement, ScenePlan, SceneSpec, SceneTiming, SubtitleRequirement, VisualRequirement,
)
from ..contracts.strategies import ExplanationStrategy, TeachingStep


def ident(prefix, *parts):
    digest = hashlib.sha256("\x1f".join(str(p) for p in parts).encode()).hexdigest()[:20]
    return prefix + "_" + digest


VISUAL = {"animation": "animation", "diagram": "diagram", "flowchart": "diagram",
          "mind_map": "diagram", "graph": "graph", "source_illustration": "source",
          "comparison_table": "text"}


def build(job, order, deps, concepts, structures, decisions, parts_by_id, policy, instructions, language):
    strategies, scenes, scene_map = [], [], {}
    last = {}
    batches = []
    for cid in order:
        d, c, st = decisions[cid], concepts[cid], structures[cid]
        parts = parts_by_id[cid]
        scene_map[cid] = [[] for _ in parts]
        valid_parts = [(i, p) for i, p in enumerate(parts) if p.objective_ids]
        if not d.selected or not valid_parts:
            continue
        if d.complexity.level == "advanced" or (d.complexity.level == "intermediate" and len(valid_parts) >= 3):
            chunks = [[p] for p in valid_parts]
        else:
            chunks = [valid_parts]
        bounded = []
        for chunk in chunks:
            current, size = [], 0
            for part in chunk:
                if current and size + len(part[1].text) > 4000:
                    bounded.append(current)
                    current, size = [], 0
                current.append(part)
                size += len(part[1].text)
            if current:
                bounded.append(current)
        chunks = bounded
        for chunk in chunks:
            if (len(chunks) == 1 and len(chunk) == 1 and batches and st.group
                    and structures[batches[-1][0][0]].group == st.group
                    and sum(len(p.text) for _, chunk_ in batches[-1] for _, p in chunk_)
                        + sum(len(p.text) for _, p in chunk) <= 4000
                    and d.complexity.level == "introductory"
                    and all(decisions[x[0]].complexity.level == "introductory"
                            and x[0] not in deps[cid] and cid not in deps[x[0]]
                            and set(structures[x[0]].required_operations) == set(st.required_operations)
                            and decisions[x[0]].selected == d.selected for x in batches[-1])):
                batches[-1].append((cid, chunk))
            else:
                batches.append([(cid, chunk)])
    for batch in batches:
        cids = [cid for cid, _ in batch]
        sid = ident("scene", job, *cids, len(scenes))
        objectives = sorted({oid for _, chunk in batch for _, p in chunk for oid in p.objective_ids})
        strategy_ids, operations, visuals, assets, texts = [], set(), [], set(), []
        for cid, chunk in batch:
            d, st = decisions[cid], structures[cid]
            strat_id = ident("str", job, cid)
            if strat_id not in strategy_ids:
                strategy_ids.append(strat_id)
            all_objectives = sorted({oid for p in parts_by_id[cid] for oid in p.objective_ids})
            if not any(s.strategy_id == strat_id for s in strategies):
                selected = d.selected
                strategy_ops = sorted({op for m in selected for op in policy.methods[m].operations}
                                      | {m.operation for m in d.matches if m.usable and
                                         m.operation in st.required_operations})
                caps = sorted({policy.operations[op].capability for op in strategy_ops if policy.operations[op].capability})
                strategies.append(ExplanationStrategy(
                    contract_version="1.0.0", strategy_id=strat_id, concept_ids=[cid],
                    learning_objectives=all_objectives, methods=selected,
                    rationale="; ".join(d.rationale), explanation_requirements=[p.text for p in parts_by_id[cid]] or ["Explain supplied objectives"],
                    visualization_requirements=sorted({policy.operations[op].capability for op in strategy_ops
                                                       if op in {"diagram", "numeric_graph", "animation", "mind_map", "source_image"}
                                                       and policy.operations[op].capability}),
                    engine_requirements=caps, prerequisite_ids=sorted(deps[cid]),
                    sequence=[TeachingStep(step_id=ident("step", job, cid), purpose="Explain " + concepts[cid].title,
                                           concept_ids=[cid], methods=selected,
                                           content_requirements=[p.text for p in parts_by_id[cid]])],
                    coverage=Coverage(required=concepts[cid].coverage.required,
                                      minimum_objectives=concepts[cid].coverage.minimum_objectives),
                    instruction_references=instructions.sources,
                ))
            selected_ops = {op for m in d.selected for op in policy.methods[m].operations}
            selected_ops |= {m.operation for m in d.matches if m.usable and m.operation in st.required_operations}
            operations |= selected_ops
            assets.update(st.source_asset_ids)
            texts.extend(p.text for _, p in chunk)
            for i, _ in chunk:
                scene_map[cid][i].append(sid)
            for m in d.selected:
                if m in VISUAL:
                    visuals.append(VisualRequirement(kind=VISUAL[m], description=f"Explain {concepts[cid].title} using {m}",
                                                     source_asset_ids=st.source_asset_ids if m == "source_illustration" else []))
        # Optional narration and estimated subtitles only when available and within budget.
        matches = {m.operation: m for cid in cids for m in decisions[cid].matches}
        if ("local_narration" in matches and matches["local_narration"].usable
                and "estimated_subtitles" in matches and matches["estimated_subtitles"].usable):
            optional = {"local_narration", "estimated_subtitles"}
            existing = {policy.operations[op].capability for op in operations | optional}
            if len(existing) <= instructions.max_contributions:
                operations |= optional
        capabilities = sorted({policy.operations[op].capability for op in operations if policy.operations[op].capability})
        required_caps = {policy.operations[op].capability for cid in cids
                         for op in structures[cid].required_operations if policy.operations[op].capability}
        contrib_ids = {cap: ident("contrib", sid, cap) for cap in capabilities}
        contributions = []
        for cap in capabilities:
            engine, _, output = BINDINGS[cap]
            dependency = []
            for prior, later in (("code_analysis", "code_trace"), ("math_calculation", "graph_specification"),
                                 ("narration_specification", "subtitle_specification")):
                if cap == later and prior in contrib_ids:
                    dependency.append(contrib_ids[prior])
            contributions.append(Contribution(contribution_id=contrib_ids[cap], engine_id=engine,
                                              capability=cap, input_refs=cids + sorted(assets),
                                              output_kind=output, required=cap in required_caps or cap not in {
                                                  "narration_specification", "subtitle_specification"
                                              }, dependency_ids=dependency))
        previous = {last[dep] for cid in cids for dep in deps[cid] if dep in last}
        previous.update(last[cid] for cid in cids if cid in last)
        scenes.append(SceneSpec(contract_version="1.0.0", scene_id=sid, concept_ids=cids,
                                strategy_ids=strategy_ids, objective_ids=objectives,
                                purpose="Explain " + ", ".join(concepts[cid].title for cid in cids),
                                content_requirements=texts, visual_requirements=visuals,
                                narration=NarrationRequirement(language=language, content_requirements=texts)
                                if "narration_specification" in capabilities else None,
                                subtitles=SubtitleRequirement(language=language)
                                if "subtitle_specification" in capabilities else None,
                                contributions=contributions, source_asset_ids=sorted(assets),
                                dependency_ids=sorted(previous), order=len(scenes), timing=SceneTiming(),
                                validation_requirements=[{"category": "concept_coverage",
                                                          "criterion": "Check planned objective and content coverage"}],
                                lifecycle="planned"))
        for cid in cids:
            last[cid] = sid
    scene_plan = ScenePlan(contract_version="1.0.0", plan_id=ident("plan", job), job_id=job,
                           lifecycle="draft", scenes=scenes) if scenes else None
    return strategies, scene_plan, scene_map
