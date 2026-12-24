"""IO helpers: JSON case-file load/save, timestamps, secret guard.

Defensive / authorized use only. This package records operator-supplied
incident data about systems the operator owns or is authorized to defend.
It never connects to, scans, probes, or acts on any live system.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path


class InputError(ValueError):
    pass


# Refuse to record obvious secret material in notes/logs. This is a guard
# rail, not a DLP product: it catches common shapes, nothing more.
_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(password|passwd|api[_-]?key|secret|access[_-]?token|"
               r"private[_-]?key|seed phrase|mnemonic)\s*[:=]\s*\S+"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
]


def reject_secrets(*texts) -> None:
    for text in texts:
        if not text:
            continue
        for pat in _SECRET_PATTERNS:
            if pat.search(str(text)):
                raise InputError(
                    "refusing to record apparent secret material; record "
                    "that a credential was rotated/revoked, never its value")


def parse_ts(value) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip()
        if not s:
            raise InputError("empty timestamp")
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            raise InputError(f"bad timestamp {value!r}; want ISO 8601, "
                             "e.g. 2026-12-24T10:00:00Z") from None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def norm_ts(value):
    return None if value in (None, "") else parse_ts(value).isoformat()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_store(path) -> dict:
    """Load a case file into {'synthetic': bool, 'cases': [...]}.

    Accepts the wrapper shape, a bare list of cases, or a single case dict.
    Missing file -> InputError (use `init` to create one); missing data is
    never silently treated as zero cases for read commands.
    """
    p = Path(path)
    if not p.exists():
        raise InputError(f"case file not found: {path} "
                         "(create one with: init <file>)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise InputError(f"cannot read case file {path}: {e}") from None
    if isinstance(data, list):
        return {"synthetic": False, "cases": data}
    if isinstance(data, dict) and "cases" in data:
        if not isinstance(data["cases"], list):
            raise InputError("'cases' must be a list")
        data.setdefault("synthetic", False)
        return data
    if isinstance(data, dict) and "id" in data:
        return {"synthetic": bool(data.get("synthetic", False)),
                "cases": [data]}
    raise InputError("case file must be {cases: [...]}, a list of cases, "
                     "or a single case object")


def save_store(path, store: dict) -> None:
    p = Path(path)
    if p.parent and not p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)  # atomic rename on same filesystem


def label(store: dict, result: dict) -> dict:
    result["synthetic"] = bool(store.get("synthetic", False))
    if result["synthetic"]:
        result["data_label"] = ("SYNTHETIC SAMPLE DATA - generated examples, "
                                "not real incidents")
    return result
