"""Ingest CSV/JSON web-traffic logs with generic schema mapping.

Canonical fields: timestamp, session_id, visitor_id, page, url, referrer,
source, medium, campaign, event, converted, duration_seconds, user_agent,
status_code, device. UTM parameters are parsed out of ``url`` (or a full-URL
``page``) to fill source/medium/campaign when those columns are absent.
A field that cannot be mapped stays absent -- downstream metrics report it
unavailable, never guess.

This is WEB traffic analytics over logs you supply. It has no live feed of
any kind; road/vehicle traffic would need a separate connector (see README).
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

CANONICAL = ("timestamp", "session_id", "visitor_id", "page", "url",
             "referrer", "source", "medium", "campaign", "event",
             "converted", "duration_seconds", "user_agent", "status_code",
             "device")

ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": ("timestamp", "datetime", "date_time", "time", "date",
                  "created_at", "event_time", "hit_time", "ts"),
    "session_id": ("session_id", "session", "sid", "visit_id"),
    "visitor_id": ("visitor_id", "user_id", "client_id", "visitor",
                   "user", "cookie_id", "anonymous_id"),
    "page": ("page", "page_path", "path", "pagepath", "request_uri",
             "uri", "pathname"),
    "url": ("url", "full_url", "page_url", "page_location", "location",
            "href", "request_url"),
    "referrer": ("referrer", "referer", "referrer_url", "referer_url",
                 "http_referer", "http_referrer", "ref"),
    "source": ("source", "utm_source", "traffic_source", "session_source"),
    "medium": ("medium", "utm_medium", "traffic_medium", "session_medium"),
    "campaign": ("campaign", "utm_campaign", "campaign_name",
                 "session_campaign"),
    "event": ("event", "event_name", "event_type", "action", "stage",
              "funnel_stage", "step"),
    "converted": ("converted", "is_conversion", "conversion", "goal",
                  "goal_completed"),
    "duration_seconds": ("duration_seconds", "duration", "time_on_page",
                         "session_duration", "engagement_time_seconds"),
    "user_agent": ("user_agent", "ua", "agent", "browser_agent"),
    "status_code": ("status_code", "status", "http_status", "response_code"),
    "device": ("device", "device_category", "device_type"),
}

_NUMERIC = ("duration_seconds", "status_code")
_TRUE = {"true", "yes", "y", "1", "converted", "completed"}
_FALSE = {"false", "no", "n", "0", ""}
_TS_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
               "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d",
               "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y",
               "%d/%b/%Y:%H:%M:%S %z", "%d/%b/%Y:%H:%M:%S")


class IngestError(ValueError):
    """Clean, user-facing ingest/mapping error (CLI exit 2)."""


def normalize_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def detect_mapping(columns: list[str]) -> dict[str, str]:
    by_norm: dict[str, str] = {}
    for col in columns:
        by_norm.setdefault(normalize_header(col), col)
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for canon in CANONICAL:
        for alias in ALIASES[canon]:
            src = by_norm.get(alias)
            if src is not None and src not in used:
                mapping[canon] = src
                used.add(src)
                break
    return mapping


def parse_map_override(text: str | None) -> dict[str, str]:
    if not text:
        return {}
    out: dict[str, str] = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise IngestError(f"bad --map entry {part!r}; expected field=column")
        canon, src = (p.strip() for p in part.split("=", 1))
        if canon not in CANONICAL:
            raise IngestError(
                f"unknown field {canon!r} in --map; canonical fields: "
                + ", ".join(CANONICAL))
        if not src:
            raise IngestError(f"empty column for field {canon!r} in --map")
        out[canon] = src
    return out


def parse_timestamp(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Epoch seconds (or ms) -- only plausible ranges, else unavailable.
        v = float(value)
        if v > 1e12:
            v /= 1000.0
        if 0 < v < 4102444800:  # before 2100-01-01 UTC
            try:
                return datetime.utcfromtimestamp(v)
            except (OverflowError, OSError, ValueError):
                return None
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.replace(tzinfo=None)
    except ValueError:
        pass
    for fmt in _TS_FORMATS:
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=None)
        except ValueError:
            continue
    return None


def parse_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_bool(value) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in _TRUE:
        return True
    if s in _FALSE:
        return False
    return None


def parse_utm(url: str | None) -> dict[str, str]:
    """Extract utm_* parameters from a URL. {} when absent/unparsable."""
    if not url:
        return {}
    try:
        qs = parse_qs(urlparse(str(url)).query)
    except ValueError:
        return {}
    out = {}
    for key in ("utm_source", "utm_medium", "utm_campaign", "utm_term",
                "utm_content"):
        vals = qs.get(key)
        if vals and vals[0].strip():
            out[key] = vals[0].strip()
    return out


def url_path(url: str | None) -> str | None:
    if not url:
        return None
    s = str(url).strip()
    if s.startswith(("http://", "https://")):
        return urlparse(s).path or "/"
    # Bare path possibly carrying a query string: keep the path part.
    return s.split("?", 1)[0] or "/"


def referrer_domain(referrer: str | None) -> str | None:
    if not referrer:
        return None
    s = str(referrer).strip()
    if not s or s.lower() in ("(direct)", "direct", "none", "-"):
        return None
    host = urlparse(s if "://" in s else "//" + s).hostname
    return host.lower() if host else None


@dataclass
class Dataset:
    source: str
    columns: list[str]
    mapping: dict[str, str]
    rows: list[dict]
    parse_errors: dict[str, int] = field(default_factory=dict)
    synthetic: bool = False

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def has(self, canon: str) -> bool:
        return canon in self.mapping and any(
            r.get(canon) is not None for r in self.rows)

    def values(self, canon: str) -> list:
        return [r[canon] for r in self.rows if r.get(canon) is not None]

    def coverage(self) -> dict:
        stamps = self.values("timestamp")
        return {
            "source": self.source,
            "synthetic_sample": self.synthetic,
            "rows": self.row_count,
            "columns": self.columns,
            "mapping": dict(self.mapping),
            "mapped_fields": sorted(self.mapping),
            "missing_fields": [c for c in CANONICAL if c not in self.mapping],
            "unmapped_columns": [c for c in self.columns
                                 if c not in self.mapping.values()],
            "parse_errors": dict(self.parse_errors),
            "timestamp_range": (
                {"min": min(stamps).isoformat(sep=" "),
                 "max": max(stamps).isoformat(sep=" ")} if stamps else None),
            "note": "web traffic from supplied logs only; no live feed",
        }


def _normalize(raw_rows, columns, source, override, synthetic) -> Dataset:
    mapping = detect_mapping(columns)
    for canon, src in override.items():
        if src not in columns:
            raise IngestError(
                f"--map {canon}={src}: column {src!r} not in data; "
                f"columns are: {', '.join(columns)}")
        for other, other_src in list(mapping.items()):
            if other_src == src and other != canon:
                del mapping[other]
        mapping[canon] = src
    rows: list[dict] = []
    errors: dict[str, int] = {}
    for raw in raw_rows:
        row: dict = {}
        for canon, src in mapping.items():
            v = raw.get(src)
            if canon == "timestamp":
                parsed = parse_timestamp(v)
            elif canon in _NUMERIC:
                parsed = parse_number(v)
            elif canon == "converted":
                parsed = parse_bool(v)
            else:
                parsed = str(v).strip() if v not in (None, "") else None
            if parsed is None and v not in (None, ""):
                errors[canon] = errors.get(canon, 0) + 1
            row[canon] = parsed
        # UTM parsing: fill source/medium/campaign from url (or full page).
        utm = parse_utm(row.get("url")) or parse_utm(row.get("page"))
        row["utm"] = utm
        for canon, key in (("source", "utm_source"), ("medium", "utm_medium"),
                           ("campaign", "utm_campaign")):
            if not row.get(canon) and utm.get(key):
                row[canon] = utm[key]
                row.setdefault("_derived", []).append(canon + "_from_utm")
        # Page path from url when page itself is absent or a full URL.
        if row.get("page"):
            row["page"] = url_path(row["page"])
        elif row.get("url"):
            row["page"] = url_path(row["url"])
        rows.append(row)
    return Dataset(source=source, columns=columns, mapping=mapping,
                   rows=rows, parse_errors=errors, synthetic=synthetic)


def _read_csv(text: str):
    synthetic, lines = False, []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if "SYNTHETIC" in line.upper():
                synthetic = True
            continue
        lines.append(line)
    if not lines:
        raise IngestError("CSV file has no header row")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("CSV file has no header row")
    columns = [c.strip() for c in reader.fieldnames if c and c.strip()]
    rows = [{(k.strip() if k else k): v for k, v in r.items() if k}
            for r in reader if any(v not in (None, "") for v in r.values())]
    return rows, columns, synthetic


def _read_json(text: str):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    synthetic = False
    if isinstance(data, dict):
        synthetic = bool(data.get("synthetic"))
        for key in ("records", "data", "rows", "items", "hits", "events"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            data = [data]
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise IngestError("JSON must be a list of objects, or an object with "
                          "a records/data/rows list")
    columns: list[str] = []
    for r in data:
        for k in r:
            if k not in columns:
                columns.append(k)
    return data, columns, synthetic


def load_dataset(path: str | Path,
                 map_override: dict[str, str] | str | None = None) -> Dataset:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    override = (parse_map_override(map_override)
                if isinstance(map_override, str) else (map_override or {}))
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json" or text.lstrip()[:1] in "[{":
        raw, columns, synthetic = _read_json(text)
    else:
        raw, columns, synthetic = _read_csv(text)
    if not raw:
        raise IngestError(f"no data rows in {path}")
    return _normalize(raw, columns, str(path), override, synthetic)
