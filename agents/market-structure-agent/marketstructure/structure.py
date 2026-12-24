"""Structure analytics. Every level is DERIVED from supplied bars by the
stated method; descriptive only, never a signal or forecast."""
from __future__ import annotations
import math, statistics

def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}

def sma(values, period):
    if period < 1 or len(values) < period:
        return None
    return sum(values[-period:]) / period

def atr_series(bars, period=14):
    """Wilder ATR series aligned to bars (None until seeded)."""
    trs = []
    prev_close = None
    for b in bars:
        h, l, c = b.get("high"), b.get("low"), b.get("close")
        if None in (h, l, c):
            trs.append(None); prev_close = c; continue
        tr = h - l if prev_close is None else max(
            h - l, abs(h - prev_close), abs(l - prev_close))
        trs.append(tr); prev_close = c
    out, seed = [None] * len(bars), []
    cur = None
    for i, tr in enumerate(trs):
        if tr is None:
            continue
        if cur is None:
            seed.append(tr)
            if len(seed) == period:
                cur = sum(seed) / period
                out[i] = cur
        else:
            cur = (cur * (period - 1) + tr) / period
            out[i] = cur
    return out

def atr_context(ds, period=14):
    if not ds.mapping.get("high") or not ds.mapping.get("low"):
        return unavailable("ATR needs high and low columns (missing in supplied file)")
    series = [a for a in atr_series(ds.bars, period) if a is not None]
    if not series:
        return unavailable(f"ATR({period}) needs at least {period} bars with high/low/close")
    last_close = ds.closes()[-1]
    atr_pct_series = []
    closes = ds.closes()
    full = atr_series(ds.bars, period)
    for b, a in zip(ds.bars, full):
        if a is not None and b.get("close"):
            atr_pct_series.append(a / b["close"] * 100)
    latest_pct = atr_pct_series[-1]
    pct_rank = (sum(1 for x in atr_pct_series if x <= latest_pct)
                / len(atr_pct_series) * 100)
    band = ("low" if pct_rank < 25 else "normal" if pct_rank < 75
            else "elevated" if pct_rank < 90 else "high")
    return {"available": True, "period": period, "atr": round(series[-1], 6),
            "atr_pct_of_last_close": round(latest_pct, 4),
            "last_close": last_close,
            "atr_pct_percentile_vs_own_history": round(pct_rank, 2),
            "vol_context": band,
            "method": "Wilder ATR; percentile vs this dataset's own ATR% history",
            "note": "volatility context only, not a signal"}

def swings(ds, k=2):
    """Fractal swings: high strictly above k bars each side (low mirrored).
    Falls back to close when high/low absent, and says so."""
    use_hl = bool(ds.mapping.get("high") and ds.mapping.get("low"))
    highs = [(b.get("high") if use_hl else b.get("close")) for b in ds.bars]
    lows = [(b.get("low") if use_hl else b.get("close")) for b in ds.bars]
    if len(ds.bars) < 2 * k + 1:
        return unavailable(f"swing detection (k={k}) needs at least {2*k+1} bars")
    sh, sl = [], []
    for i in range(k, len(ds.bars) - k):
        window_h = highs[i - k:i + k + 1]
        window_l = lows[i - k:i + k + 1]
        if None not in window_h and highs[i] == max(window_h) and \
                sum(1 for x in window_h if x == highs[i]) == 1:
            sh.append({"index": i, "date": ds.bars[i].get("date"),
                       "price": highs[i], "type": "swing_high"})
        if None not in window_l and lows[i] == min(window_l) and \
                sum(1 for x in window_l if x == lows[i]) == 1:
            sl.append({"index": i, "date": ds.bars[i].get("date"),
                       "price": lows[i], "type": "swing_low"})
    return {"available": True, "k": k,
            "basis": "high/low" if use_hl else "close (high/low missing)",
            "method": f"fractal: extreme vs {k} bars each side, ties excluded",
            "swing_highs": sh, "swing_lows": sl,
            "derived": True}

def levels(ds, k=2, tolerance_pct=0.5, max_levels=8):
    """Cluster swing prices within tolerance_pct into S/R zones.
    Derived geometry: touch count = swings in cluster."""
    sw = swings(ds, k)
    if not sw.get("available"):
        return sw
    last_close = ds.closes()[-1]
    def cluster(points, kind):
        pts = sorted(points, key=lambda p: p["price"])
        zones = []
        for p in pts:
            if zones and abs(p["price"] - zones[-1]["_mean"]) / zones[-1]["_mean"] * 100 <= tolerance_pct:
                z = zones[-1]; z["_prices"].append(p["price"])
                z["_mean"] = statistics.mean(z["_prices"])
                z["touches"] += 1
                dates = [d for d in (z["first_touch_date"], z["last_touch_date"],
                                     p["date"]) if d]
                if dates:
                    z["first_touch_date"], z["last_touch_date"] = min(dates), max(dates)
            else:
                zones.append({"kind": kind, "_prices": [p["price"]],
                              "_mean": p["price"], "touches": 1,
                              "first_touch_date": p["date"],
                              "last_touch_date": p["date"]})
        out = []
        for z in zones:
            price = z["_mean"]
            out.append({"kind": kind, "price": round(price, 6),
                        "zone_low": round(min(z["_prices"]), 6),
                        "zone_high": round(max(z["_prices"]), 6),
                        "touches": z["touches"],
                        "distance_pct_from_last_close":
                            round((price - last_close) / last_close * 100, 3),
                        "position_vs_last_close":
                            "above" if price > last_close else "below",
                        "first_touch_date": z["first_touch_date"],
                        "last_touch_date": z["last_touch_date"]})
        return sorted(out, key=lambda z: (-z["touches"],
                                         abs(z["distance_pct_from_last_close"])))[:max_levels]
    return {"available": True, "derived": True, "last_close": last_close,
            "tolerance_pct": tolerance_pct,
            "method": (f"swing prices (fractal k={k}) clustered within "
                       f"{tolerance_pct}% into zones; ranked by touches then "
                       "distance. Descriptive only - not a prediction that "
                       "price reacts here."),
            "resistance_candidates_from_swing_highs": cluster(sw["swing_highs"], "resistance_candidate"),
            "support_candidates_from_swing_lows": cluster(sw["swing_lows"], "support_candidate")}

def regime(ds, fast=20, slow=50, window=50):
    closes = ds.closes()
    if len(closes) < max(slow, window) + 1:
        return unavailable(f"regime needs at least {max(slow, window)+1} closes "
                           f"(fast={fast}, slow={slow}, window={window}); got {len(closes)}")
    f, s, last = sma(closes, fast), sma(closes, slow), closes[-1]
    seg = closes[-window:]
    net = abs(seg[-1] - seg[0])
    path = sum(abs(seg[i] - seg[i - 1]) for i in range(1, len(seg)))
    er = net / path if path else 0.0     # Kaufman efficiency ratio
    change_pct = (seg[-1] / seg[0] - 1) * 100
    if er >= 0.30 and last > f > s:
        label = "trend_up"
    elif er >= 0.30 and last < f < s:
        label = "trend_down"
    elif er < 0.15:
        label = "range"
    else:
        label = "transition"
    return {"available": True, "regime": label,
            "last_close": last, f"sma_{fast}": round(f, 6), f"sma_{slow}": round(s, 6),
            "efficiency_ratio_window": round(er, 4), "window_bars": window,
            "window_change_pct": round(change_pct, 3),
            "method": ("heuristic: trend if efficiency ratio >=0.30 and "
                       "close/SMA-fast/SMA-slow aligned; range if ER <0.15; "
                       "else transition. Relative to supplied window only."),
            "note": "classification of supplied data, not a forecast or signal"}

def breaks(ds, k=2, lookback=5):
    """Structure-break flags: latest close vs most recent prior swings.
    BOS = break in prevailing swing direction; CHoCH-style = break against
    the last higher-high/higher-low (or mirrored) sequence. Heuristic."""
    sw = swings(ds, k)
    if not sw.get("available"):
        return sw
    closes = ds.closes(); last = closes[-1]
    sh, sl = sw["swing_highs"], sw["swing_lows"]
    flags = []
    recent_sh = sh[-lookback:] if sh else []
    recent_sl = sl[-lookback:] if sl else []
    if recent_sh and last > max(p["price"] for p in recent_sh):
        flags.append({"flag": "close_above_recent_swing_highs",
                      "level": max(p["price"] for p in recent_sh),
                      "last_close": last})
    if recent_sl and last < min(p["price"] for p in recent_sl):
        flags.append({"flag": "close_below_recent_swing_lows",
                      "level": min(p["price"] for p in recent_sl),
                      "last_close": last})
    seq = None
    if len(sh) >= 2 and len(sl) >= 2:
        if sh[-1]["price"] > sh[-2]["price"] and sl[-1]["price"] > sl[-2]["price"]:
            seq = "higher_highs_higher_lows"
        elif sh[-1]["price"] < sh[-2]["price"] and sl[-1]["price"] < sl[-2]["price"]:
            seq = "lower_highs_lower_lows"
        else:
            seq = "mixed_swings"
    return {"available": True, "last_close": last, "swing_sequence": seq,
            "most_recent_swing_high": sh[-1] if sh else None,
            "most_recent_swing_low": sl[-1] if sl else None,
            "break_flags": flags,
            "method": (f"latest close vs last {lookback} fractal swings (k={k}); "
                       "swing sequence from last two swing highs/lows"),
            "note": "descriptive flags on supplied bars; no continuation/reversal claim"}

def analyze(ds, k=2, tolerance_pct=0.5, atr_period=14, fast=20, slow=50):
    return {"coverage": ds.coverage(),
            "regime": regime(ds, fast, slow),
            "atr_vol_context": atr_context(ds, atr_period),
            "swings": swings(ds, k),
            "derived_levels": levels(ds, k, tolerance_pct),
            "structure_breaks": breaks(ds, k),
            "disclaimer": ("Paper/education only. Levels/regime/flags are "
                           "derived descriptively from supplied bars; no live "
                           "data, no signal, no advice, no profit promise.")}
