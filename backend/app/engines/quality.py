"""E21 deterministic checks. Criteria are explicit and never infer factual truth."""
from uuid import uuid4

from ..contracts.timelines import TimelineSpec
from ..contracts.validation import DetectedIssue, Evidence, ValidationResult
from .common import ExperimentError, run
from .inputs import open_image
from .media import probe, wav_duration
from .technical import DigitalAdapter, _expression


def degree(node, depth=0):
    if depth > 6 or not isinstance(node, (list, tuple)) or not node:
        raise ExperimentError("Invalid polynomial")
    op, *args = node
    if op in {"int", "symbol"}:
        return 1 if op == "symbol" else 0
    if op == "add":
        return max(degree(a, depth+1) for a in args)
    if op == "mul":
        return sum(degree(a, depth+1) for a in args)
    if op == "pow" and type(args[1]) is int and 0 <= args[1] <= 4:
        return degree(args[0], depth+1)*args[1]
    raise ExperimentError("Unsupported polynomial")


def validate(request, context, checks, category):
    """Checks are developer-supplied (kind, actual, expected) triples."""
    def operation(req, ctx, publish):
        if not checks or len(checks) > 100:
            raise ExperimentError("Invalid check count")
        if any(c.category != category for c in req.payload.criteria):
            raise ExperimentError("Validation category differs from requested criteria")
        evidence, issues, results = [], [], []
        for kind, actual, expected in checks:
            if kind == "equal":
                passed = type(actual) is type(expected) and actual == expected
            elif kind == "math_equal":
                import sympy as sym
                if max(degree(actual), degree(expected)) > 8:
                    raise ExperimentError("Polynomial degree exceeds limit")
                passed = sym.expand(_expression(actual)-_expression(expected)) == 0
            elif kind == "gate_table":
                passed = DigitalAdapter().truth_table(expected) == actual
            elif kind == "counter":
                bits, states = actual
                if not 1 <= bits <= 8 or len(states) > 256:
                    raise ExperimentError("Counter check exceeds limits")
                passed = all(state == ((i+expected) % (1 << bits)) for i, state in enumerate(states))
            elif kind == "subtitle_intervals":
                previous = 0
                passed = True
                for cue in actual:
                    if not previous <= cue["start_us"] < cue["end_us"] <= expected:
                        passed = False
                    previous = cue["end_us"]
            elif kind == "required_ids":
                passed = set(expected) <= set(actual)
            elif kind == "source_refs":
                passed = all(ref["source_id"] in expected for ref in actual)
            elif kind == "asset":
                try:
                    ctx.source(actual)
                    passed = True
                except ExperimentError:
                    passed = False
            elif kind == "image_size":
                with open_image(ctx.source(actual)) as image:
                    passed = [image.width, image.height] == expected
            elif kind == "audio_duration":
                passed = abs(wav_duration(ctx.source(actual))-expected) <= 1000
            elif kind == "media_stream":
                info = probe(ctx.source(actual))
                passed = any(s["codec_type"] == expected for s in info["streams"])
            elif kind == "signature":
                with ctx.source(actual).open("rb") as stream:
                    header = stream.read(16)
                signatures = {"pdf": header.startswith(b"%PDF-"), "png": header.startswith(b"\x89PNG\r\n\x1a\n"),
                              "wav": header[:4] == b"RIFF" and header[8:12] == b"WAVE",
                              "mp4": header[4:8] == b"ftyp"}
                passed = signatures.get(expected, False)
            elif kind == "timeline":
                TimelineSpec.model_validate(actual)
                passed = True
            else:
                results.append({"check": kind, "state": "not_evaluated"})
                continue
            results.append({"check": kind, "state": "passed" if passed else "failed"})
            item = Evidence(description=f"Deterministic {kind} check: {'passed' if passed else 'failed'}",
                            request_id=req.request_id)
            evidence.append(item)
            if not passed:
                issues.append(DetectedIssue(issue_id="issue_"+uuid4().hex, category=category,
                                            severity="error", description=f"{kind} check failed",
                                            affected=[req.payload.target], evidence=[item]))
        state = "failed" if issues else ("inconclusive" if any(r["state"] == "not_evaluated" for r in results) else "passed")
        report = ValidationResult(contract_version="1.0.0", validation_id="val_"+uuid4().hex,
                                  job_id=req.job_id, target=req.payload.target, category=category,
                                  state=state, evidence=evidence, issues=issues,
                                  limitations=["Only the supplied deterministic checks were evaluated; factual and educational correctness are not established."])
        return {"report": report.model_dump(mode="json"), "checks": results}
    return run(request, context, "validation_report", operation)
