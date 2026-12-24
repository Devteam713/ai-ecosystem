"""Ingest supplied CSV/JSON account exports. References only: every cell
passes the secrets guard before any parsing; a secret anywhere refuses
the whole file, value never echoed. Coverage reported; missing fields
stay missing (unavailable downstream, never invented)."""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field as dc_field
from datetime import date, datetime
from pathlib import Path

from .secrets_guard import SecretRefused, scan_record

CANONICAL = ["account_id", "username", "system", "owner", "owner_status",
             "account_type", "privileged", "shared", "mfa_enabled",
             "mfa_method", "last_login", "created_at", "status",
             "reviewer", "last_review"]

ALIASES = {
    "account_id": ["account_id", "id", "account", "user_id", "principal_id",
                   "identity_id"],
    "username": ["username", "user_name", "login", "login_name", "upn",
                 "email", "principal"],
    "system": ["system", "application", "app", "service", "platform",
               "resource"],
    "owner": ["owner", "account_owner", "assigned_to", "responsible",
              "custodian"],
    "owner_status": ["owner_status", "employment_status", "owner_state"],
    "account_type": ["account_type", "type", "identity_type", "kind"],
    "privileged": ["privileged", "is_privileged", "admin", "is_admin",
                   "elevated"],
    "shared": ["shared", "is_shared", "shared_account"],
    "mfa_enabled": ["mfa_enabled", "mfa", "two_factor", "2fa_enabled",
                    "mfa_status"],
    "mfa_method": ["mfa_method", "mfa_type", "second_factor"],
    "last_login": ["last_login", "last_logon", "last_sign_in",
                   "last_activity", "last_seen"],
    "created_at": ["created_at", "created", "creation_date", "provisioned"],
    "status": ["status", "account_status", "state", "enabled"],
    "reviewer": ["reviewer", "manager", "approver", "certifier"],
    "last_review": ["last_review", "last_reviewed", "last_recertified",
                    "review_date"],
}

_TRUE = {"true", "yes", "y", "1", "enabled", "on", "active"}
_FALSE = {"false", "no", "n", "0", "disabled", "off", "none", "inactive"}


class IngestError(ValueError):
    pass


@dataclass
class Dataset:
    records: list = dc_field(default_factory=list)
    mapped: dict = dc_field(default_factory=dict)      # canonical -> column
    columns: list = dc_field(default_factory=list)
    synthetic: bool = False
    source: str = ""

    @property
    def row_count(self):
        return len(self.records)

    def coverage(self) -> dict:
        return {
            "rows": self.row_count,
            "source": self.source,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not "
                           "real accounts" if self.synthetic else
                           "user-supplied export"),
            "mapped_fields": dict(sorted(self.mapped.items())),
            "missing_fields": [f for f in CANONICAL if f not in self.mapped],
        }


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def parse_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    return None  # unknown, never guessed


def parse_date(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:19] if "T" in fmt or " " in fmt
                                     else text, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _map_columns(columns, override):
    by_norm = {_norm(c): c for c in columns}
    mapped = {}
    if override:
        for pair in override.split(","):
            if "=" not in pair:
                raise IngestError(f"bad --map entry '{pair.strip()}', "
                                  "expected field=column")
            canon, col = (s.strip() for s in pair.split("=", 1))
            if canon not in CANONICAL:
                raise IngestError(f"unknown canonical field '{canon}'; "
                                  f"valid: {', '.join(CANONICAL)}")
            if _norm(col) not in by_norm:
                raise IngestError(f"column '{col}' not in file; "
                                  f"columns: {', '.join(columns)}")
            mapped[canon] = by_norm[_norm(col)]
    for canon in CANONICAL:
        if canon in mapped:
            continue
        for alias in ALIASES[canon]:
            if alias in by_norm and by_norm[alias] not in mapped.values():
                mapped[canon] = by_norm[alias]
                break
    return mapped


def _normalize(raw_rows, columns, mapped, synthetic, source):
    records = []
    for i, raw in enumerate(raw_rows, start=1):
        scan_record(raw, row=i)  # refusal before any use; never echoes
        rec = {"_row": i}
        for canon, col in mapped.items():
            rec[canon] = raw.get(col)
        for canon in ("account_id", "username", "system", "owner",
                       "owner_status", "account_type", "mfa_method",
                       "status", "reviewer"):
            if rec.get(canon) is not None:
                rec[canon] = str(rec[canon]).strip() or None
        for canon in ("privileged", "shared", "mfa_enabled"):
            if canon in mapped:
                rec[canon] = parse_bool(rec.get(canon))
        for canon in ("last_login", "created_at", "last_review"):
            if canon in mapped:
                raw_val = rec.get(canon)
                rec[canon] = parse_date(raw_val)
                rec[canon + "_present"] = bool(
                    raw_val is not None and str(raw_val).strip())
        records.append(rec)
    return Dataset(records=records, mapped=mapped, columns=columns,
                   synthetic=synthetic, source=source)


def load_dataset(path, map_override=None) -> Dataset:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = bool(re.search(r"(?im)^#.*\bsynthetic\b", text)) or \
        '"synthetic": true' in text.lower()
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e.msg}") from None
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            rows = next((data[k] for k in ("records", "data", "rows",
                                           "accounts")
                         if isinstance(data.get(k), list)), None)
            if rows is None:
                raise IngestError("JSON must be a list of objects or "
                                  "{records|data|rows|accounts: [...]}")
        elif isinstance(data, list):
            rows = data
        else:
            raise IngestError("JSON must be a list of objects")
        if not rows or not all(isinstance(r, dict) for r in rows):
            raise IngestError("no account records found")
        columns = list(dict.fromkeys(k for r in rows for k in r))
        return _normalize(rows, columns, _map_columns(columns, map_override),
                          synthetic, str(p))
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError("empty file")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("no header row found")
    columns = [c for c in reader.fieldnames if c]
    rows = list(reader)
    if not rows:
        raise IngestError("no account records found")
    return _normalize(rows, columns, _map_columns(columns, map_override),
                      synthetic, str(p))


def account_ref(rec) -> str:
    """Stable reference for an account; never a credential."""
    return (rec.get("account_id") or rec.get("username")
            or f"row-{rec.get('_row')}")
