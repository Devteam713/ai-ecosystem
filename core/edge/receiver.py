"""Core-side Edge receiver (SX-08).

A stdlib HTTP server accepting ``POST /edge/events``. For each
request it verifies, in order: auth headers (unknown node, stale
timestamp, or bad HMAC signature -> 401), then envelope shape
(-> 400), then re-sanitizes the event metadata and appends the
accepted envelope to a received JSONL log. Nothing else is stored,
and the receiver never trusts the sender's node id beyond the
signature that proves it.

Run standalone (keys from the environment only):

    SENTENIAL_EDGE_NODE_KEYS="node-a:key-a" \\
    python3 -m core.edge.receiver [--port 9000] [--received-dir <dir>]

Local-only by default: it binds 127.0.0.1. Exposing it beyond
localhost is a deployment decision that needs real transport
security first (see docs/edge-sx08.md).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

if __package__ in (None, ""):
    sys.path.insert(
        0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    )

from core.edge.envelope import validate_envelope  # noqa: E402
from core.edge.identity import AuthError, load_core_keys, verify_request  # noqa: E402
from core.store.store import append_jsonl, read_jsonl, sanitize  # noqa: E402


def _make_handler(keys: dict, received_path: str):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # silence request logs
            pass

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            if self.path != "/edge/events":
                self._send_json(404, {"error": "unknown route"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                verify_request(
                    self.headers.get("X-Edge-Node"),
                    self.headers.get("X-Edge-Timestamp"),
                    self.headers.get("X-Edge-Signature"),
                    raw,
                    keys,
                )
            except AuthError as exc:
                self._send_json(401, {"error": str(exc)})
                return
            try:
                envelope = json.loads(raw.decode("utf-8")) if raw else {}
                validate_envelope(envelope)
            except (ValueError, UnicodeDecodeError) as exc:
                self._send_json(400, {"error": f"invalid envelope: {exc}"})
                return
            # Defense in depth: sanitize again at intake, even though
            # the forwarder already sanitized before signing.
            envelope["event"]["metadata"] = sanitize(envelope["event"]["metadata"])
            if "alethia" in envelope:
                envelope["alethia"] = sanitize(envelope["alethia"])
            append_jsonl(received_path, envelope)
            self._send_json(200, {"accepted": envelope["envelope_id"]})

    return Handler


class CoreReceiver:
    """In-process Core receiver, for embedding and for tests."""

    def __init__(self, keys: dict, received_path: str, host: str = "127.0.0.1", port: int = 0):
        self.keys = keys
        self.received_path = os.path.abspath(received_path)
        os.makedirs(os.path.dirname(self.received_path) or ".", exist_ok=True)
        handler = _make_handler(keys, self.received_path)
        self._httpd = ThreadingHTTPServer((host, port), handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        host, bound_port = self._httpd.server_address
        self.url = f"http://{host}:{bound_port}"

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def received(self) -> list[dict]:
        return read_jsonl(self.received_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Core Edge receiver (SX-08)")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--received-dir", default=None)
    args = parser.parse_args()
    received_dir = args.received_dir or os.path.join(os.getcwd(), "edge-received")
    os.makedirs(received_dir, exist_ok=True)
    receiver = CoreReceiver(
        load_core_keys(), os.path.join(received_dir, "received.jsonl"), args.host, args.port
    )
    print(f"Core Edge receiver listening on {receiver.url} (Ctrl-C to stop)")
    try:
        receiver._thread.join()
    except KeyboardInterrupt:
        receiver.stop()


if __name__ == "__main__":
    main()
