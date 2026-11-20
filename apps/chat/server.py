"""Chat HTTP surface: a stdlib http.server app over ChatService.

Follows the dashboard's server patterns (ThreadingHTTPServer,
localhost default, HTML index + JSON endpoints, no auth — so the
binding stays localhost-only, exactly like the dashboard).

Run: ``python3 -m apps.chat.server [--port 8001] [--host 127.0.0.1]
[--data-dir <dir>]``. Default port 8001 keeps it off the dashboard's
8000. The dashboard's release/reject actions are NOT reimplemented
here: a held turn is reviewed in the dashboard, and this server then
sees the released/rejected status through the shared task store.

Endpoints:
- ``GET /`` — minimal chat page (vanilla JS, no external resources;
  messages are rendered with textContent, never innerHTML).
- ``POST /chat`` — JSON ``{session_id, message, skill?, skill_params?}``
  -> turn dict from ``ChatService.post_turn``. A failed turn (no
  backend, provider error) answers 503/502 with the real error code
  and no reply — never a fabricated one. A malformed chat request
  answers 400. A turn naming a known cyber skill is routed locally
  to ``CyberAgent.dispatch`` (see ``apps/chat/service.py``); a refused
  skill turn answers 200 with the refusal as its reply.
- ``GET /chat/<session_id>`` — session messages plus per-turn status.
- ``GET /chat`` — session ids known to this server.
- ``GET /health`` — liveness only.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

if __package__ in (None, ""):
    sys.path.insert(
        0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    )

from apps.api.app import create_api  # noqa: E402
from apps.chat.service import ChatService, load_chat_config  # noqa: E402
from core.store.store import resolve_data_dir  # noqa: E402
from memory.sessions.sessions import SessionStore  # noqa: E402

INDEX_HTML = """<!doctype html><html><head><meta charset="utf-8">
<title>Sentenial-X chat</title></head><body>
<h1>Sentenial-X chat</h1>
<p>Turns run through TaskAPI and the gateway. A turn held for review
produces no reply here until a reviewer releases it in the dashboard
(POST /tasks/&lt;task_id&gt;/release on the dashboard); a turn with no
backend configured fails cleanly instead of inventing a reply. A turn
naming a known cyber skill (with optional skill_params) runs that
skill locally via the cyber agent instead; without a recorded
authorization entry for the target it is refused, plainly, in chat.</p>
<label>Session <input id="session" size="40" placeholder="e.g. chat-001"></label>
<div id="messages" style="white-space:pre-wrap;border:1px solid #888;padding:8px;min-height:120px"></div>
<form id="form"><input id="input" size="80" placeholder="Type a message">
<button>Send</button></form>
<p id="status"></p>
<script>
const sessionEl = document.getElementById('session');
const inputEl = document.getElementById('input');
const messagesEl = document.getElementById('messages');
const statusEl = document.getElementById('status');
function render(session) {
  messagesEl.textContent = '';
  for (const m of session.messages || []) {
    const line = document.createElement('div');
    line.textContent = m.role + ': ' + m.content;
    messagesEl.appendChild(line);
  }
  const held = (session.turns || []).filter(t => t.status === 'awaiting_review');
  statusEl.textContent = held.length
    ? 'Held for review: ' + held.map(t => t.task_id).join(', ')
      + ' — release/reject in the dashboard.'
    : '';
}
async function refresh() {
  const id = sessionEl.value.trim();
  if (!id) return;
  const resp = await fetch('/chat/' + encodeURIComponent(id));
  if (resp.ok) render(await resp.json());
}
document.getElementById('form').addEventListener('submit', async (e) => {
  e.preventDefault();
  let id = sessionEl.value.trim();
  if (!id) { id = 'chat-' + Date.now(); sessionEl.value = id; }
  const message = inputEl.value;
  inputEl.value = '';
  const resp = await fetch('/chat', {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({session_id: id, message})});
  const turn = await resp.json();
  if (turn.status === 'failed') {
    statusEl.textContent = 'Failed: ' + (turn.error_code || 'error')
      + ' — no reply was fabricated.';
  } else if (turn.status === 'awaiting_review') {
    statusEl.textContent = 'Held for review (task ' + turn.task_id
      + ') — release/reject in the dashboard.';
  }
  await refresh();
});
</script>
</body></html>"""


def _esc(value) -> str:
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def make_handler(service: ChatService):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def _send_json(self, status: int, body: dict) -> None:
            data = json.dumps(body, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_html(self, status: int, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not raw:
                return None
            try:
                return json.loads(raw.decode("utf-8"))
            except ValueError:
                return None

        def do_GET(self):  # noqa: N802
            try:
                self._do_get()
            except Exception:
                try:
                    self._send_json(500, {"error": "internal_error"})
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def _do_get(self):
            path = unquote(urlparse(self.path).path)
            if path == "/":
                self._send_html(200, INDEX_HTML)
            elif path == "/health":
                self._send_json(200, {"status": "ok"})
            elif path == "/chat":
                self._send_json(200, {"sessions": service.list_sessions()})
            elif path.startswith("/chat/"):
                session_id = path[len("/chat/") :]
                session = service.get_session(session_id)
                if session is None:
                    self._send_json(404, {"error": "session_not_found"})
                else:
                    self._send_json(200, session)
            else:
                self._send_json(404, {"error": "not_found"})

        def do_POST(self):  # noqa: N802
            try:
                self._do_post()
            except Exception:
                try:
                    self._send_json(500, {"error": "internal_error"})
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def _do_post(self):
            path = unquote(urlparse(self.path).path)
            if path != "/chat":
                self._send_json(404, {"error": "not_found"})
                return
            body = self._read_json_body()
            if not isinstance(body, dict):
                self._send_json(400, {"error": "request_body_must_be_a_json_object"})
                return
            try:
                turn = service.post_turn(
                    body.get("session_id"),
                    body.get("message"),
                    skill=body.get("skill"),
                    skill_params=body.get("skill_params"),
                )
            except ValueError as error:
                self._send_json(400, {"error": str(error)})
                return
            if turn["status"] == "failed":
                code = 503 if turn.get("error_code") == "adapter_not_configured" else 502
                self._send_json(code, turn)
            else:
                self._send_json(200, turn)

    return Handler


def serve(service: ChatService, port: int = 8001, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(service))
    server.daemon_threads = True
    return server


def build_service(data_dir=None, config_path=None, cyber_agent=None) -> ChatService:
    resolved = resolve_data_dir(data_dir)
    api = create_api(data_dir=resolved)
    sessions = SessionStore(resolved)
    config = load_chat_config(config_path)
    if cyber_agent is None:
        # Default cyber wiring: authorization entries from the shipped
        # config file (empty by default, so network skills refuse
        # until a human adds an entry). An unreadable file fails
        # closed to an empty store — never to an open gate — and is
        # reported on stderr; the agent is still constructed, so a
        # skill turn can never silently fall back to the model path
        # because wiring failed.
        from agents.cyber.agent import CyberAgent
        from agents.cyber.authorization import AuthorizationStore

        auth_path = os.path.normpath(
            os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "..", "..", "configs", "agents", "authorizations.yaml",
            )
        )
        try:
            store = (
                AuthorizationStore.from_file(auth_path)
                if os.path.exists(auth_path)
                else AuthorizationStore([])
            )
        except Exception as exc:
            print(f"chat: authorizations unreadable ({exc}); using empty store",
                  file=sys.stderr)
            store = AuthorizationStore([])
        cyber_agent = CyberAgent(authorization_store=store, data_dir=resolved)
    return ChatService(
        api, sessions, config=config, data_dir=resolved, cyber_agent=cyber_agent
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ai-ecosystem-chat")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args(argv)
    service = build_service(data_dir=args.data_dir, config_path=args.config)
    server = serve(service, args.port, args.host)
    print(
        f"ai-ecosystem chat on http://{args.host}:{args.port} "
        f"(data: {service.data_dir}) — localhost only, no auth; "
        "held turns are released/rejected in the dashboard."
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
