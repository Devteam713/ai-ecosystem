"""Ingest ticket exports (CSV/JSON) Erik supplies. Stdlib only.

Canonical fields are mapped from common aliases or an explicit
--map field=column override. Missing fields stay missing and are
reported in coverage; nothing is invented. A leading '# SYNTHETIC'
comment (CSV) or "synthetic": true (JSON object) labels sample data.
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

CANONICAL = ["ticket_id", "created_at", "subject", "body", "customer",
             "priority", "status", "category", "assignee", "channel",
             "first_response_at", "resolved_at", "csat"]

ALIASES = {
    "ticket_id": ["ticket_id", "id", "ticket", "ticket_number", "case_id"],
    "created_at": ["created_at", "created", "opened_at", "date_created",
                   "submitted_at", "timestamp", "date"],
    "subject": ["subject", "title", "summary", "issue"],
    "body": ["body", "description", "message", "details", "text"],
    "customer": ["customer", "customer_name", "requester", "name", "email",
                 "customer_id", "requester_email"],
    "priority": ["priority", "urgency", "severity"],
    "status": ["status", "state"],
    "category": ["category", "type", "topic", "queue"],
    "assignee": ["assignee", "agent", "owner", "assigned_to"],
    "channel": ["channel", "source", "via"],
    "first_response_at": ["first_response_at", "first_reply_at",
                          "responded_at", "first_response"],
    "resolved_at": ["resolved_at", "closed_at", "resolution_date",
                    "completed_at", "resolved"],
    "csat": ["csat", "csat_score", "satisfaction", "satisfaction_score",
             "rating", "score"],
}
DATE_FIELDS = {"created_at", "first_response_at", "resolved_at"}


class IngestError(ValueError):
    pass


def _norm(name) -> str:
    return "_".join(str(name).strip().lower().replace("-", " ").split())


def parse_datetime(value):
    """ISO / common formats -> naive datetime (aware converted to UTC).
    Returns None when unparseable/missing; caller counts parse errors."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip()
        dt = None
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                        "%m/%d/%Y %H:%M", "%m/%d/%Y", "%d/%m/%Y"):
                try:
                    dt = datetime.strptime(s, fmt)
                    break
                except ValueError:
                    continue
        if dt is None:
            return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def normalize_priority(value):
    if value is None or not str(value).strip():
        return None
    v = str(value).strip().lower()
    if v in ("urgent", "critical", "p1", "1", "highest", "emergency"):
        return "urgent"
    if v in ("high", "p2", "2"):
        return "high"
    if v in ("normal", "medium", "med", "p3", "3", "standard"):
        return "normal"
    if v in ("low", "p4", "4", "lowest"):
        return "low"
    return None  # unknown priority is unavailable, never guessed


def normalize_status(value):
    if value is None or not str(value).strip():
        return None
    v = "_".join(str(value).strip().lower().replace("-", " ").split())
    aliases = {"new": "open", "opened": "open", "in_progress": "in_progress",
               "working": "in_progress", "pending": "pending",
               "waiting": "pending", "on_hold": "pending",
               "resolved": "resolved", "closed": "closed", "done": "closed",
               "solved": "resolved", "reopened": "reopened", "open": "open"}
    return aliases.get(v, v)


OPEN_STATUSES = {"open", "in_progress", "pending", "reopened"}
CLOSED_STATUSES = {"resolved", "closed"}


@dataclass
class Dataset:
    rows: list = field(default_factory=list)
    mapping: dict = field(default_factory=dict)
    synthetic: bool = False
    parse_errors: dict = field(default_factory=dict)
    source: str = ""

    @property
    def row_count(self):
        return len(self.rows)

    def coverage(self) -> dict:
        mapped = [f for f in CANONICAL if f in self.mapping]
        missing = [f for f in CANONICAL if f not in self.mapping]
        present = {f: sum(1 for r in self.rows if r.get(f) is not None)
                   for f in CANONICAL}
        dates = [r["created_at"] for r in self.rows if r.get("created_at")]
        return {
            "rows": self.row_count,
            "synthetic_sample": self.synthetic,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not "
                           "real customer records" if self.synthetic
                           else "user-supplied export"),
            "mapped_fields": mapped,
            "missing_fields": missing,
            "field_coverage_counts": present,
            "parse_errors": dict(self.parse_errors),
            "created_range": ([min(dates).isoformat(), max(dates).isoformat()]
                              if dates else None),
            "note": "Missing fields are unavailable, never invented.",
        }


def _typed(field_name, value, errors):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if field_name in DATE_FIELDS:
        dt = parse_datetime(value)
        if dt is None:
            errors[field_name] = errors.get(field_name, 0) + 1
        return dt
    if field_name == "priority":
        p = normalize_priority(value)
        if p is None:
            errors[field_name] = errors.get(field_name, 0) + 1
        return p
    if field_name == "status":
        return normalize_status(value)
    if field_name == "csat":
        try:
            score = float(str(value).strip().split("/")[0])
        except ValueError:
            errors[field_name] = errors.get(field_name, 0) + 1
            return None
        if not 1 <= score <= 5:
            errors[field_name] = errors.get(field_name, 0) + 1
            return None
        return score
    return str(value).strip()


def _build(records, mapping, synthetic, source):
    errors, rows = {}, []
    for rec in records:
        row = {f: None for f in CANONICAL}
        for canon, col in mapping.items():
            row[canon] = _typed(canon, rec.get(col), errors)
        rows.append(row)
    return Dataset(rows=rows, mapping=mapping, synthetic=synthetic,
                   parse_errors=errors, source=source)


def _resolve_mapping(columns, map_override):
    norm_to_col = {_norm(c): c for c in columns}
    mapping = {}
    if map_override:
        for pair in str(map_override).split(","):
            if "=" not in pair:
                raise IngestError(f"bad --map entry {pair!r}, want field=column")
            canon, col = [x.strip() for x in pair.split("=", 1)]
            if canon not in CANONICAL:
                raise IngestError(
                    f"unknown canonical field {canon!r}; fields: {CANONICAL}")
            actual = norm_to_col.get(_norm(col))
            if actual is None:
                raise IngestError(
                    f"column {col!r} not in file; columns: {list(columns)}")
            mapping[canon] = actual
    used = set(mapping.values())
    for canon in CANONICAL:
        if canon in mapping:
            continue
        for alias in ALIASES[canon]:
            actual = norm_to_col.get(alias)
            if actual is not None and actual not in used:
                mapping[canon] = actual
                used.add(actual)
                break
    return mapping


def load_dataset(path, map_override=None) -> Dataset:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json" or text.lstrip().startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        synthetic = False
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic"))
            records = None
            for key in ("records", "data", "rows", "tickets"):
                if isinstance(data.get(key), list):
                    records = data[key]
                    break
            if records is None:
                raise IngestError("JSON object needs records/data/rows/tickets list")
        elif isinstance(data, list):
            records = data
        else:
            raise IngestError("JSON must be a list or object with a records list")
        if not records or not all(isinstance(r, dict) for r in records):
            raise IngestError("JSON records must be non-empty objects")
        columns = list(dict.fromkeys(k for r in records for k in r))
        return _build(records, _resolve_mapping(columns, map_override),
                      synthetic, str(p))
    lines, synthetic = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if "SYNTHETIC" in line.upper():
                synthetic = True
            continue
        lines.append(line)
    if not lines:
        raise IngestError("empty CSV")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("CSV has no header row")
    records = [r for r in reader if any((v or "").strip() for v in r.values())]
    if not records:
        raise IngestError("CSV has no data rows")
    return _build(records,
                  _resolve_mapping(reader.fieldnames, map_override),
                  synthetic, str(p))
