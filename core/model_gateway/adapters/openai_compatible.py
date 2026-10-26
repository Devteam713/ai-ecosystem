"""OpenAI-compatible adapter: real HTTP calls, stdlib urllib.

Endpoints (OpenAI-compatible API):
- generate: POST {base_url}/v1/chat/completions
- embed: POST {base_url}/v1/embeddings
- health: GET {base_url}/v1/models

This one implementation serves three deployment types:
- ``openai_compatible``: any third-party OpenAI-shaped backend. Base URL
  from deployment config or ``OPENAI_COMPATIBLE_BASE_URL``; Bearer key
  from ``OPENAI_COMPATIBLE_API_KEY`` only.
- ``openai``: OpenAI itself (base https://api.openai.com/v1). Bearer key
  from ``OPENAI_API_KEY`` (falling back to ``OPENAI_COMPATIBLE_API_KEY``
  for operators who already set it); embeddings supported.
- ``grok``: xAI's Grok API, which is OpenAI-shaped for chat and models
  (base https://api.x.ai/v1, key from ``XAI_API_KEY``). Grok is served
  by the thin ``GrokAdapter`` subclass in grok.py, which keeps this
  HTTP code but disables embeddings: xAI exposes no embeddings
  endpoint, so ``embed`` raises ``unsupported_operation`` there.

Keys come from environment variables ONLY. They are never hardcoded,
never stored in config files, never logged, and never included in
error messages. Missing key or base URL raises
``adapter_not_configured`` before any network use; a refused
connection (no backend listening) also raises ``adapter_not_configured``.

Rerank: no endpoint is assumed. ``rerank`` raises ``unsupported_operation``
— scores are never fabricated.

Error mapping: timeout -> adapter_timeout (retryable); non-2xx ->
adapter_error (retryable only for 429/5xx); malformed JSON / missing
fields -> adapter_error (not retryable).

No vendor SDK is used: the gateway speaks these providers' HTTP APIs
directly with urllib. The SDKs add dependency weight without changing
what the gateway can do for chat/embeddings, and the stdlib-only rule
for this repo stays intact.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from core.model_gateway.adapters.base import AdapterResponse, BaseAdapter
from core.model_gateway.contracts import GatewayError, ValidatedRequest


def _map_http_error(exc: urllib.error.HTTPError, backend: str) -> GatewayError:
    retryable = exc.code in (429, 500, 502, 503, 504)
    return GatewayError(
        "adapter_error",
        f"{backend} backend returned HTTP {exc.code}",
        retryable=retryable,
    )


def _map_url_error(exc: urllib.error.URLError, backend: str) -> GatewayError:
    reason = getattr(exc, "reason", None)
    if isinstance(reason, ConnectionRefusedError):
        return GatewayError(
            "adapter_not_configured",
            f"{backend} backend is not reachable at its configured base URL "
            "(connection refused; is the backend running?)",
        )
    return GatewayError("adapter_error", f"{backend} backend unreachable", retryable=True)


def _post_json(url: str, payload: dict, timeout_s: float, api_key: str, backend: str):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _map_http_error(exc, backend) from None
    except TimeoutError:
        raise GatewayError("adapter_timeout", f"{backend} backend timed out", retryable=True) from None
    except urllib.error.URLError as exc:
        raise _map_url_error(exc, backend) from None
    except (ValueError, UnicodeDecodeError):
        raise GatewayError("adapter_error", f"{backend} backend returned invalid JSON") from None


def _get_json(url: str, timeout_s: float, api_key: str, backend: str):
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _map_http_error(exc, backend) from None
    except TimeoutError:
        raise GatewayError("adapter_timeout", f"{backend} backend timed out", retryable=True) from None
    except urllib.error.URLError as exc:
        raise _map_url_error(exc, backend) from None
    except (ValueError, UnicodeDecodeError):
        raise GatewayError("adapter_error", f"{backend} backend returned invalid JSON") from None


class OpenAICompatibleAdapter(BaseAdapter):
    SUPPORTED_OPERATIONS = frozenset({"generate", "embed"})

    def __init__(
        self,
        model_id: str,
        base_url: str | None = None,
        is_local: bool = False,
        capabilities=(),
        *,
        key_env_vars: tuple = ("OPENAI_COMPATIBLE_API_KEY",),
        default_base_url: str = "",
        base_url_env_var: str | None = "OPENAI_COMPATIBLE_BASE_URL",
        backend_label: str = "compatible",
    ) -> None:
        super().__init__(model_id, is_local, capabilities)
        self._configured_base_url = base_url
        self._key_env_vars = tuple(key_env_vars)
        self._default_base_url = default_base_url
        self._base_url_env_var = base_url_env_var
        self._backend_label = backend_label

    def _base_url(self) -> str:
        raw = self._configured_base_url
        if not raw and self._base_url_env_var:
            raw = os.environ.get(self._base_url_env_var, "")
        if not raw:
            raw = self._default_base_url
        return (raw or "").rstrip("/")

    def _api_key(self) -> str:
        for env_var in self._key_env_vars:
            key = os.environ.get(env_var, "")
            if key:
                return key
        raise GatewayError(
            "adapter_not_configured",
            f"{self._key_env_vars[0]} is not set in the environment",
        )

    def _timeout_s(self, request: ValidatedRequest) -> float:
        return max(0.1, request.timeout_ms / 1000.0)

    def health(self, timeout_s: float = 5.0) -> dict:
        """Check the backend is up. Returns {"ok": True, "models": [...]}."""
        base_url = self._base_url()
        if not base_url:
            raise GatewayError(
                "adapter_not_configured",
                f"{self._backend_label} backend has no base URL configured",
            )
        api_key = self._api_key()
        data = _get_json(f"{base_url}/v1/models", timeout_s, api_key, self._backend_label)
        models = data.get("data", [])
        if not isinstance(models, list):
            raise GatewayError(
                "adapter_error", f"{self._backend_label} backend returned invalid models response"
            )
        return {"ok": True, "models": [m.get("id") for m in models if isinstance(m, dict)]}

    def generate(self, request: ValidatedRequest) -> AdapterResponse:
        base_url = self._base_url()
        if not base_url:
            raise GatewayError(
                "adapter_not_configured",
                f"{self._backend_label} backend has no base URL configured",
            )
        api_key = self._api_key()
        messages = [
            {"role": m.get("role", "user"), "content": m.get("content", "")}
            for m in request.messages
        ] or [{"role": "user", "content": request.payload.get("input", "")}]
        payload: dict = {"model": self.model_id, "messages": messages}
        if request.max_output_tokens is not None:
            payload["max_tokens"] = request.max_output_tokens
        data = _post_json(
            f"{base_url}/v1/chat/completions",
            payload,
            self._timeout_s(request),
            api_key,
            self._backend_label,
        )
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise GatewayError(
                "adapter_error", f"{self._backend_label} backend returned no content"
            ) from None
        if request.output_mode == "tool_calls":
            raw_calls = message.get("tool_calls") if isinstance(message, dict) else None
            if isinstance(raw_calls, list):
                calls = []
                for item in raw_calls:
                    if not isinstance(item, dict):
                        continue
                    fn = item.get("function", {})
                    args = fn.get("arguments", {}) if isinstance(fn, dict) else {}
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except ValueError:
                            raise GatewayError(
                                "adapter_error",
                                f"{self._backend_label} backend returned unparseable tool arguments",
                            ) from None
                    calls.append(
                        {"name": fn.get("name", "") if isinstance(fn, dict) else "", "arguments": args}
                    )
                return AdapterResponse(output=calls, model_id=self.model_id)
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise GatewayError(
                "adapter_error", f"{self._backend_label} backend returned no content"
            )
        return AdapterResponse(output=content, model_id=self.model_id)

    def embed(self, request: ValidatedRequest) -> AdapterResponse:
        base_url = self._base_url()
        if not base_url:
            raise GatewayError(
                "adapter_not_configured",
                f"{self._backend_label} backend has no base URL configured",
            )
        api_key = self._api_key()
        texts: list[str] = []
        if request.messages:
            texts = [m.get("content", "") for m in request.messages]
        elif isinstance(request.payload.get("texts"), list):
            texts = request.payload["texts"]
        elif isinstance(request.payload.get("input"), str):
            texts = [request.payload["input"]]
        else:
            texts = [""]
        data = _post_json(
            f"{base_url}/v1/embeddings",
            {"model": self.model_id, "input": texts},
            self._timeout_s(request),
            api_key,
            self._backend_label,
        )
        try:
            embeddings = [item["embedding"] for item in data["data"]]
        except (KeyError, TypeError):
            raise GatewayError(
                "adapter_error", f"{self._backend_label} backend returned no embeddings"
            ) from None
        return AdapterResponse(output=embeddings, model_id=self.model_id)

    def rerank(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError(
            "unsupported_operation",
            "rerank is not supported by this backend; scores are never fabricated",
        )
