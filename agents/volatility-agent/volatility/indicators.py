"""Vol regime classification, ATR, and implied-vs-realized spread."""
from __future__ import annotations

import statistics

from .ingest import Dataset
from .realized import close_to_close, rolling_volatility, unavailable

# Percentile bands of the latest rolling vol within its own history.
REGIME_BANDS = (
    (20, "low"),
    (50, "normal"),
    (80, "elevated"),
    (95, "high"),
    (float("inf"), "extreme"),
)


def classify_percentile(pct: float) -> str:
    if not 0 <= pct <= 100:
        raise ValueError("percentile must be between 0 and 100")
    for bound, label in REGIME_BANDS:
        if pct < bound or (bound == float("inf")):
            return label
    return "extreme"  # pragma: no cover


def vol_regime(ds: Dataset, window: int = 20,
               periods_per_year: float = 252) -> dict:
    roll = rolling_volatility(ds, window, periods_per_year)
    if not roll.get("available"):
        return unavailable(f"regime unavailable: {roll['reason']}")
    if roll["points"] < 10:
        return unavailable(
            f"regime needs >= 10 rolling points to rank against history, "
            f"have {roll['points']}; use a shorter window or more bars")
    pct = roll["percentile_rank_of_latest"]
    return {
        "available": True,
        "regime": classify_percentile(pct),
        "basis": "percentile rank of latest rolling close-to-close vol "
                 "within its own history in this dataset",
        "bands": "<20 low, 20-<50 normal, 50-<80 elevated, "
                 "80-<95 high, >=95 extreme (percentile)",
        "window_returns": window,
        "rolling_points": roll["points"],
        "latest_annualized_vol": roll["latest_annualized_vol"],
        "latest_annualized_vol_pct": roll["latest_annualized_vol_pct"],
        "percentile_rank_of_latest": pct,
        "history_median_annualized_vol": roll["median_annualized_vol"],
        "note": "Relative to this dataset's own history only -- a 'low' "
                "regime for a volatile asset can still be high in absolute "
                "terms. Not a trading signal.",
    }


def atr(ds: Dataset, period: int = 14) -> dict:
    """Average True Range, Wilder smoothing."""
    if period < 1:
        raise ValueError("ATR period must be >= 1")
    if not all(ds.has(k) for k in ("high", "low", "close")):
        return unavailable("ATR needs high, low and close columns")
    trs: list[float] = []
    prev_close = None
    for r in ds.rows:
        h, l, c = r.get("high"), r.get("low"), r.get("close")
        if None in (h, l, c) or min(h, l, c) <= 0 or h < l:
            prev_close = None
            continue
        tr = h - l if prev_close is None else max(
            h - l, abs(h - prev_close), abs(l - prev_close))
        trs.append(tr)
        prev_close = c
    if len(trs) < period:
        return unavailable(f"ATR({period}) needs >= {period} valid bars, "
                           f"have {len(trs)}")
    value = statistics.fmean(trs[:period])
    for tr in trs[period:]:
        value = (value * (period - 1) + tr) / period
    last_close = ds.values("close")[-1]
    return {
        "available": True,
        "method": f"Wilder ATR({period})",
        "period": period,
        "bars_used": len(trs),
        "atr": round(value, 6),
        "last_close": last_close,
        "atr_pct_of_last_close": round(100 * value / last_close, 4),
        "mean_true_range": round(statistics.fmean(trs), 6),
        "note": "ATR is in price units, not annualized vol; ATR % of price "
                "is the scale-free version. Not a stop-loss recommendation.",
    }


def supplied_iv(ds: Dataset) -> tuple[float | None, str | None]:
    """Latest implied vol from the data, as a decimal, with its source."""
    if ds.has("implied_vol"):
        return ds.values("implied_vol")[-1], "latest implied_vol column value"
    if ds.has("implied_vol_pct"):
        return (ds.values("implied_vol_pct")[-1] / 100.0,
                "latest implied_vol_pct column value / 100")
    return None, None


def implied_vs_realized(ds: Dataset, iv: float | None = None,
                        window: int = 20,
                        periods_per_year: float = 252) -> dict:
    """IV minus realized vol. IV is never fetched or invented: it must be
    supplied via --iv/--iv-pct or an implied_vol column in the CSV."""
    source = "supplied by caller (--iv/--iv-pct)"
    if iv is None:
        iv, source = supplied_iv(ds)
    if iv is None:
        return unavailable(
            "no implied vol supplied: pass --iv 0.25 (decimal) or "
            "--iv-pct 25, or include an implied_vol column in the CSV. "
            "This tool has no options feed and will not invent IV.")
    if iv <= 0:
        raise ValueError("implied vol must be > 0 (decimal, e.g. 0.25)")
    if iv > 2:
        raise ValueError(
            f"implied vol {iv} looks like a percent, not a decimal; "
            "use --iv-pct for percent values")
    roll = rolling_volatility(ds, window, periods_per_year)
    full = close_to_close(ds, periods_per_year)
    if roll.get("available"):
        rv, basis = roll["latest_annualized_vol"], \
            f"latest {window}-return rolling close-to-close"
    elif full.get("available"):
        rv, basis = full["annualized_vol"], "full-sample close-to-close"
    else:
        return unavailable(f"realized vol unavailable: {full['reason']}")
    spread = iv - rv
    if spread > 0.02:
        reading = "IV above realized vol by more than 2 vol points"
    elif spread < -0.02:
        reading = "IV below realized vol by more than 2 vol points"
    else:
        reading = "IV roughly in line with realized vol (within 2 vol points)"
    return {
        "available": True,
        "implied_vol": round(iv, 6),
        "implied_vol_pct": round(iv * 100, 4),
        "implied_vol_source": source,
        "realized_vol": rv,
        "realized_vol_pct": round(rv * 100, 4),
        "realized_basis": basis,
        "spread_iv_minus_rv": round(spread, 6),
        "spread_vol_points": round(spread * 100, 4),
        "ratio_iv_over_rv": round(iv / rv, 4) if rv > 0 else None,
        "full_sample_realized_vol": (full["annualized_vol"]
                                     if full.get("available") else None),
        "reading": reading,
        "note": "Descriptive only. IV is forward-looking (options market), "
                "realized is backward-looking; a spread is not by itself "
                "evidence options are cheap or expensive, and this is "
                "not a trade recommendation.",
    }
