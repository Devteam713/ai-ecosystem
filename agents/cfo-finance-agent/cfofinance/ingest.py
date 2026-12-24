"""Ingest corporate financials from CSV/JSON. Stdlib only, original code.

Two input shapes are supported, both documented in README.md:

1. Wide (one row per period):
     period,revenue,cogs,opex,cash,total_assets,total_liabilities,equity,...
   Optional columns include budget_revenue/budget_cogs/budget_opex,
   operating_cash_flow/investing_cash_flow/financing_cash_flow/capex,
   units_sold, customers, new_customers, marketing_spend,
   fixed_costs, price_per_unit, variable_cost_per_unit, churn_rate_pct.

2. Long / line-item (one row per account per period):
     period,statement,account,amount[,budget_amount]
   statement is pnl | balance_sheet | cash_flow (aliases accepted);
   account names are mapped through the same alias table. Long rows are
   pivoted into the same per-period records as the wide shape.

A field that is not present stays absent. Downstream code reports it
unavailable with a reason; nothing is estimated or invented at ingest.
Aggregation for duplicate periods: flow fields (P&L, cash flow, units,
spend, budgets) are summed; balance-sheet / point-in-time fields take the
last non-empty value in file order. That rule is stated in coverage.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Canonical numeric fields, grouped by statement / purpose.
PNL_FIELDS = ("revenue", "cogs", "opex", "depreciation_amortization",
              "interest_expense", "tax_expense", "other_income")
BALANCE_FIELDS = ("cash", "accounts_receivable", "inventory",
                  "other_current_assets", "current_assets", "total_assets",
                  "accounts_payable", "current_liabilities",
                  "total_liabilities", "equity")
CASHFLOW_FIELDS = ("operating_cash_flow", "investing_cash_flow",
                   "financing_cash_flow", "capex")
BUDGET_FIELDS = ("budget_revenue", "budget_cogs", "budget_opex",
                 "budget_operating_cash_flow")
UNIT_FIELDS = ("units_sold", "customers", "new_customers", "marketing_spend",
               "fixed_costs", "price_per_unit", "variable_cost_per_unit",
               "churn_rate_pct")
CANONICAL = PNL_FIELDS + BALANCE_FIELDS + CASHFLOW_FIELDS + BUDGET_FIELDS \
    + UNIT_FIELDS

# Point-in-time fields: last value wins for a duplicated period.
_STOCK = set(BALANCE_FIELDS) | {"customers", "price_per_unit",
                                "variable_cost_per_unit", "churn_rate_pct"}

ALIASES: dict[str, tuple[str, ...]] = {
    "period": ("period", "month", "date", "fiscal_period", "year_month"),
    "revenue": ("revenue", "total_revenue", "net_revenue", "sales",
                "net_sales", "gross_revenue", "income_from_operations"),
    "cogs": ("cogs", "cost_of_goods_sold", "cost_of_sales", "direct_costs"),
    "opex": ("opex", "operating_expenses", "operating_expense",
             "total_operating_expenses", "sg_a", "sga"),
    "depreciation_amortization": ("depreciation_amortization", "depreciation",
                                  "d_a", "amortization"),
    "interest_expense": ("interest_expense", "interest", "interest_cost"),
    "tax_expense": ("tax_expense", "income_tax", "taxes", "tax"),
    "other_income": ("other_income", "other_net_income"),
    "cash": ("cash", "cash_and_equivalents", "cash_balance", "ending_cash"),
    "accounts_receivable": ("accounts_receivable", "receivables", "ar"),
    "inventory": ("inventory",),
    "other_current_assets": ("other_current_assets",),
    "current_assets": ("current_assets", "total_current_assets"),
    "total_assets": ("total_assets", "assets"),
    "accounts_payable": ("accounts_payable", "payables", "ap"),
    "current_liabilities": ("current_liabilities",
                            "total_current_liabilities"),
    "total_liabilities": ("total_liabilities", "liabilities"),
    "equity": ("equity", "shareholders_equity", "stockholders_equity",
               "total_equity", "owners_equity"),
    "operating_cash_flow": ("operating_cash_flow", "cash_from_operations",
                            "ocf", "net_cash_from_operating_activities"),
    "investing_cash_flow": ("investing_cash_flow", "cash_from_investing",
                            "icf", "net_cash_from_investing_activities"),
    "financing_cash_flow": ("financing_cash_flow", "cash_from_financing",
                            "fcf_financing",
                            "net_cash_from_financing_activities"),
    "capex": ("capex", "capital_expenditures", "capital_expenditure"),
    "budget_revenue": ("budget_revenue", "revenue_budget", "planned_revenue"),
    "budget_cogs": ("budget_cogs", "cogs_budget", "planned_cogs"),
    "budget_opex": ("budget_opex", "opex_budget", "planned_opex",
                    "budget_operating_expenses"),
    "budget_operating_cash_flow": ("budget_operating_cash_flow",
                                   "planned_operating_cash_flow"),
    "units_sold": ("units_sold", "units", "quantity_sold", "volume"),
    "customers": ("customers", "active_customers", "customer_count"),
    "new_customers": ("new_customers", "customers_acquired",
                      "new_customer_count"),
    "marketing_spend": ("marketing_spend", "marketing_expense", "ad_spend"),
    "fixed_costs": ("fixed_costs", "fixed_cost", "total_fixed_costs"),
    "price_per_unit": ("price_per_unit", "unit_price", "selling_price"),
    "variable_cost_per_unit": ("variable_cost_per_unit", "unit_variable_cost",
                               "variable_cost"),
    "churn_rate_pct": ("churn_rate_pct", "churn_pct", "monthly_churn_pct"),
}
# Reverse lookup for long-format account names (statement disambiguates
# nothing here: account aliases are unique across statements by design,
# except generic names which we deliberately do not alias).
_ACCOUNT_LOOKUP = {}
for _canon, _names in ALIASES.items():
    if _canon == "period":
        continue
    for _n in _names:
        _ACCOUNT_LOOKUP.setdefault(_n, _canon)

_STATEMENTS = {
    "pnl": "pnl", "p_l": "pnl", "income_statement": "pnl", "income": "pnl",
    "profit_and_loss": "pnl",
    "balance_sheet": "balance_sheet", "balance": "balance_sheet",
    "bs": "balance_sheet",
    "cash_flow": "cash_flow", "cashflow": "cash_flow",
    "cash_flow_statement": "cash_flow", "cf": "cash_flow",
}
_PERIOD_FORMATS = ("%Y-%m", "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%b %Y",
                   "%B %Y", "%Y-%m-%dT%H:%M:%S")


class IngestError(ValueError):
    """Clean, user-facing ingest error (CLI exit 2)."""


def normalize_header(h: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def parse_number(v: object) -> float | None:
    """'$1,200.50' -> 1200.5; '(50)' -> -50.0; '12%' -> 12.0; junk -> None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s or s.lower() in {"n/a", "na", "-", "none", "null"}:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").replace("%", "")
    s = s.strip()
    try:
        out = float(s)
    except ValueError:
        return None
    return -out if neg else out


def parse_period(v: object) -> str | None:
    """Normalize a period to 'YYYY-MM'; None if unparseable."""
    if v is None:
        return None
    s = str(v).strip()
    for fmt in _PERIOD_FORMATS:
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m")
        except ValueError:
            continue
    m = re.match(r"^(\d{4})[-/](\d{1,2})", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    return None


@dataclass
class Dataset:
    periods: list[dict] = field(default_factory=list)  # sorted, per-period
    source_rows: int = 0
    shape: str = "wide"            # "wide" | "long"
    synthetic: bool = False
    parse_errors: int = 0
    unmapped_columns: list[str] = field(default_factory=list)
    unmapped_accounts: list[str] = field(default_factory=list)

    @property
    def fields_present(self) -> list[str]:
        present = set()
        for rec in self.periods:
            present.update(k for k in rec if k != "period")
        return [f for f in CANONICAL if f in present]

    def latest(self) -> dict | None:
        return self.periods[-1] if self.periods else None

    def coverage(self) -> dict:
        present = self.fields_present
        return {
            "shape": self.shape,
            "source_rows": self.source_rows,
            "periods": len(self.periods),
            "period_range": ([self.periods[0]["period"],
                              self.periods[-1]["period"]]
                             if self.periods else None),
            "fields_present": present,
            "fields_missing": [f for f in CANONICAL if f not in present],
            "unmapped_columns": self.unmapped_columns,
            "unmapped_accounts": self.unmapped_accounts,
            "parse_errors": self.parse_errors,
            "synthetic_sample": self.synthetic,
            "aggregation": "duplicate periods: flow fields summed, "
                           "balance-sheet/point-in-time fields last value",
        }


def _read_rows(path: Path) -> tuple[list[dict], bool]:
    """Return (raw row dicts, synthetic_flag). CSV '#' comments skipped."""
    if not path.exists():
        raise IngestError(f"file not found: {path}")
    text = path.read_text(encoding="utf-8-sig")
    synthetic = bool(re.search(r"(?im)^#.*\bsynthetic\b", text)) or \
        '"synthetic": true' in text.lower() or \
        '"synthetic_sample": true' in text.lower()
    if path.suffix.lower() == ".json" or text.lstrip().startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON in {path}: {e}") from e
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic") or
                                          data.get("synthetic_sample"))
            for key in ("records", "data", "rows", "periods"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                raise IngestError(
                    "JSON object must contain a list under "
                    "'records', 'data', 'rows' or 'periods'")
        if not isinstance(data, list) or not all(
                isinstance(r, dict) for r in data):
            raise IngestError("JSON input must be a list of objects")
        return data, synthetic
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    if not lines:
        raise IngestError(f"no data rows in {path}")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError(f"no header row in {path}")
    return [dict(r) for r in reader], synthetic


def _merge(records: dict[str, dict], period: str, values: dict) -> None:
    rec = records.setdefault(period, {"period": period})
    for k, v in values.items():
        if v is None:
            continue
        if k in _STOCK or k not in rec:
            rec[k] = v
        else:
            rec[k] = round(rec[k] + v, 2)


def load_dataset(path: str | Path) -> Dataset:
    p = Path(path)
    rows, synthetic = _read_rows(p)
    if not rows:
        raise IngestError(f"no data rows in {p}")
    headers = {}
    for row in rows:
        for h in row:
            headers.setdefault(normalize_header(h), h)
    is_long = {"account", "amount"} <= set(headers)
    ds = Dataset(source_rows=len(rows), synthetic=synthetic,
                 shape="long" if is_long else "wide")
    records: dict[str, dict] = {}

    if is_long:
        for row in rows:
            norm = {normalize_header(k): v for k, v in row.items()}
            period = parse_period(norm.get("period") or norm.get("month")
                                  or norm.get("date"))
            account_raw = str(norm.get("account") or "").strip()
            canon = _ACCOUNT_LOOKUP.get(normalize_header(account_raw))
            amount = parse_number(norm.get("amount"))
            if period is None or amount is None:
                ds.parse_errors += 1
                continue
            if canon is None:
                if account_raw and account_raw not in ds.unmapped_accounts:
                    ds.unmapped_accounts.append(account_raw)
                continue
            # Statement column, when present, is validated but the account
            # name decides the field; a contradiction is a parse error.
            stmt = _STATEMENTS.get(normalize_header(norm.get("statement")
                                                    or ""))
            if norm.get("statement") and stmt is None:
                ds.parse_errors += 1
                continue
            values = {canon: amount}
            budget = parse_number(norm.get("budget_amount")
                                  or norm.get("budget"))
            if budget is not None and f"budget_{canon}" in CANONICAL:
                values[f"budget_{canon}"] = budget
            _merge(records, period, values)
    else:
        col_for: dict[str, str] = {}
        for canon, names in ALIASES.items():
            for name in names:
                if name in headers:
                    col_for[canon] = headers[name]
                    break
        if "period" not in col_for:
            raise IngestError(
                "no period/month/date column found; columns are: "
                + ", ".join(sorted(headers)))
        mapped = set(col_for.values())
        ds.unmapped_columns = [h for h in headers.values() if h not in mapped]
        for row in rows:
            period = parse_period(row.get(col_for["period"]))
            if period is None:
                ds.parse_errors += 1
                continue
            values = {}
            for canon, col in col_for.items():
                if canon == "period":
                    continue
                raw = row.get(col)
                if raw is None or str(raw).strip() == "":
                    continue
                num = parse_number(raw)
                if num is None:
                    ds.parse_errors += 1
                    continue
                values[canon] = num
            _merge(records, period, values)

    if not records:
        raise IngestError(
            f"no usable period rows in {p} "
            f"({ds.parse_errors} parse errors); check period/account columns")
    ds.periods = [records[k] for k in sorted(records)]
    return ds


def unavailable(reason: str, **extra) -> dict:
    out = {"value": None, "available": False, "reason": reason}
    out.update(extra)
    return out


def available(value, **extra) -> dict:
    out = {"value": value, "available": True}
    out.update(extra)
    return out


def r2(x: float | None) -> float | None:
    return None if x is None else round(float(x), 2)
