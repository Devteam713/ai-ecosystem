"""Local test fixtures for cyber tests — TEST ONLY, never product code.

CyberTestServer is a stdlib http.server fixture on 127.0.0.1. In
"vulnerable" mode it deliberately echoes probe markers and returns a
SQL-error string for quote payloads, so detection code can be tested
against real HTTP responses. In "clean" mode it escapes reflections
and returns no error signatures. No external network is used.
"""

from __future__ import annotations

import html
import socket
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_PAGE = """<html><head><title>Cyber Fixture</title>
<meta name="description" content="local test page"></head>
<body><h1>Fixture</h1>
<form action="/submit" method="post"><input type="text" name="q"></form>
</body></html>"""

_PAGE_CLEAN = """<html><head><title>Cyber Fixture</title>
<meta name="description" content="local test page"></head>
<body><h1>Fixture</h1>
<form action="/submit" method="post"><input type="hidden" name="csrf_token" value="test-token"><input type="text" name="q"></form>
</body></html>"""


def _make_handler(mode: str):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def _send(self, status: int, body: bytes, content_type: str = "text/html"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Server", "FixtureServer/1.0")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _body_for(self, query: dict) -> bytes:
            q = query.get("q", [""])[0]
            if mode == "vulnerable":
                if "'" in q:
                    return b"SQL syntax error: unclosed quotation mark near '"
                # Echo raw: markers reflect, plain values reflect too.
                return (_PAGE + f"<p>Echo: {q}</p>").encode("utf-8")
            # Clean mode: escape everything, no error signatures, and a
            # CSRF token in the form, so no finding should fire.
            return (_PAGE_CLEAN + f"<p>Echo: {html.escape(q)}</p>").encode("utf-8")

        def do_GET(self):  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            if parsed.path == "/robots.txt":
                self._send(200, b"User-agent: *\nDisallow: /private\n", "text/plain")
            elif parsed.path == "/sitemap.xml":
                self._send(200, b'<?xml version="1.0"?><urlset></urlset>', "application/xml")
            elif parsed.path in ("/.env", "/.git/HEAD", "/admin"):
                self._send(404, b"not found", "text/plain")
            else:
                self._send(200, self._body_for(query))

        def do_HEAD(self):  # noqa: N802
            self.do_GET()

    return Handler


class CyberTestServer:
    def __init__(self, mode: str = "vulnerable") -> None:
        self.mode = mode
        handler = _make_handler(mode)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        host, port = self._httpd.server_address
        self.url = f"http://{host}:{port}"
        self.port = port

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)


class BannerServer:
    """TCP server that sends a banner on connect (for network scans)."""

    def __init__(self, banner: bytes) -> None:
        self.banner = banner
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(5)
        self.port = self._sock.getsockname()[1]
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                self._sock.settimeout(0.5)
                conn, _addr = self._sock.accept()
            except (socket.timeout, OSError):
                continue
            try:
                conn.sendall(self.banner)
            except OSError:
                pass
            finally:
                conn.close()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)
        self._sock.close()


def unused_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port
