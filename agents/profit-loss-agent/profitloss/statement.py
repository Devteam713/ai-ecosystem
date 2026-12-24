"""P&L statement builder: category mapping, period/basis filtering,
gross/operating/net profit and margins.

Sign convention (stated, not guessed): ``amount`` is a magnitude within its
category -- revenue 1000 adds 1000 of revenue, opex 300 adds 300 of expense.
A negative amount is a reversal inside its category (refund, credit memo)
and reduces that category.  Ledger exports that store expenses as negative
numbers use ``expenses_negative=True`` (--expenses-negative), which flips
cogs/opex/other_expense signs before totalling.  The category, not the
sign, decides which side of the statement a row lands on.

Unknown categories are NOT forced into "other": their direction (income vs
expense) is unknown, so they are reported as ``unclassified`` with totals
and excluded from net profit, with a warning.  Map them explicitly with
--category-map "Some Label=opex".
"""
from __future__ import annotations

import re
from collections import defaultdict

from .ingest import Dataset, IngestError

GROUPS = ("revenue", "cogs", "opex", "other_income", "other_expense")
EXPENSE_GROUPS = ("cogs", "opex", "other_expense")
INCOME_GROUPS = ("revenue", "other_income")

# Normalized category label -> P&L group.  Line names (rent, payroll...)
# map to their usual group; the original label is kept as the line item.
CATEGORY_ALIASES: dict[str, str] = {}
for _group, _labels in {
    "revenue": ("revenue", "sales", "gross_sales", "net_sales", "income",
                "operating_revenue", "sales_revenue", "product_sales",
                "service_revenue", "subscriptions", "fees_earned"),
    "cogs": ("cogs", "cost_of_goods_sold", "cost_of_sales", "direct_cost",
             "direct_costs", "materials", "raw_materials", "inventory_cost",
             "product_cost", "fulfillment_cost", "merchant_fees",
             "payment_processing", "contractors_direct"),
    "opex": ("opex", "operating_expense", "operating_expenses",
             "operating_cost", "operating_costs", "overhead", "rent",
             "lease", "payroll", "salaries", "salary", "wages", "labor",
             "marketing", "advertising", "ads", "utilities", "insurance",
             "software", "subscriptions_expense", "office", "office_supplies",
             "travel", "professional_services", "legal", "accounting",
             "shipping", "postage", "equipment", "maintenance", "training",
             "bank_fees", "depreciation", "amortization", "benefits",
             "contractors", "hosting", "phone", "internet"),
    "other_income": ("other_income", "interest_income", "grant", "grants",
                     "tax_refund", "rebate", "other_revenue",
                     "non_operating_income"),
    "other_expense": ("other_expense", "interest_expense", "interest",
                      "tax", "taxes", "income_tax", "penalty", "penalties",
                      "non_operating_expense", "loan_interest"),
}.items():
    for _label in _labels:
        CATEGORY_ALIASES[_label] = _group

_BASIS_ALIASES = {"cash": "cash", "cash_basis": "cash",
                  "accrual": "accrual", "accrual_basis": "accrual",
                  "accrued": "accrual"}


def unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


def ok(value, **extra) -> dict:
    return {"value": value, "available": True, **extra}


def _r(v: float | None, nd: int = 2):
    return round(v, nd) if v is not None else None


def normalize_label(v) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(v).strip().lower()).strip("_")


def parse_category_map(text: str | None) -> dict[str, str]:
    """Parse ``Rent=opex,Sales=revenue`` into {normalized label: group}."""
    if not text:
        return {}
    out: dict[str, str] = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise IngestError(
                f"bad --category-map entry {part!r}; expected label=group")
        label, group = (p.strip() for p in part.split("=", 1))
        group = normalize_label(group)
        if group not in GROUPS:
            raise IngestError(
                f"unknown group {group!r} in --category-map; groups: "
                + ", ".join(GROUPS))
        if not label:
            raise IngestError("empty label in --category-map")
        out[normalize_label(label)] = group
    return out


def classify(category_value, overrides: dict[str, str] | None = None) -> str | None:
    """P&L group for a raw category value, or None when unclassified."""
    if category_value is None:
        return None
    key = normalize_label(category_value)
    if overrides and key in overrides:
        return overrides[key]
    return CATEGORY_ALIASES.get(key)


def normalize_basis(value) -> str | None:
    if value is None:
        return None
    return _BASIS_ALIASES.get(normalize_label(value))


def period_key(d) -> str:
    return d.strftime("%Y-%m")


def observed_periods(ds: Dataset) -> list[str]:
    return sorted({period_key(r["date"]) for r in ds.rows
                   if r.get("date") is not None})


def _in_period(d, period: str | None) -> bool:
    if period is None:
        return True
    if d is None:
        return False
    if re.fullmatch(r"\d{4}-\d{2}", period):
        return period_key(d) == period
    if re.fullmatch(r"\d{4}", period):
        return d.strftime("%Y") == period
    m = re.fullmatch(r"(\d{4})-Q([1-4])", period, re.IGNORECASE)
    if m:
        return (d.year == int(m.group(1))
                and (d.month - 1) // 3 + 1 == int(m.group(2)))
    raise IngestError(
        f"bad period {period!r}; use YYYY-MM, YYYY-Qn or YYYY")


def validate_period(period: str | None) -> None:
    if period is not None:
        _in_period(_DummyDate(), period)  # raises on bad format


class _DummyDate:
    year, month = 2000, 1

    def strftime(self, fmt):
        return "2000-01" if fmt == "%Y-%m" else "2000"


def select_rows(ds: Dataset, period: str | None = None, basis: str = "all",
                ) -> tuple[list[dict], dict]:
    """Filter rows by period and cash/accrual timing tag.

    basis="all" includes every row.  basis="cash"/"accrual" includes only
    rows whose timing field tags that basis; untagged and other-basis rows
    are excluded and counted.  This filters by the supplied tag -- it does
    not convert accrual to cash (that needs receivables/payables data this
    tool does not have).  Returns (rows, selection metadata)."""
    if basis not in ("all", "cash", "accrual"):
        raise IngestError(f"bad basis {basis!r}; use all, cash or accrual")
    validate_period(period)
    rows, excluded_period, excluded_basis, untagged = [], 0, 0, 0
    for r in ds.rows:
        if not _in_period(r.get("date"), period):
            excluded_period += 1
            continue
        if basis != "all":
            tag = normalize_basis(r.get("timing"))
            if tag is None:
                untagged += 1
                excluded_basis += 1
                continue
            if tag != basis:
                excluded_basis += 1
                continue
        rows.append(r)
    meta = {
        "period": period or "all",
        "basis_view": basis,
        "basis_label": {
            "all": "all rows (cash/accrual timing not separated)",
            "cash": "cash view: only rows tagged cash in the timing field",
            "accrual": "accrual view: only rows tagged accrual in the "
                       "timing field",
        }[basis],
        "rows_included": len(rows),
        "rows_excluded_by_period": excluded_period,
        "rows_excluded_by_basis": excluded_basis,
        "rows_without_timing_tag": untagged if basis != "all" else
            sum(1 for r in ds.rows if normalize_basis(r.get("timing")) is None),
        "basis_note": "Basis views filter by the supplied timing tag; they "
                      "do not convert between cash and accrual (no "
                      "receivables/payables data).",
    }
    return rows, meta


def _signed_amount(row: dict, group: str, expenses_negative: bool) -> float:
    amt = row.get("amount") or 0.0
    if expenses_negative and group in EXPENSE_GROUPS:
        return -amt
    return amt


def build_statement(ds: Dataset, period: str | None = None,
                    basis: str = "all",
                    category_overrides: dict[str, str] | None = None,
                    expenses_negative: bool = False) -> dict:
    """P&L statement for the selected rows.  Unavailable (with reason)
    when amount or category is missing, or a cash/accrual view is asked
    for but no timing field exists -- never relabel the same numbers."""
    base = {"coverage": ds.coverage(), "synthetic_sample": ds.synthetic}
    missing = [f for f in ("amount", "category") if not ds.has(f)]
    if missing:
        return {**base, "available": False,
                "reason": "missing field(s): " + ", ".join(missing) +
                          " (see coverage.missing_fields; use "
                          "--map field=<column>)"}
    if basis in ("cash", "accrual") and not ds.has("timing"):
        return {**base, "available": False,
                "reason": f"{basis} view unavailable: no timing/basis "
                          "field in the data, so cash vs accrual cannot "
                          "be separated (not invented)"}
    rows, meta = select_rows(ds, period=period, basis=basis)

    totals: dict[str, float] = {g: 0.0 for g in GROUPS}
    items: dict[str, dict[str, dict]] = {g: {} for g in GROUPS}
    unclassified: dict[str, dict] = {}
    rows_without_amount = 0
    for r in rows:
        if r.get("amount") is None:
            rows_without_amount += 1
            continue
        group = classify(r.get("category"), category_overrides)
        label = (r.get("line_item") or r.get("category") or "unlabeled")
        if group is None:
            u = unclassified.setdefault(
                str(r.get("category")),
                {"category": r.get("category"), "total": 0.0,
                 "transactions": 0})
            u["total"] += r["amount"]
            u["transactions"] += 1
            continue
        amt = _signed_amount(r, group, expenses_negative)
        totals[group] += amt
        it = items[group].setdefault(
            str(label), {"line_item": str(label), "total": 0.0,
                         "transactions": 0})
        it["total"] += amt
        it["transactions"] += 1

    revenue, cogs, opex = totals["revenue"], totals["cogs"], totals["opex"]
    gross = revenue - cogs
    operating = gross - opex
    net = operating + totals["other_income"] - totals["other_expense"]

    def margin(profit: float, name: str) -> dict:
        if revenue == 0:
            return unavailable(f"{name} unavailable: revenue is 0 in the "
                               "selected rows")
        return ok(_r(profit / revenue * 100), unit="percent")

    def group_block(group: str) -> dict:
        lines = sorted(items[group].values(),
                       key=lambda x: -abs(x["total"]))
        for ln in lines:
            ln["total"] = _r(ln["total"])
            ln["pct_of_revenue"] = (_r(ln["total"] / revenue * 100)
                                    if revenue else None)
        return {"total": _r(totals[group]),
                "pct_of_revenue": (_r(totals[group] / revenue * 100)
                                   if revenue else None),
                "line_items": lines}

    warnings = []
    if unclassified:
        warnings.append(
            "unclassified categories excluded from net profit (direction "
            "unknown); map them with --category-map label=group: " +
            ", ".join(sorted(unclassified)))
    if rows_without_amount:
        warnings.append(f"{rows_without_amount} selected row(s) had no "
                        "parsable amount and were excluded")
    if revenue == 0:
        warnings.append("no revenue in selected rows; margins unavailable")

    return {
        **base,
        "available": True,
        "selection": meta,
        "expenses_negative": expenses_negative,
        "statement": {
            "revenue": group_block("revenue"),
            "cogs": group_block("cogs"),
            "gross_profit": _r(gross),
            "gross_margin_pct": margin(gross, "gross margin"),
            "opex": group_block("opex"),
            "operating_profit": _r(operating),
            "operating_margin_pct": margin(operating, "operating margin"),
            "other_income": group_block("other_income"),
            "other_expense": group_block("other_expense"),
            "net_profit": _r(net),
            "net_margin_pct": margin(net, "net margin"),
        },
        "unclassified": [
            {**u, "total": _r(u["total"])}
            for u in sorted(unclassified.values(),
                            key=lambda x: -abs(x["total"]))],
        "warnings": warnings,
        "note": "Educational P&L math over the supplied transactions; "
                "not accounting or tax advice and not a profit promise.",
    }
