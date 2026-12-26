"""Desk Whale: whale-flow analysis over supplied transactions.

Net flow, accumulation vs distribution, wallet concentration (HHI),
and wash-trading heuristics -- labeled heuristics, never proof. Invalid
or incomplete transactions are excluded and counted; no usable data is
an unavailable verdict, never an invented flow.
"""
from __future__ import annotations

import datetime
from collections import Counter, defaultdict

from .common import InputError, clamp, is_number, opt_str, round2

WHALE_TRADE_USD = 10000.0


def _ts(v):
    if is_number(v):
        x = float(v)
        return x / 1000.0 if x > 1e12 else x
    if isinstance(v, str):
        try:
            dt = datetime.datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    return None


def analyze(data, whale_trade_usd=WHALE_TRADE_USD):
    if not is_number(whale_trade_usd) or whale_trade_usd <= 0:
        raise InputError("whale_trade_usd must be > 0")
    if isinstance(data, list):
        data = {"transactions": data}
    if not isinstance(data, dict) or not isinstance(
            data.get("transactions"), list):
        raise InputError("input must be an object with a 'transactions' list "
                         "(or a bare list)")
    valid, excluded = [], 0
    for t in data["transactions"]:
        if not isinstance(t, dict):
            excluded += 1
            continue
        wallet = t.get("wallet")
        side = str(t.get("side", "")).lower()
        amount = t.get("amount_usd")
        if not isinstance(wallet, str) or not wallet.strip() \
                or side not in ("buy", "sell") \
                or not is_number(amount) or amount <= 0:
            excluded += 1
            continue
        valid.append({"wallet": wallet.strip(), "side": side,
                      "amount_usd": float(amount),
                      "ts": _ts(t.get("timestamp"))})
    token = data.get("token") if isinstance(data.get("token"), dict) else {}
    base = {"token": {"symbol": opt_str(token, "symbol", "token")},
            "transactions_supplied": len(data["transactions"]),
            "transactions_used": len(valid),
            "transactions_excluded": excluded}
    if not valid:
        return {**base, "verdict": "unavailable", "score": None,
                "classification": "unavailable",
                "reasons": ["no usable transactions supplied (wallet/side/"
                            "amount_usd required); flow unavailable, "
                            "never invented"],
                "unavailable": ["transactions"]}
    buy = sum(t["amount_usd"] for t in valid if t["side"] == "buy")
    sell = sum(t["amount_usd"] for t in valid if t["side"] == "sell")
    gross, net = buy + sell, buy - sell
    net_ratio = net / gross if gross else 0.0
    per_wallet = defaultdict(lambda: {"buy": 0.0, "sell": 0.0, "n": 0})
    for t in valid:
        per_wallet[t["wallet"]][t["side"]] += t["amount_usd"]
        per_wallet[t["wallet"]]["n"] += 1
    shares = {w: (v["buy"] + v["sell"]) / gross
              for w, v in per_wallet.items()}
    hhi = sum(s * s for s in shares.values())
    top_wallet, top_share = max(shares.items(), key=lambda kv: kv[1])
    whale_trades = [t for t in valid if t["amount_usd"] >= whale_trade_usd]
    whale_buy = sum(t["amount_usd"] for t in whale_trades if t["side"] == "buy")
    whale_sell = sum(t["amount_usd"] for t in whale_trades
                     if t["side"] == "sell")
    # --- wash heuristics (labeled: patterns, not proof)
    round_trip = []
    rt_volume = 0.0
    for w, v in per_wallet.items():
        if v["buy"] > 0 and v["sell"] > 0:
            balance = min(v["buy"], v["sell"]) / max(v["buy"], v["sell"])
            if balance >= 0.8:
                round_trip.append(w)
                rt_volume += v["buy"] + v["sell"]
    amounts = Counter((round(t["amount_usd"], 2), t["side"]) for t in valid)
    equal_pairs = 0
    seen_amounts = {a for (a, _s) in amounts}
    for a in seen_amounts:
        equal_pairs += min(amounts.get((a, "buy"), 0),
                           amounts.get((a, "sell"), 0))
    timed = [t for t in valid if t["ts"] is not None]
    rapid_flips = None
    if len(timed) >= 2:
        rapid_flips = 0
        by_wallet = defaultdict(list)
        for t in timed:
            by_wallet[t["wallet"]].append(t)
        for ts_list in by_wallet.values():
            ts_list.sort(key=lambda t: t["ts"])
            for a, b in zip(ts_list, ts_list[1:]):
                if a["side"] != b["side"] and b["ts"] - a["ts"] <= 3600:
                    rapid_flips += 1
    rt_share = rt_volume / gross if gross else 0.0
    if rt_share >= 0.3 or equal_pairs >= 3:
        wash_risk = "high"
    elif rt_share >= 0.15 or equal_pairs >= 1 or (rapid_flips or 0) >= 3:
        wash_risk = "medium"
    else:
        wash_risk = "low"
    if net_ratio >= 0.2:
        classification = "accumulation"
    elif net_ratio <= -0.2:
        classification = "distribution"
    else:
        classification = "mixed/balanced"
    score = 50 + net_ratio * 40
    if top_share > 0.5:
        score -= 20
    elif top_share > 0.35:
        score -= 10
    if wash_risk == "high":
        score -= 30
    elif wash_risk == "medium":
        score -= 15
    score = clamp(score)
    low_sample = len(valid) < 3 or len(per_wallet) < 2
    if wash_risk == "high":
        verdict = "reject"
        reason = "wash-trading heuristics high (pattern, not proof): desk "                 "does not trust this flow"
    elif classification == "distribution":
        verdict = "reject"
        reason = f"distribution: net flow ${net:,.0f} ({net_ratio:.0%} of gross)"
    elif low_sample:
        verdict = "abstain"
        reason = "sample too small to classify whale flow honestly"
    elif classification == "accumulation" and score >= 65:
        verdict = "approve"
        reason = f"accumulation: net flow ${net:,.0f} ({net_ratio:.0%} of gross)"
    else:
        verdict = "abstain"
        reason = f"{classification} flow; no clear whale edge"
    return {
        **base, "verdict": verdict, "score": round2(score),
        "classification": classification,
        "buy_usd": round2(buy), "sell_usd": round2(sell),
        "gross_usd": round2(gross), "net_flow_usd": round2(net),
        "net_ratio": round(net_ratio, 4),
        "unique_wallets": len(per_wallet),
        "top_wallet": top_wallet, "top_wallet_share": round(top_share, 4),
        "concentration_hhi": round(hhi, 4),
        "whale_trade_threshold_usd": float(whale_trade_usd),
        "whale_trades": len(whale_trades),
        "whale_net_usd": round2(whale_buy - whale_sell),
        "wash_heuristics": {
            "label": "heuristics only -- patterns consistent with wash "
                     "trading, not proof of it",
            "risk": wash_risk,
            "round_trip_wallets": round_trip,
            "round_trip_volume_share": round(rt_share, 4),
            "equal_amount_opposite_pairs": equal_pairs,
            "rapid_flips_within_1h": rapid_flips,
        },
        "unavailable": ([] if rapid_flips is not None else
                        ["timestamps (rapid-flip heuristic unavailable)"]),
        "reasons": [reason],
    }
