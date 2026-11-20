"""Hardening checks — pass/fail list for an authorized target.

Checks, all read-only GET requests:

- Security-header presence (HSTS, CSP, X-Content-Type-Options,
  X-Frame-Options, Referrer-Policy, Permissions-Policy).
- Auth / sensitive-path exposure: a 200 on ``/.env``, ``/.git/HEAD``,
  or ``/admin`` without authentication is reported as exposed.
- Open directory listing: a 200 whose body looks like an index
  listing ("Index of /", "Directory listing") is reported.

Requires gate approval for ``hardening``.
"""

from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request

from agents.cyber.authorization import require_authorization

SECURITY_HEADERS = {
    "strict-transport-security": "HSTS not set; browsers will not force HTTPS",
    "content-security-policy": "CSP not set; XSS impact is not contained",
    "x-content-type-options": "X-Content-Type-Options not set; MIME sniffing possible",
    "x-frame-options": "X-Frame-Options not set; clickjacking possible",
    "referrer-policy": "Referrer-Policy not set",
    "permissions-policy": "Permissions-Policy not set",
}
SENSITIVE_PATHS = ("/.env", "/.git/HEAD", "/admin")
_DIRECTORY_MARKERS = ("index of /", "directory listing for", "<title>index of")


def _get(url: str, timeout: float) -> tuple[int | None, dict, str]:
    try:
        request = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(262144).decode("utf-8", errors="replace")
            return response.status, dict(response.headers.items()), body
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(262144).decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return exc.code, dict(exc.headers.items()) if exc.headers else {}, body
    except Exception as exc:
        return None, {}, f"{type(exc).__name__}: {exc}"


def check_hardening(url: str, authorization, timeout: float = 5.0) -> dict:
    """Return a pass/fail checklist for ``url`` (GET only)."""
    require_authorization(authorization, url, "hardening")
    status, headers, body = _get(url, timeout)
    lowered_headers = {k.lower(): v for k, v in headers.items()}
    checks: list[dict] = []
    for header, note in SECURITY_HEADERS.items():
        present = header in lowered_headers
        checks.append({
            "check": f"security_header:{header}",
            "result": "pass" if present else "fail",
            "severity": "low" if present else "medium",
            "evidence": f"{header}: {lowered_headers.get(header, 'absent')}",
            "fix": note if not present else "",
        })
    parsed = urllib.parse.urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    for path in SENSITIVE_PATHS:
        code, _h, _b = _get(f"{base}{path}", timeout)
        exposed = code == 200
        checks.append({
            "check": f"sensitive_path:{path}",
            "result": "fail" if exposed else "pass",
            "severity": "high" if exposed else "low",
            "evidence": f"{path} returned HTTP {code}",
            "fix": "Block or authenticate this path; never serve it publicly."
                 if exposed else "",
        })
    lowered_body = body.lower()
    listing = status == 200 and any(m in lowered_body for m in _DIRECTORY_MARKERS)
    checks.append({
        "check": "open_directory_listing",
        "result": "fail" if listing else "pass",
        "severity": "high" if listing else "low",
        "evidence": "Response body looks like a directory index"
                 if listing else "No directory listing markers in root response",
        "fix": "Disable directory listing on the server." if listing else "",
    })
    server = lowered_headers.get("server", "")
    checks.append({
        "check": "server_banner",
        "result": "pass" if not server else "info",
        "severity": "low",
        "evidence": f"Server header: {server or 'absent'}",
        "fix": "Consider suppressing detailed version banners." if server else "",
    })
    failed = [c for c in checks if c["result"] == "fail"]
    return {
        "target": url,
        "status": status,
        "checks": checks,
        "passed": sum(1 for c in checks if c["result"] == "pass"),
        "failed": len(failed),
        "findings": [
            {"type": c["check"], "severity": c["severity"],
             "evidence": c["evidence"], "fix": c["fix"]}
            for c in failed
        ],
    }
