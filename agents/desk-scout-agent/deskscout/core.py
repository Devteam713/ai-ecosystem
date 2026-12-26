"""Desk Scout: fresh-launch discovery scoring over supplied pairs.

Accepts DexScreener-shaped pair objects (or a simplified flat shape).
Floors (fail-closed): liquidity >= $25k, 24h volume >= $10k, market cap
>= $50k, pair age >= min_age_hours (default 1h fresh-launch mode;
strict mode = 24h, matching the older meme-desk rule). Missing floor
fields reject the pair as unavailable -- never estimated.
"""
from __future__ import annotations

import datetime
import time

from .common import InputError, clamp, is_number, round2

DEFAULT_FLOORS = {"min_liquidity_usd": 25000.0, "min_volume_h24_usd": 10000.0,
                  "min_market_cap_usd": 50000.0}
FRESH_MIN_AGE_HOURS = 1.0
STRICT_MIN_AGE_HOURS = 24.0


def parse_time(value, where="time"):
    """Epoch seconds/ms or ISO-8601 -> epoch seconds (float)."""
    if is_number(value):
        v = float(value)
        return v / 1000.0 if v > 1e12 else v
    if isinstance(value, str):
        s = value.strip().replace("Z", "+00:00")
        try:
            dt = datetime.datetime.fromisoformat(s)
        except ValueError:
            raise InputError(f"{where} must be epoch seconds/ms or ISO-8601")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    raise InputError(f"{where} must be epoch seconds/ms or ISO-8601")


def _nested(obj, *keys):
    cur = obj
    for k in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _num_or_none(v):
    return float(v) if is_number(v) else None


def normalize_pair(p):
    if not isinstance(p, dict):
        raise InputError("each pair must be an object")
    mcap = _num_or_none(p.get("marketCap", p.get("market_cap_usd")))
    mcap_source = "marketCap" if mcap is not None else None
    if mcap is None:
        mcap = _num_or_none(p.get("fdv", p.get("fdv_usd")))
        mcap_source = "fdv (fallback, labeled)" if mcap is not None else None
    created = p.get("pairCreatedAt", p.get("created_at"))
    return {
        "symbol": _nested(p, "baseToken", "symbol") or p.get("symbol"),
        "address": _nested(p, "baseToken", "address") or p.get("address"),
        "pair_address": p.get("pairAddress") or p.get("pair_address"),
        "chain": p.get("chainId") or p.get("chain"),
        "dex": p.get("dexId") or p.get("dex"),
        "price_usd": _num_or_none(p.get("priceUsd", p.get("price_usd"))),
        "liquidity_usd": _num_or_none(
            _nested(p, "liquidity", "usd") if isinstance(p.get("liquidity"), dict)
            else p.get("liquidity_usd")),
        "volume_h24_usd": _num_or_none(
            _nested(p, "volume", "h24") if isinstance(p.get("volume"), dict)
            else p.get("volume_h24_usd")),
        "market_cap_usd": mcap, "market_cap_source": mcap_source,
        "created_raw": created,
        "buys_h24": _num_or_none(_nested(p, "txns", "h24", "buys")),
        "sells_h24": _num_or_none(_nested(p, "txns", "h24", "sells")),
        "price_change_h24_pct": _num_or_none(_nested(p, "priceChange", "h24")),
        "price_change_h1_pct": _num_or_none(_nested(p, "priceChange", "h1")),
    }


def _score(n, age_hours):
    parts, unavailable, flags = {}, [], []
    liq, vol, mcap = n["liquidity_usd"], n["volume_h24_usd"], n["market_cap_usd"]
    parts["liquidity"] = (25 if liq >= 250000 else 20 if liq >= 100000
                          else 15 if liq >= 50000 else 10)
    turnover = vol / liq if liq else 0
    parts["turnover"] = (20 if turnover >= 1 else 16 if turnover >= 0.5
                         else 12 if turnover >= 0.25 else 8 if turnover >= 0.1
                         else 4)
    parts["market_cap"] = (15 if mcap >= 1_000_000 else 12 if mcap >= 500000
                           else 9 if mcap >= 250000 else 6 if mcap >= 100000
                           else 3)
    buys, sells = n["buys_h24"], n["sells_h24"]
    if buys is None or sells is None or buys + sells <= 0:
        parts["buy_pressure"] = 0
        unavailable.append("txns.h24 buys/sells")
    else:
        ratio = buys / (buys + sells)
        parts["buy_pressure"] = (15 if ratio >= 0.6 else 12 if ratio >= 0.55
                                 else 9 if ratio >= 0.5 else 5 if ratio >= 0.45
                                 else 2)
    parts["age"] = (10 if age_hours <= 6 else 8 if age_hours <= 24
                    else 6 if age_hours <= 72 else 4 if age_hours <= 168 else 2)
    ratio_ml = mcap / liq if liq else float("inf")
    parts["dislocation"] = (15 if ratio_ml <= 5 else 12 if ratio_ml <= 10
                            else 8 if ratio_ml <= 20 else 4 if ratio_ml <= 40
                            else 0)
    if ratio_ml > 20:
        flags.append(f"thin-liquidity dislocation: mcap/liquidity "
                     f"{ratio_ml:.1f}x > 20x")
    pc = n["price_change_h24_pct"]
    if pc is not None and abs(pc) > 100:
        flags.append(f"extreme 24h move {pc:.0f}%: dislocation/overextension "
                     "risk, sniper seat must check entry zone")
    total = clamp(sum(parts.values()))
    return total, parts, unavailable, flags, turnover, ratio_ml


def scan(data, min_age_hours=FRESH_MIN_AGE_HOURS, now=None,
         floors=None):
    if not is_number(min_age_hours) or min_age_hours < 0:
        raise InputError("min_age_hours must be >= 0")
    fl = dict(DEFAULT_FLOORS)
    if floors:
        for k, v in floors.items():
            if k not in fl or not is_number(v) or v < 0:
                raise InputError(f"invalid floor {k!r}")
            fl[k] = float(v)
    pairs = data.get("pairs") if isinstance(data, dict) else data
    if not isinstance(pairs, list):
        raise InputError("input must be a list of pairs or an object with "
                         "a 'pairs' list")
    now_s = parse_time(now, "now") if now is not None else time.time()
    candidates, rejected = [], []
    priced = {}
    for raw in pairs:
        n = normalize_pair(raw)
        if n["price_usd"] and (n["address"] or n["symbol"]):
            priced.setdefault(n["address"] or n["symbol"], []).append(
                n["price_usd"])
        missing = [f for f in ("liquidity_usd", "volume_h24_usd",
                               "market_cap_usd") if n[f] is None]
        if n["created_raw"] is None:
            missing.append("pairCreatedAt")
        base = {"symbol": n["symbol"], "address": n["address"],
                "pair_address": n["pair_address"], "chain": n["chain"],
                "dex": n["dex"]}
        if missing:
            rejected.append({**base, "verdict": "reject",
                             "reasons": ["missing floor data (unavailable, "
                                         "fail-closed): " + ", ".join(missing)],
                             "unavailable": missing})
            continue
        age_hours = (now_s - parse_time(n["created_raw"],
                                        "pairCreatedAt")) / 3600.0
        reasons = []
        if age_hours < 0:
            reasons.append("pairCreatedAt is in the future: age unavailable, "
                           "refused")
        elif age_hours < min_age_hours:
            reasons.append(f"too young: age {age_hours:.2f}h < min "
                           f"{min_age_hours}h")
        if n["liquidity_usd"] < fl["min_liquidity_usd"]:
            reasons.append(f"liquidity ${n['liquidity_usd']:,.0f} < floor "
                           f"${fl['min_liquidity_usd']:,.0f}")
        if n["volume_h24_usd"] < fl["min_volume_h24_usd"]:
            reasons.append(f"24h volume ${n['volume_h24_usd']:,.0f} < floor "
                           f"${fl['min_volume_h24_usd']:,.0f}")
        if n["market_cap_usd"] < fl["min_market_cap_usd"]:
            reasons.append(f"market cap ${n['market_cap_usd']:,.0f} < floor "
                           f"${fl['min_market_cap_usd']:,.0f}")
        if reasons:
            rejected.append({**base, "verdict": "reject",
                             "age_hours": round2(max(age_hours, 0)),
                             "liquidity_usd": n["liquidity_usd"],
                             "volume_h24_usd": n["volume_h24_usd"],
                             "market_cap_usd": n["market_cap_usd"],
                             "reasons": reasons, "unavailable": []})
            continue
        score, parts, unavailable, flags, turnover, ratio_ml = _score(
            n, age_hours)
        candidates.append({
            **base, "price_usd": n["price_usd"],
            "liquidity_usd": n["liquidity_usd"],
            "volume_h24_usd": n["volume_h24_usd"],
            "market_cap_usd": n["market_cap_usd"],
            "market_cap_source": n["market_cap_source"],
            "age_hours": round2(age_hours),
            "turnover_vol_over_liq": round(turnover, 3),
            "mcap_over_liquidity": round(ratio_ml, 2),
            "score": round2(score), "score_parts": parts,
            "verdict": ("approve" if score >= 70 else
                        "abstain" if score >= 50 else "reject"),
            "flags": flags, "unavailable": unavailable,
            "reasons": [f"passes floors (liq/vol/mcap/age>={min_age_hours}h); "
                        f"score {score:.0f}/100"]})
    # Cross-pair price dislocation for the same token across supplied pairs.
    for c in candidates:
        prices = priced.get(c["address"] or c["symbol"], [])
        if len(prices) >= 2 and min(prices) > 0:
            spread = (max(prices) - min(prices)) / min(prices) * 100
            c["cross_pair_price_spread_pct"] = round2(spread)
            if spread > 5:
                c["flags"].append(
                    f"cross-pair price dislocation {spread:.1f}% across "
                    f"{len(prices)} supplied pairs")
    candidates.sort(key=lambda c: c["score"], reverse=True)
    mode = ("strict (24h meme-desk rule)" if min_age_hours >= STRICT_MIN_AGE_HOURS
            else "fresh-launch")
    return {
        "mode": mode, "min_age_hours": float(min_age_hours),
        "floors": fl, "pairs_supplied": len(pairs),
        "candidates": candidates, "rejected": rejected,
        "candidate_count": len(candidates), "rejected_count": len(rejected),
        "age_rule_note": "Fresh-launch mode defaults to a 1h minimum age so "
                         "the desk can see new launches early; strict mode "
                         "(--strict, 24h) matches the older meme-desk rule. "
                         "The tension is real: earlier = more rug/whale "
                         "unknowns, which is why rug/whale/risk seats "
                         "still gate every candidate.",
    }
