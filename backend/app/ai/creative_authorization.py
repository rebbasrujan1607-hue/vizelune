"""Optional operator grant for one exact source. Never controlled by API fields."""
import hashlib
import hmac
import json
import os
import stat
from pathlib import Path
from typing import Literal

from pydantic import Field

from ..contracts.common import Model
from ..core.input_limits import PROJECT_ROOT
from .contracts import SpendAuthorization
from .ledger import Ledger
from .service import SemanticService, live_enabled_from_environment, prepare


class CreativeGrant(Model):
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    request_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    approval_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    max_request_nanos: int = Field(strict=True, gt=0, le=20_000_000)
    variant: Literal["brief", "indexed", "universal", "generative"] = "brief"


def source_digest(explanation, instructions):
    data = json.dumps([explanation, instructions or ""], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def read_grant(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                or info.st_size > 16_384):
            raise ValueError("Creative grant must be a private local file")
        return CreativeGrant.model_validate_json(f.read(16_385))


def authorized_direction(data, snapshot):
    """Return a service and exact single use grant, or keep the job local."""
    path = os.getenv("VIZELUNE_CREATIVE_GRANT")
    if not path or not live_enabled_from_environment() or data.supporting:
        return None
    grant = read_grant(path)
    if not hmac.compare_digest(grant.source_digest, source_digest(data.explanation, data.instructions)):
        return None
    from ..intelligence.creative_service import (INSTRUCTIONS, INDEXED_INSTRUCTIONS, UNIVERSAL_INSTRUCTIONS,
                                                 direction_request, indexed_direction_request, universal_direction_request)
    from ..intelligence.general_direction import DirectorBrief, IndexedDirectorBrief
    from ..intelligence.universal_planner import UniversalDirectorBrief
    if grant.variant == "generative":
        from ..intelligence.creative_service import generative_direction_request
        from ..intelligence.visual_intelligence import GenerativeDirectorBrief
        if not grant.approval_id.startswith("universal_visual_") or grant.max_request_nanos > 5_000_000:
            raise ValueError("Generative grant exceeds the proposed scope")
        request, instructions = generative_direction_request(data, snapshot)
        contract = GenerativeDirectorBrief
    elif grant.variant == "universal":
        if not grant.approval_id.startswith("universal_visual_"):
            raise ValueError("Universal grant requires a phase scoped approval")
        request, contract, instructions = universal_direction_request(data, snapshot), UniversalDirectorBrief, UNIVERSAL_INSTRUCTIONS
    elif grant.variant == "indexed":
        if not grant.approval_id.startswith("creative_closure_"):
            raise ValueError("Indexed grant requires a phase scoped approval")
        request, contract, instructions = indexed_direction_request(data, snapshot), IndexedDirectorBrief, INDEXED_INSTRUCTIONS
    else:
        request, contract, instructions = direction_request(data, snapshot), DirectorBrief, INSTRUCTIONS
    quote, _, _ = prepare(request, output_type=contract, instructions=instructions)
    if quote.model != "gpt-6-luna" or not hmac.compare_digest(quote.request_digest, grant.request_digest):
        raise ValueError("Creative grant does not match the request")
    ledger_path = Path(os.getenv("VIZELUNE_AI_LEDGER_PATH", PROJECT_ROOT / "storage/ai_budget.sqlite3"))
    if not ledger_path.is_file() or ledger_path.is_symlink():
        raise ValueError("Existing budget ledger required")
    auth = SpendAuthorization(scope="cinematic_upgrade", approval_id=grant.approval_id,
        request_digest=grant.request_digest, max_request_nanos=grant.max_request_nanos)
    ledger = (Ledger(ledger_path, phase_budget=(("product_first_", "creative_closure_", "universal_visual_"), 20_000_000))
              if grant.variant in ("indexed", "universal", "generative") else Ledger(ledger_path))
    service = SemanticService(ledger, live_enabled=True)
    return (service, auth, grant.variant) if grant.variant != "brief" else (service, auth)
