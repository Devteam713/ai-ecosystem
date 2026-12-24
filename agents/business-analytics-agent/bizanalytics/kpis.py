"""KPI computation. Missing input fields -> unavailable with a reason,
never an invented number."""
from __future__ import annotations

from collections import defaultdict

from .ingest import Dataset


def unavailable(reason: str) -> dict:
    return {"value": None, "available": False, "reason": reason}


def ok(value, **extra) -> dict:
    return {"value": value, "available": True, **extra}


def _r(v: float | None, nd: int = 2):
    return round(v, nd) if v is not None else None


def monthly_series(ds: Dataset, field: str = "amount") -> list[dict]:
    """[{month: 'YYYY-MM', total, transactions}] sorted by month."""
    if not (ds.has("date") and ds.has(field)):
        return []
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for r in ds.rows:
        if r.get("date") is not None and r.get(field) is not None:
            key = r["date"].strftime("%Y-%m")
            totals[key] += r[field]
            counts[key] += 1
    return [{"month": m, "total": _r(totals[m]), "transactions": counts[m]}
            for m in sorted(totals)]


def _growth(series: list[dict], lag: int) -> dict:
    """Growth of the latest month vs `lag` months earlier (by position in
    the observed series; YoY additionally requires the exact prior-year
    month to be present)."""
    cur = series[-1]
    if lag == 12:
        # YoY compares the exact same month last year, gaps elsewhere
        # in the series don't matter.
        y, m = int(cur["month"][:4]), cur["month"][5:]
        want = f"{y - 1}-{m}"
        match = [s for s in series if s["month"] == want]
        if not match:
            return unavailable(f"no data for {want} (same month, prior year)")
        prev = match[0]
    elif len(series) <= lag:
        return unavailable(
            f"needs more than {lag} month(s) of dated amounts; "
            f"have {len(series)}")
    else:
        prev = series[-1 - lag]
    if prev["total"] == 0:
        return unavailable(f"base month {prev['month']} total is 0")
    pct = (cur["total"] - prev["total"]) / abs(prev["total"]) * 100
    return ok(_r(pct), unit="percent", current_month=cur["month"],
              current=_r(cur["total"]), base_month=prev["month"],
              base=_r(prev["total"]))


def compute_kpis(ds: Dataset) -> dict:
    amounts = ds.values("amount")
    costs = ds.values("cost")
    customers = ds.values("customer_id")
    quantities = ds.values("quantity")
    series = monthly_series(ds)

    k: dict = {"coverage": ds.coverage(), "transactions": ds.row_count}

    if amounts:
        revenue = sum(amounts)
        k["total_revenue"] = ok(_r(revenue), rows_with_amount=len(amounts))
        k["avg_order_value"] = ok(_r(revenue / len(amounts)))
    else:
        k["total_revenue"] = unavailable(
            "no amount/revenue column mapped (see coverage.missing_fields; "
            "use --map amount=<column>)")
        k["avg_order_value"] = unavailable("no amount/revenue column mapped")
        revenue = None

    if costs and revenue is not None:
        total_cost = sum(costs)
        k["total_cost"] = ok(_r(total_cost), rows_with_cost=len(costs))
        k["gross_profit"] = ok(_r(revenue - total_cost))
        k["gross_margin_pct"] = (
            ok(_r((revenue - total_cost) / revenue * 100), unit="percent")
            if revenue else unavailable("revenue is 0"))
    else:
        reason = ("no cost/cogs/expense column mapped"
                  if not costs else "no amount/revenue column mapped")
        k["total_cost"] = unavailable(reason)
        k["gross_profit"] = unavailable(reason)
        k["gross_margin_pct"] = unavailable(reason)

    k["total_quantity"] = (ok(_r(sum(quantities)))
                           if quantities else
                           unavailable("no quantity column mapped"))
    k["unique_customers"] = (ok(len(set(customers)))
                             if customers else
                             unavailable("no customer_id column mapped"))

    k["revenue_by_month"] = series
    k["mom_growth_pct"] = _growth(series, 1) if series else unavailable(
        "needs date + amount columns")
    k["yoy_growth_pct"] = _growth(series, 12) if series else unavailable(
        "needs date + amount columns and the same month in the prior year")

    # --- CAC: total marketing spend / customers first seen in the data ---
    spend = ds.values("marketing_spend")
    if spend and customers and ds.has("date"):
        first_seen: dict[str, object] = {}
        for r in ds.rows:
            cid, d = r.get("customer_id"), r.get("date")
            if cid is not None and d is not None:
                if cid not in first_seen or d < first_seen[cid]:
                    first_seen[cid] = d
        new_customers = len(first_seen)
        k["cac"] = ok(_r(sum(spend) / new_customers),
                      method="total marketing_spend / customers first seen "
                             "in this dataset (left-censoring: customers "
                             "acquired before the data window count as new)",
                      total_marketing_spend=_r(sum(spend)),
                      new_customers=new_customers)
    else:
        missing = [n for n, present in
                   (("marketing_spend", bool(spend)),
                    ("customer_id", bool(customers)),
                    ("date", ds.has("date"))) if not present]
        k["cac"] = unavailable("missing field(s): " + ", ".join(missing))

    # --- LTV: observed revenue per customer (not a predictive model) ---
    if customers and revenue is not None:
        uniq = len(set(customers))
        k["ltv"] = ok(_r(revenue / uniq),
                      method="observed total revenue / unique customers in "
                             "this dataset (historical average, not a "
                             "predictive lifetime model)",
                      unique_customers=uniq)
        if k["gross_profit"]["available"]:
            k["ltv_gross_profit"] = ok(_r(k["gross_profit"]["value"] / uniq),
                                       method="observed gross profit / "
                                              "unique customers")
    else:
        k["ltv"] = unavailable("missing field(s): " + ", ".join(
            n for n, p in (("customer_id", bool(customers)),
                           ("amount", revenue is not None)) if not p))
    if k["ltv"]["available"] and k["cac"]["available"] and k["cac"]["value"]:
        k["ltv_cac_ratio"] = ok(_r(k["ltv"]["value"] / k["cac"]["value"]))
    else:
        k["ltv_cac_ratio"] = unavailable("needs both LTV and CAC")

    # --- Churn: only from an explicit churned/cancelled field. Inactivity
    # is NOT treated as churn; that definition would be invented. ---
    if ds.has("churned"):
        churned_ids = {r["customer_id"] for r in ds.rows
                       if r.get("churned") and r.get("customer_id")}
        if customers:
            denom, numer, basis = len(set(customers)), len(churned_ids), \
                "unique customers"
        else:
            denom = ds.row_count
            numer = sum(1 for r in ds.rows if r.get("churned"))
            basis = "rows (no customer_id column)"
        k["churn_rate_pct"] = ok(_r(numer / denom * 100) if denom else None,
                                 unit="percent", churned=numer,
                                 denominator=denom, basis=basis)
    else:
        k["churn_rate_pct"] = unavailable(
            "no churned/cancelled field present; inactivity is not "
            "counted as churn without a stated definition")

    if customers:
        counts: dict[str, int] = defaultdict(int)
        for c in customers:
            counts[c] += 1
        repeat = sum(1 for n in counts.values() if n > 1)
        k["repeat_customer_rate_pct"] = ok(
            _r(repeat / len(counts) * 100), unit="percent",
            repeat_customers=repeat, unique_customers=len(counts))
    else:
        k["repeat_customer_rate_pct"] = unavailable(
            "no customer_id column mapped")
    return k
