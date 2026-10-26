"""Retry / failover / escalation budgets.

Total attempts (initial + retries + failover) never exceed
``max_inference_attempts``. Only retryable adapter errors are retried;
validation, policy, queue, and response errors fail fast. When a
retryable error exhausts the budget, the failure is reported as
``max_attempts_exceeded`` (the last error code is kept in the message
without any request content).
"""

from __future__ import annotations

from core.model_gateway.contracts import GatewayError

_RETRYABLE_CODES = {"adapter_error", "adapter_timeout", "upstream_timeout"}


def is_retryable(error: Exception) -> bool:
    return (
        isinstance(error, GatewayError)
        and error.retryable
        and error.code in _RETRYABLE_CODES
    )


class AttemptBudget:
    """Counts attempts against a fixed cap."""

    def __init__(self, max_attempts: int) -> None:
        if not isinstance(max_attempts, int) or max_attempts < 1:
            raise ValueError("max_attempts must be an integer >= 1")
        self.max_attempts = max_attempts
        self.used = 0

    @property
    def remaining(self) -> int:
        return max(0, self.max_attempts - self.used)

    def consume(self) -> int:
        """Reserve one attempt. Returns its 1-based number."""
        if self.used >= self.max_attempts:
            raise GatewayError("max_attempts_exceeded", "inference attempt budget exceeded")
        self.used += 1
        return self.used


def run_with_retries(operation, max_attempts: int):
    """Run ``operation(attempt_number)`` within the attempt budget.

    Retries only retryable errors. Non-retryable errors propagate
    immediately. If retryable errors exhaust the budget, raises
    ``max_attempts_exceeded``.
    """
    budget = AttemptBudget(max_attempts)
    last_error: GatewayError | None = None
    while True:
        attempt = budget.consume()
        try:
            return operation(attempt)
        except GatewayError as error:
            if not is_retryable(error):
                raise
            last_error = error
            if budget.remaining <= 0:
                raise GatewayError(
                    "max_attempts_exceeded",
                    f"inference attempt budget exceeded after retryable failure ({error.code})",
                ) from None
