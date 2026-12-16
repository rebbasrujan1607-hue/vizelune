"""Retry and recovery decisions use categories, never raw exception messages."""
from .executor import TaskFailure

RETRYABLE = {"transient"}


def can_retry(category, attempt, task, limits, registration):
    return (category in RETRYABLE and category in registration.retryable
            and attempt < min(task.max_attempts, limits.attempts, registration.max_attempts))


def classify(exc):
    return exc.category if isinstance(exc, TaskFailure) else "engine"
