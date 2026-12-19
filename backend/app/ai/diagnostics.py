"""Allowlisted provider failure metadata; never retain request or response payloads."""
import re


SAFE_ERROR_TYPES = frozenset({
    "api_error", "authentication_error", "insufficient_quota", "invalid_request_error",
    "not_found_error", "permission_error", "rate_limit_error", "request_timeout", "server_error",
})
SAFE_ERROR_CODES = frozenset({
    "billing_hard_limit_reached", "context_length_exceeded", "insufficient_quota",
    "invalid_api_key", "invalid_prompt", "invalid_request_error", "model_not_found",
    "organization_deactivated", "overloaded", "rate_limit_exceeded", "request_timeout",
    "server_error", "unsupported_parameter", "upstream_failure",
})
SAFE_EXCEPTION_CATEGORIES = frozenset({
    "APIConnectionError", "APIResponseValidationError", "APIStatusError", "APITimeoutError",
    "AuthenticationError", "BadRequestError", "ConflictError", "InternalServerError",
    "NotFoundError", "OpenAIError", "PermissionDeniedError", "RateLimitError",
    "UnprocessableEntityError",
})
_REQUEST_ID = re.compile(r"req_[A-Za-z0-9_-]{1,124}")


def from_sdk_exception(exc):
    """Extract only allowlisted identifiers and numeric status from an SDK exception."""
    result = {}
    category = type(exc).__name__
    if category in SAFE_EXCEPTION_CATEGORIES:
        result["sdk_exception_category"] = category
    status = getattr(exc, "status_code", None)
    if type(status) is int and 100 <= status <= 599:
        result["provider_status"] = status
    request_id = getattr(exc, "request_id", None)
    if isinstance(request_id, str) and _REQUEST_ID.fullmatch(request_id):
        result["provider_request_id"] = request_id
    body = getattr(exc, "body", None)
    error = body.get("error", body) if isinstance(body, dict) else None
    if isinstance(error, dict):
        error_type, error_code = error.get("type"), error.get("code")
        if error_type in SAFE_ERROR_TYPES:
            result["provider_error_type"] = error_type
        if error_code in SAFE_ERROR_CODES:
            result["provider_error_code"] = error_code
    return result


def sanitize(values):
    """Enforce the same allowlist at the durable ledger boundary."""
    values = values if isinstance(values, dict) else {}
    result = {}
    status = values.get("provider_status")
    if type(status) is int and 100 <= status <= 599:
        result["provider_status"] = status
    for key, allowed in (("provider_error_type", SAFE_ERROR_TYPES),
                         ("provider_error_code", SAFE_ERROR_CODES),
                         ("sdk_exception_category", SAFE_EXCEPTION_CATEGORIES)):
        value = values.get(key)
        if isinstance(value, str) and value in allowed:
            result[key] = value
    request_id = values.get("provider_request_id")
    if isinstance(request_id, str) and _REQUEST_ID.fullmatch(request_id):
        result["provider_request_id"] = request_id
    return result
