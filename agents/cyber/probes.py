"""Web vulnerability detection probes — detection only, never exploit.

Probes are GET requests carrying small, non-destructive payloads at a
single query parameter. Payloads contain NO destructive statements
(no DROP / DELETE / UPDATE / INSERT, no auth bypass, no data
extraction): SQL payloads only trigger database error signatures,
XSS payloads only carry an inert marker token whose unescaped
reflection is the signature, and CSRF analysis only reads forms from
a GET page and checks for a token field — it submits nothing.

Every probe is rate-limited (a sleep between requests, a capped probe
count per run) and logged by appending one JSON line per probe to a
probe log under the data directory (``core.store.append_jsonl``).
Findings are always worded as "possible": a signature is reported,
never confirmed by exploiting it.

Requires gate approval for ``probes`` (see authorization module).
"""

from __future__ import annotations

import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from agents.cyber.authorization import require_authorization
from core.store import append_jsonl, resolve_data_dir

MARKER = "CYBERPROBE7X9"

# Non-destructive only. Nothing here mutates, deletes, or extracts data.
SQL_PAYLOADS = ["'", '"', "1'"]
XSS_PAYLOADS = [f"<{MARKER}>", f"\"><{MARKER}>"]
SQL_ERROR_SIGNATURES = (
    "sql syntax", "mysql", "sqlite", "postgresql", "postgres",
    "ora-", "syntax error", "unclosed quotation",
)
CSRF_TOKEN_NAMES = ("csrf", "xsrf", "_token", "authenticity_token")
DEFAULT_MAX_PROBES = 12
DEFAULT_DELAY_SECONDS = 0.1
DEFAULT_TIMEOUT = 5.0


def _get(url: str, timeout: float) -> tuple[int | None, str]:
    try:
        request = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(262144).decode("utf-8", errors="replace")
            return response.status, body
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(262144).decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return exc.code, body
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _log(data_dir: str, entry: dict) -> str:
    path = os.path.join(resolve_data_dir(data_dir), "probe_log.jsonl")
    append_jsonl(path, entry)
    return path


def _probe_entry(target, probe_type, payload, status, signature):
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": target,
        "probe_type": probe_type,
        "payload": payload,
        "status": status,
        "signature": signature,
    }


def run_probes(url: str, authorization, param: str = "q", data_dir=None,
               max_probes: int = DEFAULT_MAX_PROBES,
               delay_seconds: float = DEFAULT_DELAY_SECONDS,
               timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Run detection probes against ``url`` (GET only, rate-limited)."""
    require_authorization(authorization, url, "probes")
    findings: list[dict] = []
    log_path = os.path.join(resolve_data_dir(data_dir), "probe_log.jsonl")
    probes_run = 0

    def do_probe(probe_type: str, payload: str, probe_url: str) -> tuple[int | None, str]:
        nonlocal probes_run
        status, body = _get(probe_url, timeout)
        _log(data_dir, _probe_entry(url, probe_type, payload, status, ""))
        probes_run += 1
        if delay_seconds:
            time.sleep(delay_seconds)
        return status, body

    parsed = urllib.parse.urlparse(url)
    base_query = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))

    for payload in SQL_PAYLOADS:
        if probes_run >= max_probes:
            break
        query = dict(base_query)
        query[param] = payload
        probe_url = urllib.parse.urlunparse(parsed._replace(
            query=urllib.parse.urlencode(query)))
        status, body = do_probe("sql_injection", payload, probe_url)
        lowered = body.lower()
        hit = next((sig for sig in SQL_ERROR_SIGNATURES if sig in lowered), None)
        if hit:
            findings.append({
                "type": "possible_sql_injection",
                "severity": "high",
                "evidence": f"SQL error signature '{hit}' in response to a "
                            "non-destructive quote payload (status "
                            f"{status}); not confirmed, no data extracted",
                "fix": "Use parameterized queries / prepared statements; "
                       "never interpolate user input into SQL.",
                "parameter": param,
            })

    for payload in XSS_PAYLOADS:
        if probes_run >= max_probes:
            break
        query = dict(base_query)
        query[param] = payload
        probe_url = urllib.parse.urlunparse(parsed._replace(
            query=urllib.parse.urlencode(query)))
        status, body = do_probe("reflected_xss", payload, probe_url)
        # Raw payload (not just the token) must appear: an escaped
        # reflection still contains the token text but is not a signature.
        if payload in body:
            findings.append({
                "type": "possible_reflected_xss",
                "severity": "high",
                "evidence": f"Probe marker reflected unescaped in response "
                            f"(status {status}); not confirmed as executable",
                "fix": "Encode output for its context and validate input; "
                       "set a Content-Security-Policy.",
                "parameter": param,
            })

    # CSRF gap check: GET the page, inspect its forms, submit nothing.
    if probes_run < max_probes:
        status, body = do_probe("csrf_form_check", "", url)
        forms = re.findall(r"<form\b[^>]*>(.*?)</form>", body, flags=re.IGNORECASE | re.DOTALL)
        for form in forms:
            inputs = re.findall(r"<input\b[^>]*>", form, flags=re.IGNORECASE)
            has_token = any(
                any(name in (inp.lower()) for name in CSRF_TOKEN_NAMES)
                for inp in inputs
            )
            has_post = True  # form presence alone is reported, not acted on
            if not has_token and has_post:
                findings.append({
                    "type": "possible_csrf_gap",
                    "severity": "medium",
                    "evidence": "A form on the page has no hidden CSRF token "
                                "field; no request was submitted",
                    "fix": "Add an unguessable per-session CSRF token to "
                           "every state-changing form and validate it "
                           "server-side.",
                    "parameter": param,
                })
                break

    return {
        "target": url,
        "parameter": param,
        "probes_run": probes_run,
        "probe_log": log_path,
        "findings": findings,
    }
