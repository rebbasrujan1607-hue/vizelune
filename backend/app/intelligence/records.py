"""Create Phase 3 E21/E22 records for structural checks, never factual certification."""
import hashlib

from ..contracts.common import TargetRef
from ..contracts.validation import (CorrectionRequest, CorrectionResult, DetectedIssue, Evidence,
                                    ValidationRequest, ValidationResult)
from .knowledge import key


def ident(prefix, *parts):
    return prefix + "_" + hashlib.sha256(":".join(parts).encode()).hexdigest()[:20]


def records(job, blocks, selected, decision, findings, repaired):
    requests, results, corrections, corrected = [], [], [], []
    if not decision or not decision.bundle:
        return requests, results, corrections, corrected
    scenes = decision.bundle.scene_plan.scenes
    for block in blocks:
        cid = key("con", block)
        target = TargetRef(kind="concept", id=cid)
        sources = [block, *selected.get(block.start, [])]
        relevant = [s for s in scenes if cid in s.concept_ids]
        objective_rows = [r for r in decision.coverage if r.concept_id == cid]
        passed = (bool(relevant) and bool(objective_rows) and all(r.state == "planned" for r in objective_rows)
                  and not any(f.concept_id in (cid, "con_input") for f in findings)
                  and all(any(b.text in text for s in relevant for text in s.content_requirements) for b in sources))
        evidence = [Evidence(description="Source block checked against planned content.", source=b.reference()) for b in sources]
        criterion = {"category": "concept_coverage", "criterion": "Preserve source blocks and plan mapped objectives."}
        if cid in repaired:
            issue_id = ident("issue", cid, "mapping")
            requests.append(ValidationRequest(contract_version="1.0.0", validation_id=ident("val", cid, "before"),
                job_id=job, target=target, category="concept_coverage", criteria=[criterion], trace_id=ident("trace", cid)))
            results.append(ValidationResult(contract_version="1.0.0", validation_id=ident("val", cid, "before"),
                job_id=job, target=target, category="concept_coverage", state="failed", evidence=evidence,
                issues=[DetectedIssue(issue_id=issue_id, category="concept_coverage", severity="error",
                                      description="Exact source mapping was missing.", affected=[target], evidence=evidence)]))
            corrections.append(CorrectionRequest(contract_version="1.0.0", correction_id=ident("corr", cid), job_id=job,
                target=target, issue_ids=[issue_id], requested_change="Restore the exact source mapping.",
                attempt=1, max_attempts=1))
        validation_id = ident("val", cid, "after")
        requests.append(ValidationRequest(contract_version="1.0.0", validation_id=validation_id, job_id=job,
            target=target, category="concept_coverage", criteria=[criterion], trace_id=ident("trace", cid),
            after_correction_id=ident("corr", cid) if cid in repaired else None))
        issues = [] if passed else [DetectedIssue(issue_id=ident("issue", cid, "review"), category="concept_coverage",
            severity="error", description="Source coverage or unresolved requirements need review.", affected=[target], evidence=evidence)]
        results.append(ValidationResult(contract_version="1.0.0", validation_id=validation_id, job_id=job,
            target=target, category="concept_coverage", state="passed" if passed else "failed", evidence=evidence,
            issues=issues, limitations=["Structural coverage only; factual and educational correctness are unverified."]))
        if cid in repaired:
            corrected.append(CorrectionResult(contract_version="1.0.0", correction_id=ident("corr", cid), job_id=job,
                status="resolved" if passed else "unresolved", affected=[target], evidence=evidence,
                followup_validation_id=validation_id))
    return requests, results, corrections, corrected
