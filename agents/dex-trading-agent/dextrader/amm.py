"""Constant-product AMM math (x*y=k) over supplied pool data.

Pure standard-library arithmetic. No network, no wallet, no signing:
quotes only. Paper fills use these quotes in paper.py.
"""
from __future__ import annotations

import re

# Secret-shaped input is refused without echo. This agent must never see
# a seed phrase or private key -- paper first, and live (if ever) signs
# in Erik's own wallet, never here.
SECRET_RE = re.compile(
    r"(sk_live_|sk_test_|ghp_|github_pat_|AKIA[0-9A-Z]{16}|xox[bap]-|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[:=]\s*\S+|"
    r"password\s*[:=]\s*\S+|bearer\s+[A-Za-z0-9._-]{16,}|"
    r"\b(?:0x)?[0-9a-fA-F]{64}\b|"
    r"(?:seed|mnemonic|private[_ ]?key)\s*[:=])", re.I)

FEE_TIERS = (0.0001, 0.0005, 0.0025, 0.003, 0.01)  # 0.01% .. 1%


class InputError(ValueError):
    """Bad user input; CLI maps this to exit 2 without a traceback."""


def reject_secret_shaped(text, where: str = "input") -> None:
    if text and isinstance(text, str) and SECRET_RE.search(text):
        raise InputError(
            f"secret-shaped value in {where} refused (not echoed); "
            "this agent never takes seeds, private keys, or credentials")
    # Bare seed-phrase shape: 12/24 lowercase words and nothing else.
    if text and isinstance(text, str):
        words = text.strip().split()
        if len(words) in (12, 15, 18, 21, 24) and all(
                w.isalpha() and w.islower() for w in words):
            raise InputError(
                f"seed-phrase-shaped value in {where} refused (not echoed); "
                "never enter a seed phrase anywhere but your own wallet")


def _pos(name, value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise InputError(f"{name} must be a number")
    if v <= 0:
        raise InputError(f"{name} must be > 0")
    return v


def quote(reserve_in, reserve_out, amount_in, fee=0.003,
          slippage_tolerance=0.005):
    """Exact-in quote for one constant-product pool.

    Returns amount_out (fee applied), spot/execution price, price impact,
    min_received under the slippage tolerance, and post-trade reserves.
    """
    rin, rout = _pos("reserve_in", reserve_in), _pos("reserve_out", reserve_out)
    amt = _pos("amount_in", amount_in)
    fee = float(fee)
    if not 0 <= fee < 0.1:
        raise InputError("fee must be in [0, 0.1)")
    slip = float(slippage_tolerance)
    if not 0 <= slip < 1:
        raise InputError("slippage_tolerance must be in [0, 1)")
    amt_after_fee = amt * (1 - fee)
    amount_out = rout * amt_after_fee / (rin + amt_after_fee)
    spot = rout / rin
    execution = amount_out / amt
    impact = 1 - execution / spot if spot else 0.0
    return {
        "amount_in": amt, "amount_out": amount_out,
        "fee_fraction": fee, "fee_amount_in": amt * fee,
        "spot_price_out_per_in": spot,
        "execution_price_out_per_in": execution,
        "price_impact_fraction": impact,
        "price_impact_percent": impact * 100,
        "slippage_tolerance_fraction": slip,
        "min_received": amount_out * (1 - slip),
        "reserve_in_after": rin + amt,
        "reserve_out_after": rout - amount_out,
        "k_before": rin * rout,
        "k_after": (rin + amt) * (rout - amount_out),
    }


def amount_in_for_out(reserve_in, reserve_out, amount_out, fee=0.003):
    """Exact-out: input required to receive amount_out (fee included)."""
    rin, rout = _pos("reserve_in", reserve_in), _pos("reserve_out", reserve_out)
    out = _pos("amount_out", amount_out)
    if out >= rout:
        raise InputError("amount_out must be < reserve_out (pool cannot pay it)")
    fee = float(fee)
    if not 0 <= fee < 0.1:
        raise InputError("fee must be in [0, 0.1)")
    return rin * out / ((rout - out) * (1 - fee))


def route_quote(hops, amount_in, slippage_tolerance=0.005):
    """Multi-hop quote. hops: [{reserve_in, reserve_out, fee?, label?}]."""
    if not hops:
        raise InputError("route needs at least one hop")
    amt = _pos("amount_in", amount_in)
    legs, total_impact_spot = [], 1.0
    for i, hop in enumerate(hops):
        if not isinstance(hop, dict):
            raise InputError(f"hop {i} must be an object")
        q = quote(hop.get("reserve_in"), hop.get("reserve_out"), amt,
                  fee=hop.get("fee", 0.003),
                  slippage_tolerance=slippage_tolerance)
        q["label"] = hop.get("label", f"hop-{i + 1}")
        legs.append(q)
        total_impact_spot *= q["spot_price_out_per_in"]
        amt = q["amount_out"]
    execution = amt / float(amount_in)
    return {
        "amount_in": float(amount_in), "amount_out": amt,
        "hops": legs, "hop_count": len(legs),
        "execution_price_out_per_in": execution,
        "price_impact_percent": (1 - execution / total_impact_spot) * 100
        if total_impact_spot else 0.0,
        "min_received": amt * (1 - float(slippage_tolerance)),
    }


def compare_routes(routes, amount_in, slippage_tolerance=0.005):
    """routes: [{name, hops:[...]}] -> ranked best amount_out first."""
    if not routes:
        raise InputError("no routes supplied")
    ranked = []
    for r in routes:
        q = route_quote(r.get("hops") or [], amount_in, slippage_tolerance)
        q["name"] = r.get("name", "route")
        ranked.append(q)
    ranked.sort(key=lambda q: q["amount_out"], reverse=True)
    best = ranked[0]["amount_out"]
    for q in ranked:
        q["vs_best_percent"] = (q["amount_out"] / best - 1) * 100 if best else 0.0
    return {"best_route": ranked[0]["name"], "routes": ranked,
            "amount_in": float(amount_in)}
