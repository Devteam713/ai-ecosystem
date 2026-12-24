"""Intake: supplied threat-intel register only (JSON/CSV).

Canonical fields: indicator_type, indicator_value, source, confidence,
first_seen, last_seen, expiry, status, tags, sector, stack, title,
description. No feed is fetched and no indicator is looked up,
resolved, or contacted -- this reads a register Erik already has.
Indicator values are stored refanged ONLY as an internal dedupe key
(`_key_value`, stripped from every public view) and are defanged in
all output. Secret-shaped rows are refused and never echoed. Missing
fields stay None and are reported in coverage as unavailable.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

from .safety import defang, refang, row_secret_category


class IngestError(ValueError):
    pass


ALIASES = {
    "indicator_type": ["indicator_type", "type", "ioc_type", "kind"],
    "indicator_value": ["indicator_value", "indicator", "ioc", "value",
                        "observable"],
    "source": ["source", "feed", "provider", "origin", "reporter"],
    "confidence": ["confidence", "confidence_score", "score", "reliability"],
    "first_seen": ["first_seen", "first_observed", "created", "date_added"],
    "last_seen": ["last_seen", "last_observed", "updated", "modified"],
    "expiry": ["expiry", "expires", "expiration", "valid_until", "ttl_date"],
    "status": ["status", "state", "lifecycle"],
    "tags": ["tags", "tag", "labels", "keywords"],
    "sector": ["sector", "industry", "target_sector"],
    "stack": ["stack", "technology", "technologies", "platform",
              "affected_product", "product"],
    "title": ["title", "name", "summary"],
    "description": ["description", "detail", "details", "notes", "context"],
}
CANONICAL = list(ALIASES)

_TYPES = {
    "ip": "ipv4", "ipv4": "ipv4", "ip_address": "ipv4", "ipv6": "ipv6",
    "domain": "domain", "hostname": "domain", "fqdn": "domain",
    "url": "url", "uri": "url", "email": "email",
    "email_address": "email", "md5": "hash_md5", "hash_md5": "hash_md5",
    "sha1": "hash_sha1", "hash_sha1": "hash_sha1",
    "sha256": "hash_sha256", "hash_sha256": "hash_sha256",
    "hash": "file_hash", "file_hash": "file_hash",
    "filename": "filename", "file_name": "filename", "cve": "cve",
}
_CONFIDENCE_WORDS = {"high": 85, "medium": 60, "moderate": 60, "low": 30}
_STATUSES = {"active": "active", "revoked": "revoked",
             "withdrawn": "revoked", "retracted": "revoked",
             "expired": "expired", "inactive": "inactive"}


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def _parse_date(value):
    if value in (None, "") or isinstance(value, (int, float)):
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%m/%d/%Y"):
        try:
            return datetime.strptime(
                text[:19] if ("T" in text or " " in text) else text,
                fmt).date()
        except ValueError:
            continue
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def parse_map_override(text: str | None) -> dict:
    if not text:
        return {}
    out = {}
    for pair in text.split(","):
        if "=" not in pair:
            raise IngestError(f"bad --map entry {pair!r}, expected field=column")
        field, col = (s.strip() for s in pair.split("=", 1))
        if field not in CANONICAL:
            raise IngestError(
                f"unknown canonical field {field!r}; expected one of {CANONICAL}")
        out[field] = col
    return out


def infer_type(refanged_value: str) -> str | None:
    """Obvious-shape inference, always labeled inferred downstream."""
    v = refanged_value
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", v):
        return "ipv4"
    if re.match(r"https?://", v):
        return "url"
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        return "email"
    if re.fullmatch(r"[0-9a-f]{64}", v):
        return "hash_sha256"
    if re.fullmatch(r"[0-9a-f]{40}", v):
        return "hash_sha1"
    if re.fullmatch(r"[0-9a-f]{32}", v):
        return "hash_md5"
    if re.fullmatch(r"cve-\d{4}-\d{4,}", v):
        return "cve"
    if re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", v):
        return "domain"
    return None


def _split_list(value) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, list):
        return [str(v).strip().lower() for v in value if str(v).strip()]
    return [s.strip().lower() for s in re.split(r"[;,|]", str(value))
            if s.strip()]


def _normalize_row(raw: dict, mapping: dict, row_no: int) -> dict:
    def get(field):
        col = mapping.get(field)
        if col is None:
            return None
        v = raw.get(col)
        return v.strip() if isinstance(v, str) else v

    row = {"source_row": row_no}
    value = get("indicator_value")
    value = str(value).strip() if value not in (None, "") else None
    row["_key_value"] = refang(value) if value else None
    row["indicator_defanged"] = defang(value) if value else None

    raw_type = get("indicator_type")
    raw_type = (str(raw_type).strip().lower().replace(" ", "_")
                if raw_type not in (None, "") else None)
    row["indicator_type"] = _TYPES.get(raw_type) if raw_type else None
    row["indicator_type_source"] = "supplied" if row["indicator_type"] else None
    row["indicator_type_raw_unrecognized"] = (
        raw_type if raw_type and not row["indicator_type"] else None)
    if row["indicator_type"] is None and row["_key_value"]:
        inferred = infer_type(row["_key_value"])
        if inferred:
            row["indicator_type"] = inferred
            row["indicator_type_source"] = "inferred_from_shape"

    for field in ("source", "title", "description", "sector"):
        v = get(field)
        row[field] = str(v) if v not in (None, "") else None
    if row["sector"]:
        row["sector"] = row["sector"].strip().lower()
    row["tags"] = _split_list(get("tags"))
    row["stack"] = _split_list(get("stack"))

    conf = get("confidence")
    row["confidence"] = None
    row["confidence_source"] = None
    if conf not in (None, ""):
        if isinstance(conf, (int, float)) or re.fullmatch(
                r"\d+(?:\.\d+)?%?", str(conf).strip()):
            num = float(str(conf).strip().rstrip("%"))
            if 0 <= num <= 1:
                num *= 100
            if 0 <= num <= 100:
                row["confidence"] = round(num, 1)
                row["confidence_source"] = "supplied_numeric_0_100"
            else:
                row["confidence_out_of_range"] = True
        elif str(conf).strip().lower() in _CONFIDENCE_WORDS:
            row["confidence"] = float(
                _CONFIDENCE_WORDS[str(conf).strip().lower()])
            row["confidence_source"] = "mapped_from_word_high85_medium60_low30"
        else:
            row["confidence_raw_unrecognized"] = str(conf).strip().lower()

    row["first_seen"] = _parse_date(get("first_seen"))
    row["last_seen"] = _parse_date(get("last_seen"))
    row["expiry"] = _parse_date(get("expiry"))
    status = get("status")
    status = str(status).strip().lower() if status not in (None, "") else None
    row["status_supplied"] = _STATUSES.get(status) if status else None
    row["status_raw_unrecognized"] = (
        status if status and status not in _STATUSES else None)
    return row


class Dataset:
    def __init__(self, rows, coverage, synthetic, source):
        self.rows = rows
        self.coverage = coverage
        self.synthetic = synthetic
        self.source = source


def load_intel(path, map_override: str | None = None) -> Dataset:
    p = Path(path)
    if not p.is_file():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "synthetic" in text[:2000].lower()
    overrides = parse_map_override(map_override)

    if p.suffix.lower() == ".json" or text.lstrip()[:1] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise IngestError(f"invalid JSON in {path}: {exc}") from exc
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            rows = None
            for key in ("indicators", "intel", "iocs", "results", "data",
                        "records"):
                if isinstance(data.get(key), list):
                    rows = data[key]
                    break
            if rows is None:
                raise IngestError(
                    "JSON object has no indicators/intel list; supply a "
                    "list of indicator objects")
        elif isinstance(data, list):
            rows = data
        else:
            raise IngestError("JSON must be a list of indicators or an "
                              "object with an indicators list")
        if not all(isinstance(r, dict) for r in rows):
            raise IngestError("every indicator must be a JSON object")
        raw_rows = rows
        columns = sorted({k for r in rows for k in r})
    else:
        lines = [ln for ln in text.splitlines()
                 if not ln.lstrip().startswith("#")]
        if not lines:
            raise IngestError(f"no data rows in {path}")
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                          delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
        if not reader.fieldnames:
            raise IngestError(f"no header row in {path}")
        columns = [c for c in reader.fieldnames if c]
        raw_rows = list(reader)

    norm_to_actual = {_norm_header(c): c for c in columns}
    mapping, missing = {}, []
    for field in CANONICAL:
        if field in overrides:
            want = overrides[field]
            if want not in columns and _norm_header(want) not in norm_to_actual:
                raise IngestError(
                    f"--map {field}={want}: column not present; "
                    f"actual columns: {columns}")
            mapping[field] = norm_to_actual.get(_norm_header(want), want)
            continue
        hit = next((norm_to_actual[a] for a in ALIASES[field]
                    if a in norm_to_actual), None)
        if hit:
            mapping[field] = hit
        else:
            missing.append(field)

    rows, refused = [], []
    for i, raw in enumerate(raw_rows):
        cat = row_secret_category(raw)
        if cat:
            refused.append({"source_row": i + 1, "reason_category": cat,
                            "note": "secret-shaped value refused, not echoed"})
            continue
        rows.append(_normalize_row(raw, mapping, i + 1))

    coverage = {
        "source": str(path),
        "rows_supplied": len(raw_rows),
        "rows_accepted": len(rows),
        "rows_refused_secret_shaped": refused,
        "synthetic_sample": synthetic,
        "mapped_fields": mapping,
        "missing_fields": missing,
        "missing_fields_note": (
            "missing = unavailable, never invented" if missing else None),
        "rows_missing_indicator_value": sum(
            1 for r in rows if not r["_key_value"]),
        "rows_type_unavailable": sum(
            1 for r in rows if not r["indicator_type"]),
        "rows_type_inferred": sum(
            1 for r in rows
            if r["indicator_type_source"] == "inferred_from_shape"),
        "rows_missing_source": sum(1 for r in rows if not r["source"]),
        "rows_missing_confidence": sum(
            1 for r in rows if r["confidence"] is None),
        "rows_missing_expiry": sum(1 for r in rows if r["expiry"] is None),
        "rows_missing_first_seen": sum(
            1 for r in rows if r["first_seen"] is None),
        "rows_missing_last_seen": sum(
            1 for r in rows if r["last_seen"] is None),
    }
    return Dataset(rows, coverage, synthetic, str(path))
