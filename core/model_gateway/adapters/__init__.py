"""Adapter package exports. No fake adapter exists in this package.

The gateway never fabricates model output: if no real backend is
configured or reachable, adapter construction or the call itself raises
``adapter_not_configured``. Deterministic behavior in tests comes from
local HTTP test servers under tests/ speaking the real backend
protocols — never from a fake adapter in product code.
"""

from core.model_gateway.adapters.anthropic import AnthropicAdapter
from core.model_gateway.adapters.base import AdapterResponse, BaseAdapter
from core.model_gateway.adapters.grok import GrokAdapter
from core.model_gateway.adapters.ollama import OllamaAdapter
from core.model_gateway.adapters.openai_compatible import OpenAICompatibleAdapter

__all__ = [
    "AdapterResponse",
    "AnthropicAdapter",
    "BaseAdapter",
    "GrokAdapter",
    "OllamaAdapter",
    "OpenAICompatibleAdapter",
]
