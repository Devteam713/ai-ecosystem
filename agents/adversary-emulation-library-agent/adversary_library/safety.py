"""Safety guards: secret-shaped values are refused and never echoed.

Defensive/authorized-only agent. It executes nothing, contains no
network/scanning code, and only records results the operator supplies.
"""
from __future__ import annotations

import re

BOUNDARY = (
    "Defensive/authorized-only: adversary-emulation PLANNING and detection "
    "validation against Erik's own assets, registered targets, or "
    "published bug-bounty scope. This library is planning/knowledge only "
    "-- no exploit code, payloads, credential attacks, malware, evasion "
    "tooling, step-by-step exploitation instructions, scanning, or "
    "network activity, and no execution capability. It catalogs what to "
    "validate and what detection to expect; the operator supplies stack "
    "and coverage data."
)

_SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token|"
               r"private[_-]?key)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{16,}"),
]

TECHNIQUE_RE = re.compile(r"^T\d{4}(\.\d{3})?$", re.IGNORECASE)

# Keys that would turn a planning record into execution material.
FORBIDDEN_KEYS = {"payload", "exploit", "exploit_code", "shellcode",
                  "command", "commands", "script", "malware", "credential",
                  "credentials", "password", "token", "secret", "api_key"}


class SafetyError(ValueError):
    """Input refused; message never contains the offending value."""


def check_no_secrets(obj, path="input"):
    """Raise SafetyError (field path only, value never echoed) if any
    string in obj looks secret-shaped or any forbidden key is present."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if str(key).strip().lower() in FORBIDDEN_KEYS:
                raise SafetyError(
                    f"refused: forbidden field '{key}' at {path} "
                    "(planning/records only; no payloads or secrets)")
            check_no_secrets(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for i, value in enumerate(obj):
            check_no_secrets(value, f"{path}[{i}]")
    elif isinstance(obj, str):
        for pat in _SECRET_PATTERNS:
            if pat.search(obj):
                raise SafetyError(
                    f"refused: secret-shaped value at {path} "
                    "(value not echoed; remove it and rotate if real)")


def valid_technique(value) -> bool:
    return bool(value and TECHNIQUE_RE.match(str(value).strip()))


def norm_technique(value):
    return str(value).strip().upper() if valid_technique(value) else None
