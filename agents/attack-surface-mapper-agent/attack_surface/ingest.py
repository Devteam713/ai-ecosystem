"""Intake: import supplied asset/domain/cert records from JSON/CSV only.

Canonical fields: asset, record_type, target, service, owner,
internet_facing, port, protocol, cert_expiry, cert_issuer, target_status,
resolves, status, first_seen, last_seen, environment. Common export
header aliases are auto-mapped; --map overrides. Missing fields stay
None and are reported in coverage as unavailable -- never invented.
Secret-shaped values are refused and never echoed. This module performs
no DNS resolution and no network access: it reads a file Erik (or his
authorized inventory tooling) already produced.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

from .secrets import scrub


class IngestError(ValueError):
    pass


ALIASES = {
    "asset": ["asset", "hostname", "host", "domain", "subdomain", "fqdn",
              "name", "resource", "url"],
    "record_type": ["record_type", "dns_record_type", "type", "record"],
    "target": ["target", "cname_target", "points_to", "value",
               "dns_value", "destination"],
    "service": ["service", "application", "app", "product", "platform"],
    "owner": ["owner", "team", "assignee", "responsible"],
    "internet_facing": ["internet_facing", "public", "external",
                        "exposed", "exposure", "reachability"],
    "port": ["port"],
    "protocol": ["protocol", "scheme"],
    "cert_expiry": ["cert_expiry", "certificate_expiry", "cert_not_after",
                    "not_after", "tls_expiry", "ssl_expiry", "expires"],
    "cert_issuer": ["cert_issuer", "issuer", "ca"],
    "target_status": ["target_status", "cname_status", "claim_status",
                      "provider_status"],
    "resolves": ["resolves", "resolvable", "dns_resolves"],
    "status": ["status", "state", "lifecycle"],
    "first_seen": ["first_seen", "discovered", "date_found"],
    "last_seen": ["last_seen", "last_observed"],
    "environment": ["environment", "env", "zone"],
}
CANONICAL = list(ALIASES)

_TRUE = {"true", "yes", "y", "1", "internet", "internet-facing",
         "internet_facing", "external", "public", "exposed"}
_FALSE = {"false", "no", "n", "0", "internal", "private", "lan",
          "isolated", "air-gapped", "offline"}


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def parse_date(value):
    if value in (None, "") or isinstance(value, (int, float)):
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%m/%d/%Y", "%b %d %Y", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return None
    text = str(value).strip().lower()
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    return None  # unrecognized -> unavailable, never guessed


def _parse_port(value):
    try:
        port = int(value)
    except (TypeError, ValueError):
        return None
    return port if 0 < port <= 65535 else None


def _normalize_row(raw: dict, header_map: dict) -> dict:
    row = {}
    for canonical in CANONICAL:
        value = None
        for key in header_map.get(canonical, []):
            if raw.get(key) not in (None, ""):
                value = raw[key]
                break
        row[canonical] = value
    for field in ("asset", "record_type", "target", "service", "owner",
                  "protocol", "cert_issuer", "target_status", "status",
                  "environment"):
        v = row[field]
        row[field] = str(v).strip() if v not in (None, "") else None
    if row["asset"]:
        row["asset"] = row["asset"].lower().rstrip(".")
    if row["target"]:
        row["target"] = row["target"].lower().rstrip(".")
    if row["record_type"]:
        row["record_type"] = row["record_type"].upper()
    row["internet_facing_raw"] = row["internet_facing"]
    row["internet_facing"] = _parse_bool(row["internet_facing"])
    row["resolves"] = _parse_bool(row["resolves"])
    row["port"] = _parse_port(row["port"])
    for field in ("cert_expiry", "first_seen", "last_seen"):
        row[field] = parse_date(row[field])
    return row


def _header_map(headers: list, map_override: str | None) -> dict:
    normalized = {_norm_header(h): h for h in headers}
    mapping = {}
    for canonical, aliases in ALIASES.items():
        mapping[canonical] = [normalized[a] for a in aliases
                              if a in normalized]
    if map_override:
        for pair in map_override.split(","):
            if "=" not in pair:
                raise IngestError(f"bad --map entry '{pair}' "
                                  "(want canonical=your_column)")
            canonical, column = (s.strip() for s in pair.split("=", 1))
            if canonical not in ALIASES:
                raise IngestError(f"unknown canonical field '{canonical}' "
                                  f"(allowed: {', '.join(CANONICAL)})")
            if column not in headers and _norm_header(column) \
                    not in normalized:
                raise IngestError(f"--map column '{column}' not in file "
                                  f"headers {headers}")
            mapping[canonical] = [normalized.get(_norm_header(column),
                                                 column)]
    return mapping


def load_assets(path, map_override: str | None = None) -> dict:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = False
    raw_rows: list[dict] = []
    if p.suffix.lower() == ".json" or text.lstrip().startswith(("{", "[")):
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise IngestError(f"invalid JSON in {path}: {exc}") from exc
        if isinstance(raw, dict):
            synthetic = raw.get("synthetic") is True or str(
                raw.get("data_label", "")).lower().startswith("synthetic")
            for key in ("assets", "records", "domains", "results", "data",
                        "inventory"):
                if isinstance(raw.get(key), list):
                    raw_rows = raw[key]
                    break
            else:
                raise IngestError(
                    "JSON object has no assets/records/domains/results/"
                    "data/inventory list")
        elif isinstance(raw, list):
            raw_rows = raw
        else:
            raise IngestError("JSON must be a list or an object with an "
                              "assets list")
        headers = sorted({k for r in raw_rows if isinstance(r, dict)
                          for k in r})
    else:
        lines = []
        for line in text.splitlines():
            if line.lstrip().startswith("#"):
                if "synthetic" in line.lower():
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
        reader = csv.DictReader(io.StringIO("\n".join(lines)),
                                dialect=dialect)
        headers = reader.fieldnames or []
        raw_rows = [dict(r) for r in reader]

    counter = [0]
    raw_rows = scrub(raw_rows, counter)
    header_map = _header_map(headers, map_override)
    rows, unkeyable = [], 0
    for raw in raw_rows:
        if not isinstance(raw, dict):
            unkeyable += 1
            continue
        row = _normalize_row(raw, header_map)
        if not row["asset"]:
            unkeyable += 1  # counted, excluded, never silently merged
            continue
        rows.append(row)

    coverage = {}
    for field in CANONICAL:
        present = sum(1 for r in rows if r[field] is not None)
        coverage[field] = {"present": present, "total": len(rows),
                           "unavailable": len(rows) - present}
    return {
        "source": str(path),
        "data_label": ("synthetic (labeled in source file)" if synthetic
                       else "operator-supplied (not labeled synthetic)"),
        "rows_in_file": len(raw_rows),
        "assets": rows,
        "unkeyable_rows": unkeyable,
        "secret_shaped_values_refused": counter[0],
        "coverage": coverage,
    }
