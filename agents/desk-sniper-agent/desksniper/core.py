"""Desk Sniper: entry timing and AMM quote inside desk caps.

Constant-product AMM math over supplied pool reserves: tokens out,
effective price, price impact/slippage. Hard caps (fail-closed):
position <= 1% of bankroll, token exposure after <= 5%, desk exposure
after <= 15%. Overextended entries (spot far above the supplied
reference / entry zone) are refused, not chased. Paper quote only.
"""
from __future__ import annotations

from .common import InputError, clamp, is_number, opt_num, opt_str, round2

CAPS = {"max_position_pct": 1.0, "max_token_exposure_pct": 5.0,
        "max_desk_exposure_pct": 15.0}
DEFAULTS = {"max_price_impact_pct": 3.0, "max_premium_pct": 30.0,
            "slippage_tolerance_pct": 2.0, "entry_zone_top_pct": 10.0}


def quote(data, params=None):
    if not isinstance(data, dict):
        raise InputError("input must be a JSON object (quote request)")
    p = dict(DEFAULTS)
    if params:
        for k, v in params.items():
            if k not in p or not is_number(v) or v < 0:
                raise InputError(f"invalid parameter {k!r}")
            p[k] = float(v)
    pool = data.get("pool")
    if not isinstance(pool, dict):
        raise InputError("pool {reserve_quote_usd, reserve_token} is "
                         "required (missing = refused)")
    reserve_quote = opt_num(pool, "reserve_quote_usd", "pool")
    reserve_token = opt_num(pool, "reserve_token", "pool")
    if reserve_quote is None or reserve_token is None:
        raise InputError("pool.reserve_quote_usd and pool.reserve_token "
                         "are required (missing = refused, never invented)")
    if reserve_quote <= 0 or reserve_token <= 0:
        raise InputError("pool reserves must be > 0")
    trade = opt_num(data, "trade_usd")
    bankroll = opt_num(data, "bankroll_usd")
    token_exp = opt_num(data, "token_exposure_usd")
    desk_exp = opt_num(data, "desk_exposure_usd")
    missing = [n for n, v in (("trade_usd", trade),
                              ("bankroll_usd", bankroll),
                              ("token_exposure_usd", token_exp),
                              ("desk_exposure_usd", desk_exp)) if v is None]
    if missing:
        raise InputError("missing required fields (fail-closed sizing): "
                         + ", ".join(missing))
    if trade <= 0 or bankroll <= 0:
        raise InputError("trade_usd and bankroll_usd must be > 0")
    if token_exp < 0 or desk_exp < 0:
        raise InputError("exposures cannot be negative")
    reference = opt_num(data, "reference_price_usd")
    recent_high = opt_num(data, "recent_high_usd")
    if reference is not None and reference <= 0:
        raise InputError("reference_price_usd must be > 0")
    if recent_high is not None and recent_high <= 0:
        raise InputError("recent_high_usd must be > 0")
    spot = reserve_quote / reserve_token
    tokens_out = reserve_token * trade / (reserve_quote + trade)
    effective = trade / tokens_out
    impact_pct = (effective / spot - 1.0) * 100.0
    min_tokens_out = tokens_out * (1 - p["slippage_tolerance_pct"] / 100.0)
    max_position = bankroll * CAPS["max_position_pct"] / 100.0
    token_room = bankroll * CAPS["max_token_exposure_pct"] / 100.0 - token_exp
    desk_room = bankroll * CAPS["max_desk_exposure_pct"] / 100.0 - desk_exp
    max_size = min(max_position, token_room, desk_room)
    refuses, warnings, unavailable = [], [], []
    if max_size <= 0:
        refuses.append("no room under desk caps (token/desk exposure "
                       "already at or over cap)")
    elif trade > max_size:
        binding = ("1% position cap" if max_size == max_position else
                   "5% token exposure cap" if max_size == token_room
                   else "15% desk exposure cap")
        refuses.append(f"trade ${trade:,.2f} exceeds max size "
                       f"${max_size:,.2f} ({binding}); size down, do not "
                       "override caps")
    if impact_pct > p["max_price_impact_pct"]:
        refuses.append(f"price impact {impact_pct:.2f}% > cap "
                       f"{p['max_price_impact_pct']:.2f}%: pool too thin "
                       "for this size")
    elif impact_pct > p["max_price_impact_pct"] / 2:
        warnings.append(f"price impact {impact_pct:.2f}% is over half the cap")
    premium_pct = None
    entry_zone = None
    if reference is None:
        unavailable.append("reference_price_usd (entry zone/premium "
                           "unavailable: cannot approve entry timing)")
    else:
        premium_pct = (spot / reference - 1.0) * 100.0
        zone_top = reference * (1 + p["entry_zone_top_pct"] / 100.0)
        entry_zone = {"reference_price_usd": reference,
                      "zone_low_usd": round(reference * 0.90, 10),
                      "zone_high_usd": round(zone_top, 10),
                      "spot_in_zone": spot <= zone_top}
        if premium_pct > p["max_premium_pct"]:
            refuses.append(f"overextended: spot is {premium_pct:.0f}% above "
                           f"reference (> {p['max_premium_pct']:.0f}% cap); "
                           "refusing to chase")
        elif spot > zone_top:
            refuses.append(f"spot above entry zone top "
                           f"(${zone_top:.6g}); wait for the zone, "
                           "do not chase")
        elif premium_pct > 0:
            warnings.append(f"spot {premium_pct:.1f}% above reference, "
                            "inside entry zone")
    if recent_high is not None and spot >= 0.98 * recent_high:
        warnings.append("spot within 2% of supplied recent high: "
                        "breakout-chase risk")
    score = 100.0 - min(50.0, impact_pct * 10)
    if premium_pct is not None and premium_pct > 0:
        score -= min(40.0, premium_pct)
    score -= 5 * len(warnings)
    score = clamp(score)
    if refuses:
        verdict = "reject"
    elif unavailable:
        verdict = "abstain"
    elif score >= 60:
        verdict = "approve"
    else:
        verdict = "abstain"
    token = data.get("token") if isinstance(data.get("token"), dict) else {}
    return {
        "verdict": verdict, "score": round2(score),
        "token": {"symbol": opt_str(token, "symbol", "token")},
        "spot_price_usd": round(spot, 10),
        "quote": {
            "trade_usd": trade, "tokens_out": round(tokens_out, 6),
            "effective_price_usd": round(effective, 10),
            "price_impact_pct": round2(impact_pct),
            "slippage_vs_spot_pct": round2(impact_pct),
            "min_tokens_out_at_tolerance": round(min_tokens_out, 6),
            "slippage_tolerance_pct": p["slippage_tolerance_pct"],
            "amm_model": "constant-product (x*y=k) over supplied reserves; "
                         "fees not modeled unless reserves already net them",
        },
        "caps": {**CAPS, "bankroll_usd": bankroll,
                 "max_position_usd": round2(max_position),
                 "token_room_usd": round2(token_room),
                 "desk_room_usd": round2(desk_room),
                 "max_size_usd": round2(max(max_size, 0.0)),
                 "within_caps": bool(max_size > 0 and trade <= max_size)},
        "entry_zone": entry_zone,
        "premium_over_reference_pct": round2(premium_pct),
        "refusals": refuses, "warnings": warnings,
        "unavailable": unavailable, "params": p,
        "reasons": (refuses or unavailable or
                    [f"entry inside zone/caps; impact {impact_pct:.2f}%, "
                     f"score {score:.0f}/100"]),
    }
