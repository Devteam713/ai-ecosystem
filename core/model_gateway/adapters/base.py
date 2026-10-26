"""Base adapter interface.

Adapters receive a ValidatedRequest and return an AdapterResponse.
They never log credentials, never persist content, and raise GatewayError
with typed codes on failure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.model_gateway.contracts import GatewayError, ValidatedRequest


@dataclass
class AdapterResponse:
    output: Any
    model_id: str
    latency_ms: float = 0.0
    # Token usage reported by the backend, when the backend reports it
    # (currently only the Anthropic adapter populates this). Never
    # fabricated; None means the backend did not report usage.
    usage: dict | None = None


class BaseAdapter:
    """Base class. Subclasses declare SUPPORTED_OPERATIONS and implement them."""

    SUPPORTED_OPERATIONS: frozenset = frozenset()

    def __init__(self, model_id: str, is_local: bool, capabilities=()) -> None:
        self.model_id = model_id
        self.is_local = is_local
        self.capabilities = tuple(capabilities)

    def supports(self, operation: str, required_capabilities=()) -> bool:
        return operation in self.SUPPORTED_OPERATIONS and set(
            required_capabilities
        ).issubset(set(self.capabilities))

    def call(self, request: ValidatedRequest) -> AdapterResponse:
        if request.operation == "generate":
            return self.generate(request)
        if request.operation == "embed":
            return self.embed(request)
        if request.operation == "rerank":
            return self.rerank(request)
        raise GatewayError("unsupported_operation", f"unsupported operation {request.operation!r}")

    def health(self, timeout_s: float = 5.0) -> dict:
        """Check the backend is up. Subclasses implement the real check."""
        raise GatewayError("unsupported_operation", "health check is not supported by this adapter")

    def generate(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError("unsupported_operation", "generate is not supported by this adapter")

    def embed(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError("unsupported_operation", "embed is not supported by this adapter")

    def rerank(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError("unsupported_operation", "rerank is not supported by this adapter")
