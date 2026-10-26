"""Anthropic (Claude) adapter: real HTTP calls, stdlib urllib.

This is NOT OpenAI-shaped, so it has its own implementation. It speaks
Anthropic's native Messages API:
- generate: POST {base_url}/v1/messages with an ``x-api-key`` header
  and an ``anthropic-version`` header (2023-06-01). The request uses a
  separate top-level ``system`` field plus a ``messages`` list of
  user/assistant turns; ``max_tokens`` is required by the API and comes
  from the request's ``max_output_tokens`` (generate requests always
  carry it; a 1024 fallback applies if it is somehow absent).
- Response content blocks are parsed structurally: ``text`` blocks
  concatenate into the text output; ``tool_use`` blocks map to the
  gateway's tool-call shape (``{"name", "arguments"}``). The
  ``usage`` block (``input_tokens``/``output_tokens``) is carried on
  the response when present, never invented.
- No embeddings endpoint and no models-list endpoint exist, so
  ``embed`` AND ``health`` raise ``unsupported_operation``. Health is
  deliberately NOT faked against some other endpoint: there is no
  Anthropic endpoint that lists models, and claiming health from an
  unrelated call would misrepresent the backend.

Bearer-style key: ``ANTHROPIC_API_KEY`` from the environment ONLY.
Never hardcoded, never in configs, never logged, never in errors.

Rerank raises ``unsupported_operation`` — scores are never fabricated.

Error mapping (same conventions as the other adapters): connection
refused -> adapter_not_configured (non-retryable); timeout ->
adapter_timeout (retryable); non-2xx -> adapter_error (retryable only
for 429/5xx, so 401/403 auth failures are non-retryable); malformed
JSON / missing fields -> adapter_error (non-retryable).

No vendor SDK is used: the gateway speaks the Messages API directly
with urllib, keeping the repo stdlib-only.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from core.model_gateway.adapters.base import AdapterResponse, BaseAdapter
from core.model_gateway.contracts import GatewayError, ValidatedRequest

ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_BASE_URL = "https://api.anthropic.com"


def _map_http_error(exc: urllib.error.HTTPError) -> GatewayError:
    retryable = exc.code in (429, 500, 502, 503, 504)
    return GatewayError(
        "adapter_error",
        f"anthropic backend returned HTTP {exc.code}",
        retryable=retryable,
    )


def _map_url_error(exc: urllib.error.URLError) -> GatewayError:
    reason = getattr(exc, "reason", None)
    if isinstance(reason, ConnectionRefusedError):
        return GatewayError(
            "adapter_not_configured",
            "anthropic backend is not reachable at its configured base URL "
            "(connection refused; is the backend running?)",
        )
    return GatewayError("adapter_error", "anthropic backend unreachable", retryable=True)


def _post_json(url: str, payload: dict, timeout_s: float, api_key: str):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _map_http_error(exc) from None
    except TimeoutError:
        raise GatewayError("adapter_timeout", "anthropic backend timed out", retryable=True) from None
    except urllib.error.URLError as exc:
        raise _map_url_error(exc) from None
    except (ValueError, UnicodeDecodeError):
        raise GatewayError("adapter_error", "anthropic backend returned invalid JSON") from None


class AnthropicAdapter(BaseAdapter):
    SUPPORTED_OPERATIONS = frozenset({"generate"})

    def __init__(
        self,
        model_id: str,
        base_url: str | None = None,
        is_local: bool = False,
        capabilities=(),
    ) -> None:
        super().__init__(model_id, is_local, capabilities)
        self._configured_base_url = base_url

    def _base_url(self) -> str:
        raw = (
            self._configured_base_url
            or os.environ.get("ANTHROPIC_BASE_URL", "")
            or DEFAULT_BASE_URL
        )
        return raw.rstrip("/")

    def _api_key(self) -> str:
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise GatewayError(
                "adapter_not_configured",
                "ANTHROPIC_API_KEY is not set in the environment",
            )
        return key

    def _timeout_s(self, request: ValidatedRequest) -> float:
        return max(0.1, request.timeout_ms / 1000.0)

    def _build_payload(self, request: ValidatedRequest) -> dict:
        """Split system turns out of messages; map other roles to user/assistant.

        Anthropic accepts only user/assistant roles in ``messages`` and a
        separate top-level ``system`` field. Unknown roles map to user
        rather than being dropped, so no caller content silently vanishes.
        """
        system_parts: list[str] = []
        messages: list[dict] = []
        source = list(request.messages) or (
            [{"role": "user", "content": request.payload.get("input", "")}]
            if request.payload.get("input") is not None
            else []
        )
        for message in source:
            role = message.get("role", "user")
            content = message.get("content", "")
            if role == "system":
                system_parts.append(content)
            elif role == "assistant":
                messages.append({"role": "assistant", "content": content})
            else:
                messages.append({"role": "user", "content": content})
        if not messages:
            messages = [{"role": "user", "content": ""}]
        payload: dict = {
            "model": self.model_id,
            "max_tokens": request.max_output_tokens or 1024,
            "messages": messages,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)
        return payload

    def _parse_usage(self, data: dict) -> dict | None:
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return None
        mapped = {}
        for key in ("input_tokens", "output_tokens"):
            value = usage.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                mapped[key] = value
        return mapped or None

    def health(self, timeout_s: float = 5.0) -> dict:
        raise GatewayError(
            "unsupported_operation",
            "anthropic backend exposes no models-list endpoint; "
            "health is not faked against an unrelated endpoint",
        )

    def generate(self, request: ValidatedRequest) -> AdapterResponse:
        api_key = self._api_key()
        payload = self._build_payload(request)
        data = _post_json(
            f"{self._base_url()}/v1/messages",
            payload,
            self._timeout_s(request),
            api_key,
        )
        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise GatewayError("adapter_error", "anthropic backend returned no content")
        usage = self._parse_usage(data)
        if request.output_mode == "tool_calls":
            calls = []
            for block in blocks:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                arguments = block.get("input", {})
                if not isinstance(arguments, dict):
                    raise GatewayError(
                        "adapter_error",
                        "anthropic backend returned non-object tool arguments",
                    )
                calls.append({"name": block.get("name", ""), "arguments": arguments})
            return AdapterResponse(output=calls, model_id=self.model_id, usage=usage)
        texts = [
            block.get("text", "")
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if not texts:
            raise GatewayError("adapter_error", "anthropic backend returned no text content")
        return AdapterResponse(
            output="".join(texts), model_id=self.model_id, usage=usage
        )

    def embed(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError(
            "unsupported_operation",
            "anthropic backend exposes no embeddings endpoint; vectors are never fabricated",
        )

    def rerank(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError(
            "unsupported_operation",
            "rerank is not supported by the anthropic backend; scores are never fabricated",
        )
