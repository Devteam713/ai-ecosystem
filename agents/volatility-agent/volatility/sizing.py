"""Volatility-targeting position sizing -- PAPER / education only.

weight = target_vol / estimated_vol, capped at max_weight (default 1.0,
i.e. no leverage).  This computes a hypothetical paper allocation; it
places no orders, connects to no broker, and promises no returns.
"""
from __future__ import annotations

from .forecast import ewma_forecast
from .ingest import Dataset
from .realized import close_to_close, rolling_volatility, unavailable


def vol_target_size(ds: Dataset, target_vol: float, portfolio_value: float,
                    max_weight: float = 1.0, vol_source: str = "rolling",
                    window: int = 20, lam: float = 0.94,
                    periods_per_year: float = 252) -> dict:
    if target_vol <= 0:
        raise ValueError("target_vol must be > 0 (decimal, e.g. 0.10)")
    if target_vol > 2:
        raise ValueError("target_vol looks like a percent; use a decimal "
                         "(0.10 for 10%)")
    if portfolio_value <= 0:
        raise ValueError("portfolio_value must be > 0")
    if max_weight <= 0:
        raise ValueError("max_weight must be > 0")
    if vol_source == "rolling":
        est = rolling_volatility(ds, window, periods_per_year)
        vol = est.get("latest_annualized_vol")
        basis = f"latest {window}-return rolling close-to-close vol"
        if not est.get("available"):
            full = close_to_close(ds, periods_per_year)
            if full.get("available"):
                vol, basis = full["annualized_vol"], \
                    "full-sample close-to-close vol (rolling unavailable)"
            else:
                return unavailable(f"vol estimate unavailable: "
                                   f"{full['reason']}")
    elif vol_source == "ewma":
        est = ewma_forecast(ds, lam=lam, periods_per_year=periods_per_year)
        if not est.get("available"):
            return unavailable(f"vol estimate unavailable: {est['reason']}")
        vol = est["annualized_vol"]
        basis = f"EWMA forecast vol (lambda={lam}, model estimate)"
    elif vol_source == "full":
        est = close_to_close(ds, periods_per_year)
        if not est.get("available"):
            return unavailable(f"vol estimate unavailable: {est['reason']}")
        vol, basis = est["annualized_vol"], "full-sample close-to-close vol"
    else:
        raise ValueError("vol_source must be rolling, ewma or full")
    if not vol or vol <= 0:
        return unavailable("estimated vol is zero; cannot size against it "
                           "(flat prices in this dataset?)")
    uncapped = target_vol / vol
    weight = min(uncapped, max_weight)
    notional = weight * portfolio_value
    last_close = ds.values("close")[-1] if ds.has("close") else None
    return {
        "available": True,
        "paper_only": True,
        "target_vol": target_vol,
        "target_vol_pct": round(target_vol * 100, 4),
        "estimated_vol": vol,
        "estimated_vol_pct": round(vol * 100, 4),
        "vol_basis": basis,
        "portfolio_value": portfolio_value,
        "uncapped_weight": round(uncapped, 6),
        "max_weight": max_weight,
        "cap_applied": uncapped > max_weight,
        "weight": round(weight, 6),
        "weight_pct": round(weight * 100, 4),
        "paper_notional": round(notional, 2),
        "paper_cash_residual": round(portfolio_value - notional, 2),
        "last_close": last_close,
        "paper_shares_fractional": (round(notional / last_close, 6)
                                    if last_close else None),
        "note": "Paper/education math only: weight = target / estimated "
                "vol. No order is placed, no broker is connected, and "
                "vol targeting does not guarantee the target vol or any "
                "return -- realized vol will differ. Leverage only if "
                "you raise max_weight above 1.0 yourself.",
    }
