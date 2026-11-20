"""Authorization gate for the cyber agent — mandatory and first.

Authorization entries come ONLY from a config file (by default
``configs/agents/authorizations.yaml``). Chat text, prompt text, or any
runtime input is NEVER an authorization source: there is no API here
that accepts authorization from a message, and ``authorize`` only ever
consults the entries loaded at construction / from a file.

Each entry is a mapping with:

- ``target``: a host name or IP (a URL is accepted and reduced to its
  host; ports are ignored for matching, so ``127.0.0.1:8080`` matches
  an entry for ``127.0.0.1``).
- ``scope``: a list of action names, or ``"all"``. Action names are the
  network skill names: ``recon``, ``probes``, ``hardening``,
  ``network_scan``.
- ``expiry``: an ISO date (``YYYY-MM-DD``, valid through the end of
  that day, UTC) or an ISO datetime. An expired entry refuses.

No entry, an expired entry, or an out-of-scope action all refuse, and
the refusal states the reason plainly. Callers must stop on refusal;
they must not fall back to another source.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from urllib.parse import urlparse

from core.model_gateway.yaml_subset import load_yaml_file

NETWORK_ACTIONS = ("recon", "probes", "hardening", "network_scan")


@dataclass
class AuthorizationDecision:
    allowed: bool
    reason: str
    target: str = ""
    action: str = ""
    entry: dict | None = None

    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "target": self.target,
            "action": self.action,
        }


def normalize_target(target: str) -> str:
    """Reduce a URL, host, or host:port to a lowercase host string."""
    value = (target or "").strip()
    if not value:
        return ""
    if "://" in value:
        parsed = urlparse(value)
        host = parsed.hostname or value
        return host.lower()
    if value.startswith("["):  # IPv6 literal, possibly with port
        return value.split("]")[0].lstrip("[").lower()
    # Strip a trailing :port for host:port forms (not IPv6 bare).
    if value.count(":") == 1:
        value = value.split(":")[0]
    return value.lower()


def parse_expiry(raw) -> datetime | None:
    """Parse an ISO date/datetime into an aware UTC datetime, or None."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    if isinstance(raw, date):
        return datetime.combine(raw, time.max, tzinfo=timezone.utc)
    text = str(raw).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    # A bare date parsed above is midnight; extend to end of day.
    if len(text) == 10:
        parsed = datetime.combine(parsed.date(), time.max, tzinfo=timezone.utc)
    return parsed


class AuthorizationStore:
    """Authorization entries loaded from config only."""

    def __init__(self, entries: list | None = None) -> None:
        self.entries: list[dict] = []
        for entry in entries or []:
            self.entries.append(self._normalize_entry(entry))

    @staticmethod
    def _normalize_entry(entry: dict) -> dict:
        if not isinstance(entry, dict):
            raise ValueError("authorization entry must be a mapping")
        scope = entry.get("scope")
        if isinstance(scope, str):
            scope = [scope]
        return {
            "target": normalize_target(str(entry.get("target", ""))),
            "scope": [str(s) for s in (scope or [])],
            "expiry": entry.get("expiry"),
        }

    @classmethod
    def from_file(cls, path: str) -> "AuthorizationStore":
        data = load_yaml_file(path) or {}
        entries = data.get("authorizations") or []
        if not isinstance(entries, list):
            raise ValueError("authorizations must be a list")
        return cls(entries)

    @classmethod
    def default_path(cls) -> str:
        here = os.path.dirname(os.path.abspath(__file__))
        return os.path.normpath(
            os.path.join(here, "..", "..", "configs", "agents", "authorizations.yaml")
        )

    def authorize(self, target: str, action: str) -> AuthorizationDecision:
        host = normalize_target(target)
        if not host:
            return AuthorizationDecision(
                False, "refused: no target supplied", target, action
            )
        matches = [e for e in self.entries if e["target"] == host]
        if not matches:
            return AuthorizationDecision(
                False,
                f"refused: no authorization entry for target '{host}' "
                "— add an entry to configs/agents/authorizations.yaml "
                "or do not test this target",
                host,
                action,
            )
        now = datetime.now(timezone.utc)
        for entry in matches:
            expiry = parse_expiry(entry.get("expiry"))
            if expiry is None:
                return AuthorizationDecision(
                    False,
                    f"refused: authorization entry for '{host}' has no "
                    "valid expiry",
                    host,
                    action,
                    entry,
                )
            if now > expiry:
                return AuthorizationDecision(
                    False,
                    f"refused: authorization entry for '{host}' expired "
                    f"on {expiry.date().isoformat()}",
                    host,
                    action,
                    entry,
                )
            scope = entry["scope"]
            if "all" in scope or action in scope:
                return AuthorizationDecision(
                    True,
                    f"allowed: authorization entry for '{host}' covers "
                    f"'{action}' until {expiry.date().isoformat()}",
                    host,
                    action,
                    entry,
                )
        return AuthorizationDecision(
            False,
            f"refused: authorization entry for '{host}' does not cover "
            f"action '{action}'",
            host,
            action,
            matches[0],
        )

    def require(self, target: str, action: str) -> None:
        """Raise PermissionError unless authorize() allows. Gate helper."""
        decision = self.authorize(target, action)
        if not decision.allowed:
            raise PermissionError(decision.reason)


def require_authorization(store, target: str, action: str) -> None:
    """Shared gate helper for network skills.

    ``store`` must be an AuthorizationStore. Passing ``None`` refuses:
    network skills never run without a config-loaded store.
    """
    if store is None:
        raise PermissionError(
            "refused: no authorization store configured — network skills "
            "require entries from configs/agents/authorizations.yaml"
        )
    store.require(target, action)
