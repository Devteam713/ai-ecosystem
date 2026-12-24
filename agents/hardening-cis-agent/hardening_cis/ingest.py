"""Intake: supplied config-check results only (JSON/CSV).

Canonical fields: host, control_id, result, exposure, checked_at,
evidence, owner. Result normalizes to pass | fail | na; anything else
is unavailable (never assumed pass). Secret-shaped rows are refused
and never echoed. Missing fields stay None and are reported in
coverage as unavailable -- never invented. No checks are run here, no
host is contacted, and no change is applied: this reads a file Erik
(or his authorized tooling) already produced.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

from .catalog import BY_ID
from .safety import row_secret_category


class IngestError(ValueError):
    pass


ALIASES = {
    "host": ["host", "hostname", "asset", "target", "device", "machine",
             "computer", "endpoint"],
    "control_id": ["control_id", "control", "check_id", "id", "rule_id",
                   "benchmark_id", "cis_id"],
    "result": ["result", "status", "outcome", "verdict", "compliance",
               "state"],
    "exposure": ["exposure", "network_exposure", "reachability", "zone"],
    "checked_at": ["checked_at", "checked", "date", "scan_date",
                   "assessed_at", "timestamp", "last_checked"],
    "evidence": ["evidence", "detail", "details", "notes", "observed",
                 "finding"],
    "owner": ["owner", "assignee", "responsible"],
}
CANONICAL = list(ALIASES)

_RESULTS = {
    "pass": "pass", "passed": "pass", "compliant": "pass", "ok": "pass",
    "true": "pass", "yes": "pass",
    "fail": "fail", "failed": "fail", "noncompliant": "fail",
    "non_compliant": "fail", "non-compliant": "fail", "false": "fail",
    "no": "fail",
    "na": "na", "n/a": "na", "not_applicable": "na",
    "not applicable": "na", "notapplicable": "na", "exempt": "na",
}
_EXPOSURES = {
    "internet": "internet", "internet-facing": "internet",
    "internet_facing": "internet", "external": "internet",
    "public": "internet", "internal": "internal", "lan": "internal",
    "private": "internal", "isolated": "isolated",
    "air-gapped": "isolated", "air_gapped": "isolated",
    "offline": "isolated",
}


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


def _normalize_row(raw: dict, mapping: dict, row_no: int) -> dict:
    def get(field):
        col = mapping.get(field)
        if col is None:
            return None
        v = raw.get(col)
        return v.strip() if isinstance(v, str) else v

    row = {"source_row": row_no}
    for field in ("host", "evidence", "owner"):
        v = get(field)
        row[field] = str(v) if v not in (None, "") else None
    cid = get("control_id")
    row["control_id"] = str(cid).strip().upper() if cid not in (None, "") else None
    control = BY_ID.get(row["control_id"]) if row["control_id"] else None
    row["control_known"] = control is not None
    row["category"] = control["category"] if control else None
    row["severity"] = control["severity"] if control else None
    row["title"] = control["title"] if control else None

    res = get("result")
    res = str(res).strip().lower() if res not in (None, "") else None
    row["result"] = _RESULTS.get(res) if res else None
    row["result_raw_unrecognized"] = (
        res if res and res not in _RESULTS else None)

    exp = get("exposure")
    exp = str(exp).strip().lower() if exp not in (None, "") else None
    row["exposure"] = _EXPOSURES.get(exp) if exp else None
    row["exposure_raw_unrecognized"] = (
        exp if exp and exp not in _EXPOSURES else None)
    row["checked_at"] = _parse_date(get("checked_at"))
    return row


class Dataset:
    def __init__(self, rows, coverage, synthetic, source):
        self.rows = rows
        self.coverage = coverage
        self.synthetic = synthetic
        self.source = source


def load_results(path, map_override: str | None = None) -> Dataset:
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
            for key in ("results", "checks", "controls", "data", "records"):
                if isinstance(data.get(key), list):
                    rows = data[key]
                    break
            if rows is None:
                raise IngestError(
                    "JSON object has no results/checks list; supply a "
                    "list of result objects")
        elif isinstance(data, list):
            rows = data
        else:
            raise IngestError("JSON must be a list of results or an object "
                              "with a results list")
        if not all(isinstance(r, dict) for r in rows):
            raise IngestError("every result must be a JSON object")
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
            # Refused, never echoed: only row number + pattern category.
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
        "rows_missing_host": sum(1 for r in rows if not r["host"]),
        "rows_missing_control_id": sum(1 for r in rows if not r["control_id"]),
        "rows_unknown_control_id": sum(
            1 for r in rows if r["control_id"] and not r["control_known"]),
        "rows_result_unavailable": sum(1 for r in rows if r["result"] is None),
        "rows_missing_exposure": sum(1 for r in rows if r["exposure"] is None),
        "rows_missing_checked_at": sum(
            1 for r in rows if r["checked_at"] is None),
        "hosts": sorted({r["host"] for r in rows if r["host"]}),
    }
    return Dataset(rows, coverage, synthetic, str(path))
