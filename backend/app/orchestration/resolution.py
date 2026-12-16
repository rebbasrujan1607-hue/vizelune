"""Resolve an exact contract binding against the immutable capability snapshot."""
from ..contracts.engines import BINDINGS


def resolve_capability(request, snapshot):
    cap = request.capability
    entry = snapshot.entries.get(cap)
    rejected = sorted(k for k in snapshot.entries if k != cap)
    reasons = []
    if not entry or cap not in BINDINGS:
        reasons.append("Unregistered capability")
    elif (entry.engine_id != request.engine_id or entry.request_type != request.payload.kind
          or entry.response_type != request.output_kind or entry.contract_version != request.contract_version):
        reasons.append("Incompatible contract binding")
    elif not entry.available:
        reasons.append("Runtime dependencies unavailable")
    elif entry.maturity not in ("verified", "partial") or entry.paid:
        reasons.append("Capability is not approved for local execution")
    return {"selected": None if reasons else cap, "rationale": "; ".join(reasons) or
            "Exact engine, capability and contract binding; local runtime available",
            "rejected": rejected, "limitations": entry.limitations if entry else []}
