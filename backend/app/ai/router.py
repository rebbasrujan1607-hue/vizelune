from dataclasses import dataclass

from .contracts import ENGINE_FOR_TASK, SemanticRequest, SpendAuthorization
from .errors import AIError
from .pricing import ModelId


@dataclass(frozen=True)
class Route:
    engine: str
    model: ModelId | None
    reason: str


def route(request: SemanticRequest, authorization: SpendAuthorization | None = None) -> Route:
    engine = ENGINE_FOR_TASK[request.task]
    if request.local_supported:
        return Route(engine, None, "local_capability_available")
    if not request.justification.strip():
        raise AIError("semantic_justification_required")
    model = request.model or ("gpt-6.1-terra" if request.advanced else "gpt-6-luna")
    if model == "gpt-6.2-sol" and not (authorization and authorization.allow_sol):
        raise AIError("sol_not_authorized")
    return Route(engine, model, "explicit_semantic_task")
