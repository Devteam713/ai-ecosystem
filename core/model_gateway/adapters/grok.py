"""Grok (xAI) adapter: thin subclass of the OpenAI-compatible adapter.

xAI's API is OpenAI-shaped for the operations the gateway uses:
- generate: POST {base_url}/v1/chat/completions
- health: GET {base_url}/v1/models
- base: https://api.x.ai/v1 (overridable via deployment config)
- Bearer key from ``XAI_API_KEY`` in the environment only.

The one difference is embeddings: xAI exposes no embeddings endpoint,
so ``embed`` raises ``unsupported_operation`` — vectors are never
fabricated. All HTTP, parsing, and error mapping live in
``openai_compatible.py``; this file only fixes the Grok defaults and
removes the embed operation.
"""

from __future__ import annotations

from core.model_gateway.adapters.base import AdapterResponse
from core.model_gateway.adapters.openai_compatible import OpenAICompatibleAdapter
from core.model_gateway.contracts import GatewayError, ValidatedRequest


class GrokAdapter(OpenAICompatibleAdapter):
    SUPPORTED_OPERATIONS = frozenset({"generate"})

    def __init__(
        self,
        model_id: str,
        base_url: str | None = None,
        is_local: bool = False,
        capabilities=(),
    ) -> None:
        super().__init__(
            model_id,
            base_url,
            is_local,
            capabilities,
            key_env_vars=("XAI_API_KEY",),
            default_base_url="https://api.x.ai/v1",
            base_url_env_var=None,
            backend_label="grok",
        )

    def embed(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError(
            "unsupported_operation",
            "grok backend exposes no embeddings endpoint; vectors are never fabricated",
        )
