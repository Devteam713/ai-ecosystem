"""Ingest deals/leads and activities from CSV/JSON the user supplies.

Canonical deal fields: id, name, company, email, source, stage, value,
probability, created_date, updated_date, last_activity_date,
expected_close_date, close_date, next_follow_up_date, owner, employees,
engagement_score, activity_count.
A leading '# SYNTHETIC' comment in a CSV labels the dataset synthetic in
every output. Missing fields stay missing (None) — never invented.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

STAGES = ["new", "contacted", "qualified", "proposal", "negotiation",
          "won", "lost"]
OPEN_STAGES = STAGES[:5]
STAGE_PROBABILITY = {"new": 0.05, "contacted": 0.10, "qualified": 0.25,
                     "proposal": 0.50, "negotiation": 0.75,
                     "won": 1.0, "lost": 0.0}
_STAGE_SYNONYMS = {
    "lead": "new", "new_lead": "new", "inbound": "new",
    "working": "contacted", "in_progress": "contacted",
    "mql": "qualified", "sql": "qualified", "discovery": "qualified",
    "quoted": "proposal", "quote_sent": "proposal",
    "proposal_sent": "proposal", "contract": "negotiation",
    "closed_won": "won", "closedwon": "won", "customer": "won",
    "closed_lost": "lost", "closedlost": "lost", "dead": "lost",
}

ALIASES = {
    "id": ["id", "deal_id", "lead_id", "opportunity_id", "crm_id"],
    "name": ["name", "deal_name", "lead_name", "contact", "contact_name",
             "title"],
    "company": ["company", "account", "organization", "organisation",
                "business"],
    "email": ["email", "contact_email", "email_address"],
    "source": ["source", "lead_source", "channel", "origin", "campaign"],
    "stage": ["stage", "deal_stage", "pipeline_stage", "status"],
    "value": ["value", "deal_value", "amount", "opportunity_value",
              "revenue", "deal_amount", "budget"],
    "probability": ["probability", "win_probability", "close_probability",
                    "likelihood"],
    "created_date": ["created_date", "created", "create_date", "date_created",
                     "opened_date"],
    "updated_date": ["updated_date", "updated", "modified_date",
                     "last_modified"],
    "last_activity_date": ["last_activity_date", "last_activity",
                           "last_contact_date", "last_contacted"],
    "expected_close_date": ["expected_close_date", "close_date_expected",
                            "expected_close", "forecast_close_date"],
    "close_date": ["close_date", "closed_date", "won_date", "closed_on"],
    "next_follow_up_date": ["next_follow_up_date", "follow_up_date",
                            "next_followup", "followup_date", "due_date",
                            "next_action_date"],
    "owner": ["owner", "assigned_to", "rep", "sales_rep", "assignee"],
    "employees": ["employees", "company_size", "employee_count",
                  "headcount"],
    "engagement_score": ["engagement_score", "engagement",
                         "activity_score"],
    "activity_count": ["activity_count", "activities", "touch_count",
                       "touches"],
}
FIELDS = list(ALIASES)
DATE_FIELDS = {"created_date", "updated_date", "last_activity_date",
               "expected_close_date", "close_date", "next_follow_up_date"}
NUMBER_FIELDS = {"value", "probability", "employees", "engagement_score",
                 "activity_count"}

ACTIVITY_ALIASES = {
    "deal_id": ["deal_id", "lead_id", "id", "opportunity_id"],
    "date": ["date", "activity_date", "created_date", "timestamp"],
    "type": ["type", "activity_type", "kind"],
    "note": ["note", "notes", "description", "summary"],
    "owner": ["owner", "rep", "by", "assigned_to"],
}


class IngestError(ValueError):
    pass


def _norm(header: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(header).strip().lower()).strip("_")


def normalize_stage(raw) -> str | None:
    if raw is None or str(raw).strip() == "":
        return None
    s = _norm(raw)
    if s in STAGES:
        return s
    return _STAGE_SYNONYMS.get(s)  # unknown stage -> None, reported as parse error


def parse_number(raw):
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip().replace("$", "").replace(",", "").replace("%", "")
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def parse_date(raw):
    if raw is None or raw == "":
        return None
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d",
                "%m/%d/%Y", "%m-%d-%Y", "%d %b %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s[:19] if "T" in s else s, fmt).date()
        except ValueError:
            continue
    return None


def _read_raw(path) -> tuple[list[dict], bool, list[str]]:
    p = Path(path)
    if not p.exists():
        raise IngestError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "synthetic" in text[:500].lower() and (
        text.lstrip().startswith("#") or '"synthetic": true' in text[:500].lower()
        or '"synthetic":true' in text[:500].lower())
    if p.suffix.lower() == ".json" or text.lstrip().startswith(("[", "{")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e}") from e
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            rows = None
            for key in ("deals", "leads", "records", "data", "rows",
                        "activities"):
                if isinstance(data.get(key), list):
                    rows = data[key]
                    break
            if rows is None:
                raise IngestError(
                    "JSON object must contain a list under deals/leads/"
                    "records/data/rows/activities")
        elif isinstance(data, list):
            rows = data
        else:
            raise IngestError("JSON must be a list of objects or an object "
                              "containing one")
        if not all(isinstance(r, dict) for r in rows):
            raise IngestError("every JSON record must be an object")
        headers = list(dict.fromkeys(k for r in rows for k in r))
        return rows, synthetic, headers
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError(f"no data rows in {path}")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError(f"no header row in {path}")
    return list(reader), synthetic, list(reader.fieldnames)


def _map_headers(headers, aliases, override=None):
    normed = {_norm(h): h for h in headers}
    mapping = {}
    if override:
        for pair in override.split(","):
            if "=" not in pair:
                raise IngestError(f"--map entry {pair!r} must be field=column")
            field, col = (x.strip() for x in pair.split("=", 1))
            if field not in aliases:
                raise IngestError(
                    f"unknown field {field!r}; canonical fields: "
                    + ", ".join(aliases))
            if _norm(col) not in normed:
                raise IngestError(
                    f"column {col!r} not in file; columns: "
                    + ", ".join(headers))
            mapping[field] = normed[_norm(col)]
    for field, names in aliases.items():
        if field in mapping:
            continue
        for name in names:
            if name in normed:
                mapping[field] = normed[name]
                break
    return mapping


class Dataset:
    def __init__(self, deals, mapping, synthetic, parse_errors, source):
        self.deals = deals
        self.mapping = mapping
        self.synthetic = synthetic
        self.parse_errors = parse_errors
        self.source = str(source)

    @property
    def row_count(self):
        return len(self.deals)

    def coverage(self) -> dict:
        dates = [d[f] for d in self.deals for f in
                 ("created_date", "last_activity_date") if d.get(f)]
        return {
            "source_file": self.source,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not "
                           "real CRM records" if self.synthetic
                           else "user-supplied data"),
            "synthetic": self.synthetic,
            "rows": self.row_count,
            "mapped_fields": self.mapping,
            "missing_fields": [f for f in FIELDS if f not in self.mapping],
            "parse_errors": self.parse_errors,
            "date_range": ([min(dates).isoformat(), max(dates).isoformat()]
                           if dates else None),
        }


def load_dataset(path, map_override=None) -> Dataset:
    raw, synthetic, headers = _read_raw(path)
    mapping = _map_headers(headers, ALIASES, map_override)
    if "stage" not in mapping and "name" not in mapping and "id" not in mapping:
        raise IngestError(
            "could not map id/name/stage from columns: " + ", ".join(headers)
            + " (use --map field=column)")
    deals, errors = [], {}
    for i, row in enumerate(raw):
        deal = {}
        for field in FIELDS:
            col = mapping.get(field)
            raw_v = row.get(col) if col else None
            if raw_v is not None and str(raw_v).strip() == "":
                raw_v = None
            if field == "stage":
                v = normalize_stage(raw_v)
                if raw_v is not None and v is None:
                    errors["stage"] = errors.get("stage", 0) + 1
            elif field in DATE_FIELDS:
                v = parse_date(raw_v)
                if raw_v is not None and v is None:
                    errors[field] = errors.get(field, 0) + 1
            elif field in NUMBER_FIELDS:
                v = parse_number(raw_v)
                if raw_v is not None and v is None:
                    errors[field] = errors.get(field, 0) + 1
                if field == "probability" and v is not None and v > 1:
                    v = v / 100.0  # accept 75 as 75%
                if field == "probability" and v is not None:
                    v = min(max(v, 0.0), 1.0)
            else:
                v = str(raw_v).strip() if raw_v is not None else None
            deal[field] = v
        if deal["id"] is None:
            deal["id"] = f"row-{i + 1}"  # positional id, labeled as such
            deal["id_source"] = "assigned_by_row_position"
        else:
            deal["id_source"] = "supplied"
        deals.append(deal)
    return Dataset(deals, mapping, synthetic, errors, path)


def load_activities(path) -> tuple[list[dict], bool]:
    raw, synthetic, headers = _read_raw(path)
    mapping = _map_headers(headers, ACTIVITY_ALIASES)
    acts = []
    for row in raw:
        a = {}
        for field in ACTIVITY_ALIASES:
            col = mapping.get(field)
            v = row.get(col) if col else None
            if field == "date":
                a[field] = parse_date(v)
            else:
                a[field] = str(v).strip() if v not in (None, "") else None
        acts.append(a)
    return acts, synthetic


def serialize_deal(deal: dict) -> dict:
    out = {}
    for k, v in deal.items():
        out[k] = v.isoformat() if isinstance(v, date) else v
    return out


def export_deals(deals, out_path) -> dict:
    p = Path(out_path)
    rows = [serialize_deal(d) for d in deals]
    if p.suffix.lower() == ".json":
        p.write_text(json.dumps({"deals": rows}, indent=2), encoding="utf-8")
        fmt = "json"
    elif p.suffix.lower() == ".csv":
        fields = FIELDS
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow({f: ("" if r.get(f) is None else r[f])
                            for f in fields})
        fmt = "csv"
    else:
        raise IngestError("export path must end in .csv or .json")
    return {"written": str(p), "format": fmt, "rows": len(rows)}
