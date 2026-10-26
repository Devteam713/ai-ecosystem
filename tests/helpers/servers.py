"""Local HTTP test servers speaking the REAL backend protocols.

TEST-ONLY. These servers live under tests/ and exist so adapter tests
exercise the real HTTP adapter code (urllib requests, response parsing,
error mapping) with only the backend endpoint being local. They are NOT
product code and must never be imported by product modules.

- OllamaTestServer: POST /api/chat, POST /api/embeddings, GET /api/tags.
- OpenAITestServer: POST /v1/chat/completions, POST /v1/embeddings,
  GET /v1/models (optionally requires a Bearer token, 401 otherwise).
  Also serves the Grok and OpenAI deployment types, which share this
  protocol shape (Grok embeddings are never called: the Grok adapter
  refuses them before any HTTP).
- AnthropicTestServer: POST /v1/messages speaking Anthropic's native
  Messages API (content blocks, usage). There is deliberately no GET
  route: Anthropic exposes no models-list endpoint, so the adapter's
  health check is unsupported rather than faked.

Both support failure injection for recovery/error tests:
``fail_next(n)`` fails the next n requests with HTTP 503,
``malformed_next()`` returns invalid JSON once, and
``unauthorized_next(n)`` returns HTTP 401 n times (auth-failure
mapping). Responses are test fixtures configured by the test; the
adapter code under test is always the real product adapter.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.policy import load_policy  # noqa: E402
from core.model_gateway.registry import Deployment, Registry  # noqa: E402
from core.model_gateway.routing import load_routing_config  # noqa: E402
from core.model_gateway.service import GatewayService  # noqa: E402

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)

DEFAULT_EMBEDDING = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]


class _State:
    def __init__(self) -> None:
        self.chat_content: str = "test backend response"
        self.chat_tool_calls: list | None = None
        self.anthropic_tool_calls: list | None = None
        self.embedding: list = list(DEFAULT_EMBEDDING)
        self.fail_next: int = 0
        self.malformed_next: bool = False
        self.unauthorized_next: int = 0
        self.delay_seconds: float = 0.0
        self.requests: list = []


def _make_handler(state: _State, kind: str):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # silence test server logs
            pass

        def _send_json(self, status: int, payload) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_raw(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                return json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError:
                return {}

        def _record(self, method: str) -> None:
            state.requests.append(
                {
                    "method": method,
                    "path": self.path,
                    "body": {},
                    "auth": self.headers.get("Authorization"),
                    "x_api_key": self.headers.get("x-api-key"),
                }
            )

        def _maybe_fail(self) -> bool:
            if state.malformed_next:
                state.malformed_next = False
                self._send_raw(200, b"{not json")
                return True
            if state.unauthorized_next > 0:
                state.unauthorized_next -= 1
                self._send_json(401, {"error": "test-injected auth failure"})
                return True
            if state.fail_next > 0:
                state.fail_next -= 1
                self._send_json(503, {"error": "test-injected failure"})
                return True
            return False

        def do_POST(self):  # noqa: N802
            if state.delay_seconds:
                time.sleep(state.delay_seconds)
            body = self._read_body()
            state.requests.append(
                {
                    "method": "POST",
                    "path": self.path,
                    "body": body,
                    "auth": self.headers.get("Authorization"),
                    "x_api_key": self.headers.get("x-api-key"),
                }
            )
            if self._maybe_fail():
                return
            if kind == "ollama" and self.path == "/api/chat":
                message: dict = {"role": "assistant", "content": state.chat_content}
                if state.chat_tool_calls is not None:
                    message["tool_calls"] = state.chat_tool_calls
                self._send_json(200, {"model": "test-model", "message": message, "done": True})
            elif kind == "ollama" and self.path == "/api/embeddings":
                self._send_json(200, {"embedding": state.embedding})
            elif kind == "openai" and self.path == "/v1/chat/completions":
                if not self.headers.get("Authorization"):
                    self._send_json(401, {"error": "missing bearer token"})
                    return
                message: dict = {"role": "assistant", "content": state.chat_content}
                if state.chat_tool_calls is not None:
                    message["tool_calls"] = state.chat_tool_calls
                self._send_json(
                    200, {"choices": [{"message": message, "finish_reason": "stop"}]}
                )
            elif kind == "openai" and self.path == "/v1/embeddings":
                if not self.headers.get("Authorization"):
                    self._send_json(401, {"error": "missing bearer token"})
                    return
                self._send_json(200, {"data": [{"embedding": state.embedding}]})
            elif kind == "anthropic" and self.path == "/v1/messages":
                if not self.headers.get("x-api-key"):
                    self._send_json(401, {"error": "missing api key"})
                    return
                blocks: list = [{"type": "text", "text": state.chat_content}]
                if state.anthropic_tool_calls is not None:
                    for index, call in enumerate(state.anthropic_tool_calls):
                        blocks.append(
                            {
                                "type": "tool_use",
                                "id": f"toolu-test-{index}",
                                "name": call["name"],
                                "input": call["input"],
                            }
                        )
                self._send_json(
                    200,
                    {
                        "content": blocks,
                        "usage": {"input_tokens": 10, "output_tokens": 5},
                        "stop_reason": "end_turn",
                    },
                )
            else:
                self._send_json(404, {"error": "unknown test route"})

        def do_GET(self):  # noqa: N802
            if state.delay_seconds:
                time.sleep(state.delay_seconds)
            self._record("GET")
            if kind == "ollama" and self.path == "/api/tags":
                self._send_json(200, {"models": [{"name": "test-model"}]})
            elif kind == "openai" and self.path == "/v1/models":
                if not self.headers.get("Authorization"):
                    self._send_json(401, {"error": "missing bearer token"})
                    return
                self._send_json(200, {"data": [{"id": "test-model"}]})
            else:
                self._send_json(404, {"error": "unknown test route"})

    return Handler


class _TestServer:
    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.state = _State()
        handler = _make_handler(self.state, kind)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        host, port = self._httpd.server_address
        self.url = f"http://{host}:{port}"

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def fail_next(self, count: int = 1) -> None:
        self.state.fail_next = count

    def malformed_next(self) -> None:
        self.state.malformed_next = True

    def unauthorized_next(self, count: int = 1) -> None:
        self.state.unauthorized_next = count


class OllamaTestServer(_TestServer):
    def __init__(self) -> None:
        super().__init__("ollama")


class OpenAITestServer(_TestServer):
    def __init__(self) -> None:
        super().__init__("openai")


class AnthropicTestServer(_TestServer):
    def __init__(self) -> None:
        super().__init__("anthropic")


def default_test_deployments(base_url: str, adapter: str, model: str = "test-model") -> list:
    """Deployment set mirroring the shipped groups, pointed at a test server."""
    is_local = adapter == "ollama"
    return [
        Deployment(
            id="test-fast", group="fast_general", adapter=adapter, is_local=is_local,
            capabilities=("structured_output",), model=model, base_url=base_url,
        ),
        Deployment(
            id="test-structured", group="structured_extraction", adapter=adapter,
            is_local=is_local, capabilities=("structured_output",), model=model,
            base_url=base_url,
        ),
        Deployment(
            id="test-planner", group="tool_planner", adapter=adapter, is_local=is_local,
            capabilities=("tool_calls",), model=model, base_url=base_url,
        ),
        Deployment(
            id="test-code", group="code_specialist", adapter=adapter, is_local=is_local,
            capabilities=("structured_output", "tool_calls"), model=model, base_url=base_url,
        ),
        Deployment(
            id="test-reasoning", group="deep_reasoning", adapter=adapter, is_local=is_local,
            capabilities=("structured_output", "tool_calls"), model=model, base_url=base_url,
        ),
        Deployment(
            id="test-embed", group="embedding", adapter=adapter, is_local=is_local,
            capabilities=(), model=model, base_url=base_url,
        ),
        Deployment(
            id="test-rerank", group="reranker", adapter=adapter, is_local=is_local,
            capabilities=(), model=model, base_url=base_url,
        ),
    ]


def make_test_service(server_url: str, adapter: str, **service_kwargs) -> GatewayService:
    """Build a GatewayService whose deployments point at a test server."""
    registry = Registry(default_test_deployments(server_url, adapter))
    policy = load_policy(os.path.join(CONFIG_DIR, "gateway_policy.yaml"))
    routing = load_routing_config(os.path.join(CONFIG_DIR, "routing.yaml"))
    return GatewayService(registry, policy, routing, **service_kwargs)
