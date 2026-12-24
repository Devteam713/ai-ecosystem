"""Portfolio analytics over user-supplied holdings. Missing dividend or
expense data makes the portfolio-level figure unavailable (known subtotal
reported separately) - never filled in with a guess."""
from __future__ import annotations

from .ingest import HOLDING_FIELDS


def _unavailable(reason, **extra):
    return {"value": None, "available": False, "reason": reason, **extra}


def _r(x, nd=2):
    return round(x, nd) if x is not None else None


def allocation(ds):
    total = sum(r["shares"] * r["price"] for r in ds.rows)
    holdings = []
    for r in sorted(ds.rows, key=lambda r: -r["shares"] * r["price"]):
        v = r["shares"] * r["price"]
        holdings.append({
            "ticker": r["ticker"], "shares": r["shares"],
            "price": r["price"], "value": _r(v),
            "weight_pct": _r(v / total * 100, 4) if total else None,
            "sector": r.get("sector"), "asset_type": r.get("asset_type")})
    sectors = {}
    sector_missing = []
    for r in ds.rows:
        v = r["shares"] * r["price"]
        if r.get("sector"):
            sectors[r["sector"]] = sectors.get(r["sector"], 0.0) + v
        else:
            sector_missing.append(r["ticker"])
    sector_exposure = (
        [{"sector": s, "value": _r(v),
          "weight_pct": _r(v / total * 100, 4) if total else None}
         for s, v in sorted(sectors.items(), key=lambda kv: -kv[1])]
        if sectors else _unavailable(
            "no sector column/values supplied; sector exposure unavailable"))
    return {
        "coverage": ds.coverage(HOLDING_FIELDS),
        "total_value": _r(total),
        "holdings": holdings,
        "sector_exposure": sector_exposure,
        "sector_missing_tickers": sector_missing,
        "note": "Values use the prices in your file; no live feed is used.",
    }


def dividends(ds, years=5, growth_pct=0.0):
    """Yield + income projection from supplied annual dividend per share.
    growth_pct is an explicit user assumption (default 0 = flat), not a
    forecast of any company's dividend."""
    if years < 1:
        raise ValueError("years must be >= 1")
    total_value = sum(r["shares"] * r["price"] for r in ds.rows)
    per, missing, known_income = [], [], 0.0
    for r in ds.rows:
        dps = r.get("annual_dividend_per_share")
        if dps is None:
            missing.append(r["ticker"])
            per.append({"ticker": r["ticker"], "available": False,
                        "reason": "annual_dividend_per_share not supplied"})
            continue
        income = r["shares"] * dps
        known_income += income
        per.append({"ticker": r["ticker"], "available": True,
                    "annual_dividend_per_share": dps,
                    "annual_income": _r(income),
                    "yield_pct": _r(dps / r["price"] * 100, 4)
                    if r["price"] else None})
    if missing:
        portfolio = _unavailable(
            f"dividend data missing for {missing}; portfolio yield/income "
            "unavailable (known subtotal only, not the portfolio total)",
            known_annual_income_subtotal=_r(known_income))
        projection = _unavailable("needs complete dividend data")
    else:
        portfolio = {
            "available": True,
            "annual_income": _r(known_income),
            "portfolio_yield_pct": _r(known_income / total_value * 100, 4)
            if total_value else None}
        g = growth_pct / 100.0
        rows, cum = [], 0.0
        for t in range(1, years + 1):
            inc = known_income * (1 + g) ** (t - 1)
            cum += inc
            rows.append({"year": t, "projected_income": _r(inc),
                         "cumulative_income": _r(cum)})
        projection = {
            "available": True, "estimate": True,
            "assumption_dividend_growth_pct_per_year": growth_pct,
            "assumption_note": "User-supplied growth assumption applied to "
                               "supplied dividends; dividends can be cut or "
                               "suspended - this is not a promise of income.",
            "years": rows}
    return {"coverage": ds.coverage(HOLDING_FIELDS),
            "total_value": _r(total_value), "per_holding": per,
            "portfolio": portfolio, "income_projection": projection}


def expense_drag(ds, years=None, gross_return_pct=None):
    """Weighted expense ratio, annual dollar drag, and horizon drag under an
    explicit hypothetical gross-return assumption (both inputs required for
    the horizon figure; otherwise unavailable, not assumed)."""
    total_value = sum(r["shares"] * r["price"] for r in ds.rows)
    per, missing, annual_drag = [], [], 0.0
    for r in ds.rows:
        er = r.get("expense_ratio_pct")
        v = r["shares"] * r["price"]
        if er is None:
            missing.append(r["ticker"])
            per.append({"ticker": r["ticker"], "available": False,
                        "reason": "expense_ratio_pct not supplied "
                                  "(use 0 for direct stocks if intended)"})
            continue
        drag = v * er / 100.0
        annual_drag += drag
        per.append({"ticker": r["ticker"], "available": True,
                    "value": _r(v), "expense_ratio_pct": er,
                    "annual_drag": _r(drag, 4)})
    if missing:
        return {"coverage": ds.coverage(HOLDING_FIELDS),
                "total_value": _r(total_value), "per_holding": per,
                "portfolio": _unavailable(
                    f"expense ratio missing for {missing}; weighted ratio "
                    "and drag unavailable (known subtotal only)",
                    known_annual_drag_subtotal=_r(annual_drag, 4)),
                "horizon_drag": _unavailable("needs complete expense data")}
    weighted_pct = annual_drag / total_value * 100 if total_value else 0.0
    out = {"coverage": ds.coverage(HOLDING_FIELDS),
           "total_value": _r(total_value), "per_holding": per,
           "portfolio": {"available": True,
                         "weighted_expense_ratio_pct": _r(weighted_pct, 6),
                         "annual_drag_dollars": _r(annual_drag, 4)}}
    if years is None or gross_return_pct is None:
        out["horizon_drag"] = _unavailable(
            "horizon drag needs explicit --years and --gross-return-pct "
            "assumptions; no return is assumed for you")
    else:
        if years < 1:
            raise ValueError("years must be >= 1")
        g, e = gross_return_pct / 100.0, weighted_pct / 100.0
        fv_gross = total_value * (1 + g) ** years
        fv_net = total_value * (1 + g - e) ** years
        out["horizon_drag"] = {
            "available": True, "estimate": True, "years": years,
            "assumption_gross_return_pct_per_year": gross_return_pct,
            "assumption_note": "Hypothetical constant gross return supplied "
                               "by you, for comparing fee drag only. Not a "
                               "forecast and not a promise of profit.",
            "future_value_before_expenses": _r(fv_gross),
            "future_value_after_expenses": _r(fv_net),
            "cumulative_drag_dollars": _r(fv_gross - fv_net),
            "drag_pct_of_gross_future_value":
                _r((fv_gross - fv_net) / fv_gross * 100, 4)
                if fv_gross else None}
    return out
