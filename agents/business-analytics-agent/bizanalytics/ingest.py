"""Ingest CSV/JSON business data with generic schema mapping.

Canonical fields: date, amount, cost, customer_id, product, channel,
quantity, stage, marketing_spend, churned.  Auto-detection matches common
header aliases; an explicit mapping always wins.  A field that cannot be
mapped stays absent -- downstream KPIs report it unavailable, never guess.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

CANONICAL = ("date", "amount", "cost", "customer_id", "product", "channel",
             "quantity", "stage", "marketing_spend", "churned")

# Alias lists are in priority order: earlier = preferred when several match.
ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "order_date", "transaction_date", "sale_date",
             "purchase_date", "invoice_date", "created_at", "timestamp",
             "day", "month", "period"),
    "amount": ("amount", "revenue", "gross_revenue", "net_revenue",
               "total_amount", "order_total", "sale_amount", "gross_sales",
               "sales", "income", "total", "value"),
    "cost": ("cost", "cogs", "total_cost", "cost_of_goods_sold", "expense",
             "expenses", "total_expense"),
    "customer_id": ("customer_id", "client_id", "user_id", "account_id",
                    "buyer_id", "customer", "customer_email", "email"),
    "product": ("product", "product_name", "item", "item_name", "sku",
                "product_id", "service", "plan"),
    "channel": ("channel", "acquisition_channel", "marketing_channel",
                "source", "platform", "store"),
    "quantity": ("quantity", "qty", "units_sold", "units", "items", "count"),
    "stage": ("stage", "funnel_stage", "funnel_step", "step"),
    "marketing_spend": ("marketing_spend", "ad_spend", "marketing_cost",
                        "acquisition_cost", "spend"),
    "churned": ("churned", "is_churned", "churn", "churn_flag", "cancelled",
                "canceled"),
}

_NUMERIC = ("amount", "cost", "quantity", "marketing_spend")
_TRUE = {"true", "yes", "y", "1", "churned", "cancelled", "canceled"}
_FALSE = {"false", "no", "n", "0", "active", "retained", ""}
_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m",
                 "%b %Y", "%B %Y", "%m-%Y")


class IngestError(ValueError):
    """Clean, user-facing ingest/mapping error (CLI exit 2)."""


def normalize_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def detect_mapping(columns: list[str]) -> dict[str, str]:
    """Map canonical field -> source column using alias priority."""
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
    """Parse ``amount=total_usd,date=when`` into {canonical: source}."""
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


def parse_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def parse_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return None
    try:  # ISO date / datetime, incl. trailing Z and offsets
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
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


@dataclass
class Dataset:
    source: str
    columns: list[str]
    mapping: dict[str, str]          # canonical -> source column
    rows: list[dict]                 # canonical values (None when unparsable)
    parse_errors: dict[str, int] = field(default_factory=dict)
    synthetic: bool = False          # labeled sample data, not real records

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def has(self, canon: str) -> bool:
        return canon in self.mapping and any(
            r.get(canon) is not None for r in self.rows)

    def values(self, canon: str) -> list:
        return [r[canon] for r in self.rows if r.get(canon) is not None]

    def coverage(self) -> dict:
        dates = self.values("date")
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
            "date_range": ({"min": min(dates).isoformat(),
                            "max": max(dates).isoformat()} if dates else None),
        }


def _normalize(raw_rows: list[dict], columns: list[str], source: str,
               override: dict[str, str], synthetic: bool) -> Dataset:
    mapping = detect_mapping(columns)
    for canon, src in override.items():
        if src not in columns:
            raise IngestError(
                f"--map {canon}={src}: column {src!r} not in data; "
                f"columns are: {', '.join(columns)}")
        # Free any canonical field that auto-detection pointed at src.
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
            if canon == "date":
                parsed = parse_date(v)
            elif canon in _NUMERIC:
                parsed = parse_number(v)
            elif canon == "churned":
                parsed = parse_bool(v)
            else:
                parsed = str(v).strip() if v not in (None, "") else None
            if parsed is None and v not in (None, ""):
                errors[canon] = errors.get(canon, 0) + 1
            row[canon] = parsed
        rows.append(row)
    return Dataset(source=source, columns=columns, mapping=mapping,
                   rows=rows, parse_errors=errors, synthetic=synthetic)


def _read_csv(text: str) -> tuple[list[dict], list[str], bool]:
    synthetic = False
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if "SYNTHETIC" in line.upper():
                synthetic = True
            continue  # leading comment lines (sample-data labels etc.)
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


def _read_json(text: str) -> tuple[list[dict], list[str], bool]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise IngestError(f"invalid JSON: {e}") from e
    synthetic = False
    if isinstance(data, dict):
        synthetic = bool(data.get("synthetic"))
        for key in ("records", "data", "rows", "items"):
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
    suffix = p.suffix.lower()
    if suffix == ".json" or text.lstrip()[:1] in "[{":
        raw, columns, synthetic = _read_json(text)
    else:
        raw, columns, synthetic = _read_csv(text)
    if not raw:
        pass  # empty live export is valid: KPIs report unavailable
    return _normalize(raw, columns, str(path), override, synthetic)
