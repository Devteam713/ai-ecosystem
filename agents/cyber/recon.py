"""Passive recon (read-only) for an authorized target's own footprint.

Covers the defensive OSINT slice of the brief: DNS, TLS certificate,
HTTP response headers, robots.txt / sitemap.xml, and public-page
metadata (title and meta tags). It never performs a request that
changes server state: only GET and HEAD are used, and redirects are
followed only within the same host.

Every entry point requires an AuthorizationStore (see
``agents.cyber.authorization``) and refuses with PermissionError when
the gate does not allow ``recon`` for the target. The store is the
only authorization source; nothing in this module accepts authorization
from chat or prompt text.
"""

from __future__ import annotations

import re
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

from agents.cyber.authorization import require_authorization

DEFAULT_TIMEOUT = 5.0
_MAX_BODY = 262144


class _SameHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow redirects only within the same host; stop otherwise."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old_host = urllib.parse.urlparse(req.full_url).hostname
        new_host = urllib.parse.urlparse(newurl).hostname
        if old_host and new_host and old_host.lower() != new_host.lower():
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_SameHostRedirectHandler)


def _fetch(url: str, method: str, timeout: float) -> dict:
    request = urllib.request.Request(url, method=method)
    try:
        with _opener().open(request, timeout=timeout) as response:
            body = response.read(_MAX_BODY + 1) if method == "GET" else b""
            return {
                "status": response.status,
                "headers": dict(response.headers.items()),
                "body": body[:_MAX_BODY].decode("utf-8", errors="replace"),
                "final_url": response.geturl(),
                "error": None,
            }
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(_MAX_BODY)
        except Exception:
            body = b""
        return {
            "status": exc.code,
            "headers": dict(exc.headers.items()) if exc.headers else {},
            "body": body.decode("utf-8", errors="replace"),
            "final_url": url,
            "error": None,
        }
    except Exception as exc:  # network failure is a finding, not a crash
        return {
            "status": None,
            "headers": {},
            "body": "",
            "final_url": url,
            "error": f"{type(exc).__name__}: {exc}",
        }


def resolve_dns(host: str) -> dict:
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception as exc:
        return {"host": host, "addresses": [], "error": f"{type(exc).__name__}: {exc}"}
    addresses = sorted({info[4][0] for info in infos})
    return {"host": host, "addresses": addresses, "error": None}


def get_tls_certificate(host: str, port: int = 443, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Return the peer certificate (verified first, then unverified).

    The verified attempt is tried first so ``verified`` is honest; the
    unverified fallback exists so a self-signed cert is still reported
    (marked unverified) rather than hidden.
    """
    for context, label in (
        (ssl.create_default_context(), True),
        (ssl._create_unverified_context(), False),
    ):
        try:
            with socket.create_connection((host, port), timeout=timeout) as sock:
                with context.wrap_socket(sock, server_hostname=host) as secure:
                    cert = secure.getpeercert()
            if not cert:
                return {"host": host, "port": port, "verified": label,
                        "certificate": {}, "error": "no certificate presented"}
            subject = dict(item[0] for item in cert.get("subject", ()))
            issuer = dict(item[0] for item in cert.get("issuer", ()))
            sans = [v for kind, v in cert.get("subjectAltName", ()) if kind == "DNS"]
            return {
                "host": host, "port": port, "verified": label,
                "certificate": {
                    "subject": subject, "issuer": issuer,
                    "not_before": cert.get("notBefore"),
                    "not_after": cert.get("notAfter"),
                    "subject_alt_names": sans,
                },
                "error": None,
            }
        except ssl.SSLCertVerificationError:
            continue  # fall through to the unverified attempt
        except Exception as exc:
            return {"host": host, "port": port, "verified": False,
                    "certificate": {}, "error": f"{type(exc).__name__}: {exc}"}
    return {"host": host, "port": port, "verified": False,
            "certificate": {}, "error": "certificate could not be retrieved"}


class _MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self._in_title = False
        self.meta: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            self.meta.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def _page_metadata(body: str) -> dict:
    parser = _MetaParser()
    try:
        parser.feed(body[:_MAX_BODY])
    except Exception:
        pass
    return {"title": parser.title.strip(), "meta": parser.meta}


def recon(url: str, authorization, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Passive recon for ``url``. Requires gate approval for ``recon``."""
    require_authorization(authorization, url, "recon")
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or url
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    headers_result = _fetch(url, "HEAD", timeout)
    if headers_result["status"] is None:
        headers_result = _fetch(url, "GET", timeout)
    base = f"{parsed.scheme}://{parsed.netloc}"
    robots = _fetch(f"{base}/robots.txt", "GET", timeout)
    sitemap = _fetch(f"{base}/sitemap.xml", "GET", timeout)
    page = _fetch(url, "GET", timeout) if headers_result["status"] is not None else headers_result
    tls = None
    if parsed.scheme == "https":
        tls = get_tls_certificate(host, port, timeout)
    return {
        "target": url,
        "host": host,
        "dns": resolve_dns(host),
        "headers": {
            "status": headers_result["status"],
            "headers": headers_result["headers"],
            "final_url": headers_result["final_url"],
            "error": headers_result["error"],
        },
        "tls": tls,
        "robots_txt": {
            "status": robots["status"],
            "present": robots["status"] == 200,
            "body": robots["body"][:2000] if robots["status"] == 200 else "",
            "error": robots["error"],
        },
        "sitemap_xml": {
            "status": sitemap["status"],
            "present": sitemap["status"] == 200,
            "body": sitemap["body"][:2000] if sitemap["status"] == 200 else "",
            "error": sitemap["error"],
        },
        "page_metadata": _page_metadata(page["body"]) if page["status"] == 200 else {},
    }
