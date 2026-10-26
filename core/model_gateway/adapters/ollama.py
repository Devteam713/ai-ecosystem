"""Ollama adapter: real HTTP calls, stdlib urllib, localhost default.

Endpoints (Ollama API):
- generate: POST {base_url}/api/chat with {"model", "messages", "stream": false}
  Response: {"message": {"content": ...}} (a bare "response" field is also
  accepted for chat-compatible servers).
- embed: POST {base_url}/api/embeddings with {"model", "prompt"}
  Response: {"embedding": [...]}.
- health: GET {base_url}/api/tags.

Error mapping (all typed GatewayError, never raw tracebacks):
- connection refused (no backend listening) -> adapter_not_configured,
  NOT retryable: retrying cannot conjure a backend.
- timeout -> adapter_timeout, retryable.
- non-2xx HTTP -> adapter_error, retryable only for 429/5xx.
- malformed JSON / missing fields -> adapter_error, not retryable.
- rerank -> unsupported_operation: Ollama exposes no rerank endpoint,
  so scores are never fabricated.

Default base http://localhost:11434, overridable via deployment config
or the OLLAMA_BASE_URL environment variable. No API key exists for
Ollama. Live-backend behavior is verified only where a backend actually
runs; see tests/helpers/servers.py for the protocol test servers.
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
        "adapter_error", f"{backend} backend returned HTTP {exc.code}", retryable=retryable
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


def _post_json(url: str, payload: dict, timeout_s: float, backend: str):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _map_http_error(exc, backend) from None
    except TimeoutError as exc:
        raise GatewayError("adapter_timeout", f"{backend} backend timed out", retryable=True) from exc
    except urllib.error.URLError as exc:
        raise _map_url_error(exc, backend) from None
    except (ValueError, UnicodeDecodeError) as exc:
        raise GatewayError("adapter_error", f"{backend} backend returned invalid JSON") from exc


def _get_json(url: str, timeout_s: float, backend: str):
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _map_http_error(exc, backend) from None
    except TimeoutError as exc:
        raise GatewayError("adapter_timeout", f"{backend} backend timed out", retryable=True) from exc
    except urllib.error.URLError as exc:
        raise _map_url_error(exc, backend) from None
    except (ValueError, UnicodeDecodeError) as exc:
        raise GatewayError("adapter_error", f"{backend} backend returned invalid JSON") from exc


class OllamaAdapter(BaseAdapter):
    SUPPORTED_OPERATIONS = frozenset({"generate", "embed"})

    def __init__(self, model_id: str, base_url: str | None = None, is_local: bool = True, capabilities=()) -> None:
        super().__init__(model_id, is_local, capabilities)
        raw = base_url or os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        self.base_url = raw.rstrip("/")

    def _timeout_s(self, request: ValidatedRequest) -> float:
        return max(0.1, request.timeout_ms / 1000.0)

    def health(self, timeout_s: float = 5.0) -> dict:
        """Check the backend is up. Returns {"ok": True, "models": [...]}."""
        data = _get_json(f"{self.base_url}/api/tags", timeout_s, "ollama")
        models = data.get("models", [])
        if not isinstance(models, list):
            raise GatewayError("adapter_error", "ollama backend returned invalid tags response")
        return {"ok": True, "models": [m.get("name") for m in models if isinstance(m, dict)]}

    def generate(self, request: ValidatedRequest) -> AdapterResponse:
        messages = [
            {"role": m.get("role", "user"), "content": m.get("content", "")}
            for m in request.messages
        ] or [{"role": "user", "content": request.payload.get("input", "")}]
        payload: dict = {"model": self.model_id, "messages": messages, "stream": False}
        if request.max_output_tokens is not None:
            payload["options"] = {"num_predict": request.max_output_tokens}
        data = _post_json(f"{self.base_url}/api/chat", payload, self._timeout_s(request), "ollama")
        message = data.get("message")
        if request.output_mode == "tool_calls" and isinstance(message, dict):
            raw_calls = message.get("tool_calls")
            if isinstance(raw_calls, list):
                calls = []
                for item in raw_calls:
                    if not isinstance(item, dict):
                        continue
                    fn = item.get("function", item)
                    if isinstance(fn, dict):
                        calls.append(
                            {"name": fn.get("name", ""), "arguments": fn.get("arguments", {})}
                        )
                    else:
                        calls.append({"name": item.get("name", ""), "arguments": item.get("arguments", {})})
                return AdapterResponse(output=calls, model_id=self.model_id)
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            content = data.get("response")
        if not isinstance(content, str):
            raise GatewayError("adapter_error", "ollama backend returned no text response")
        return AdapterResponse(output=content, model_id=self.model_id)

    def embed(self, request: ValidatedRequest) -> AdapterResponse:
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
            f"{self.base_url}/api/embeddings",
            {"model": self.model_id, "prompt": texts[0]},
            self._timeout_s(request),
            "ollama",
        )
        embedding = data.get("embedding")
        if not isinstance(embedding, list):
            raise GatewayError("adapter_error", "ollama backend returned no embedding")
        return AdapterResponse(output=[embedding], model_id=self.model_id)

    def rerank(self, request: ValidatedRequest) -> AdapterResponse:
        raise GatewayError(
            "unsupported_operation",
            "rerank is not supported by the Ollama backend; scores are never fabricated",
        )
