"""Desk Rug: rug/honeypot checks over supplied contract facts.

Fail-closed throughout: a missing required fact is a refusal, not a
pass. Active mint/freeze authority and cannot-sell are vetoes. This
seat checks facts Erik/teammates supply; it fetches nothing on-chain.
"""
from __future__ import annotations

from .common import InputError, clamp, is_number, opt_num, opt_str, round2

DEFAULTS = {"min_lp_secured_pct": 90.0, "max_buy_tax_pct": 10.0,
            "max_sell_tax_pct": 10.0, "max_top1_pct": 20.0,
            "max_top10_pct": 50.0}
RENOUNCED = (None, "", "renounced", "none", "null", "burned")


def _authority(data, field, vetoes, missing, checks):
    if field not in data:
        missing.append(field)
        checks[field] = "unavailable (missing = refuse)"
        return
    v = data[field]
    if v is not None and not isinstance(v, str):
        raise InputError(f"{field} must be null/'renounced' or an address string")
    if isinstance(v, str) and v.strip().lower() in RENOUNCED:
        v = None
    if v is None:
        checks[field] = "renounced/none"
    else:
        vetoes.append(f"{field} is ACTIVE ({v[:12]}...): contract can "
                      + ("mint new supply" if field == "mint_authority"
                         else "freeze holder accounts"))
        checks[field] = "ACTIVE"


def check(data, params=None):
    if not isinstance(data, dict):
        raise InputError("input must be a JSON object of contract facts")
    p = dict(DEFAULTS)
    if params:
        for k, v in params.items():
            if k not in p or not is_number(v) or v < 0:
                raise InputError(f"invalid parameter {k!r}")
            p[k] = float(v)
    vetoes, refuses, warnings, missing, checks = [], [], [], [], {}
    score = 100.0
    _authority(data, "mint_authority", vetoes, missing, checks)
    _authority(data, "freeze_authority", vetoes, missing, checks)
    # --- LP lock/burn
    lp = data.get("lp")
    if not isinstance(lp, dict):
        missing.append("lp")
        checks["lp"] = "unavailable (missing = refuse)"
    else:
        locked = opt_num(lp, "locked_pct", "lp")
        burned = opt_num(lp, "burned_pct", "lp")
        for name, v in (("locked_pct", locked), ("burned_pct", burned)):
            if v is not None and not 0 <= v <= 100:
                raise InputError(f"lp.{name} must be 0..100")
        if locked is not None and burned is not None and locked + burned > 100:
            raise InputError("lp.locked_pct + lp.burned_pct cannot exceed 100")
        known = (locked or 0) + (burned or 0)
        checks["lp_secured_pct_known"] = round2(known)
        if locked is None and burned is None:
            missing.append("lp.locked_pct/lp.burned_pct")
        elif known < p["min_lp_secured_pct"]:
            if locked is None or burned is None:
                missing.append("lp.locked_pct" if locked is None
                               else "lp.burned_pct")
                refuses.append(f"LP secured known {known:.0f}% < "
                               f"{p['min_lp_secured_pct']:.0f}% and the rest "
                               "is unavailable (fail-closed)")
            else:
                refuses.append(f"LP secured {known:.0f}% < required "
                               f"{p['min_lp_secured_pct']:.0f}% "
                               "(locked+burned)")
        days = opt_num(lp, "lock_days_remaining", "lp")
        if locked and locked > 0:
            if days is None:
                warnings.append("LP lock duration unavailable: locked share "
                                "counted, expiry unknown")
                score -= 10
            elif days < 7:
                refuses.append(f"LP unlocks in {days:.0f} days (< 7): "
                               "rug window imminent")
            elif days < 30:
                warnings.append(f"LP unlocks in {days:.0f} days (< 30)")
                score -= 10
            checks["lp_lock_days_remaining"] = days
    # --- sell check (honeypot)
    sc = data.get("sell_check")
    if not isinstance(sc, dict) or "can_sell" not in sc:
        missing.append("sell_check.can_sell")
        checks["sell_check"] = "unavailable (missing = refuse)"
    elif not isinstance(sc["can_sell"], bool):
        raise InputError("sell_check.can_sell must be true or false")
    elif sc["can_sell"] is False:
        vetoes.append("sell check FAILED: cannot sell (honeypot pattern)")
        checks["sell_check"] = "CANNOT SELL"
    else:
        checks["sell_check"] = "can sell (supplied simulation/fact)"
    # --- taxes
    taxes = data.get("taxes")
    if not isinstance(taxes, dict):
        missing.append("taxes")
    else:
        for side, cap_key in (("buy_pct", "max_buy_tax_pct"),
                              ("sell_pct", "max_sell_tax_pct")):
            v = opt_num(taxes, side, "taxes")
            if v is None:
                missing.append(f"taxes.{side}")
                continue
            if not 0 <= v <= 100:
                raise InputError(f"taxes.{side} must be 0..100")
            checks[f"tax_{side}"] = v
            if side == "sell_pct" and v >= 50:
                vetoes.append(f"sell tax {v:.0f}% >= 50%: honeypot-grade")
            elif v > p[cap_key]:
                refuses.append(f"{side.replace('_pct', '')} tax {v:.1f}% > "
                               f"cap {p[cap_key]:.0f}%")
            elif v > 5:
                warnings.append(f"{side.replace('_pct', '')} tax {v:.1f}% "
                                "is elevated (> 5%)")
                score -= 10
    # --- holder concentration
    holders = data.get("holders")
    if not isinstance(holders, dict):
        missing.append("holders")
    else:
        top10 = opt_num(holders, "top10_pct", "holders")
        top1 = opt_num(holders, "top1_pct", "holders")
        for name, v in (("top1_pct", top1), ("top10_pct", top10)):
            if v is not None and not 0 <= v <= 100:
                raise InputError(f"holders.{name} must be 0..100")
        if top10 is None:
            missing.append("holders.top10_pct")
        elif top10 > p["max_top10_pct"]:
            refuses.append(f"top-10 holders {top10:.0f}% > cap "
                           f"{p['max_top10_pct']:.0f}%")
        elif top10 > 35:
            warnings.append(f"top-10 holders {top10:.0f}% concentrated")
            score -= 15
        checks["holders_top10_pct"] = top10
        if top1 is None:
            warnings.append("holders.top1_pct unavailable (optional fact)")
            score -= 5
        elif top1 > p["max_top1_pct"]:
            refuses.append(f"top holder {top1:.0f}% > cap "
                           f"{p['max_top1_pct']:.0f}%")
        elif top1 > 10:
            warnings.append(f"top holder {top1:.0f}% is large")
            score -= 10
        checks["holders_top1_pct"] = top1
        count = opt_num(holders, "holder_count", "holders")
        if count is not None and count < 100:
            warnings.append(f"only {count:.0f} holders (< 100)")
            score -= 10
        checks["holder_count"] = count
    # --- optional owner privileges (absence labeled, not a refusal)
    priv = data.get("owner_privileges")
    if not isinstance(priv, dict):
        warnings.append("owner_privileges not supplied: pause/blacklist/"
                        "proxy powers unavailable, not assumed safe")
        score -= 5
    else:
        for flag, label in (("can_pause", "pause trading"),
                            ("can_blacklist", "blacklist wallets"),
                            ("can_change_tax", "change taxes"),
                            ("proxy_upgradeable", "upgrade contract (proxy)")):
            v = priv.get(flag)
            if v is True:
                warnings.append(f"owner can {label}")
                score -= 10
            checks[f"privilege_{flag}"] = v
    if missing:
        refuses.append("missing required facts (unavailable, fail-closed): "
                       + ", ".join(missing))
    score = clamp(score)
    if vetoes:
        verdict = "veto"
    elif refuses:
        verdict = "reject"
    elif score >= 70:
        verdict = "approve"
    elif score >= 50:
        verdict = "abstain"
    else:
        verdict = "reject"
    token = data.get("token") if isinstance(data.get("token"), dict) else {}
    return {
        "verdict": verdict, "score": round2(score),
        "token": {"symbol": opt_str(token, "symbol", "token"),
                  "address": opt_str(token, "address", "token"),
                  "chain": opt_str(token, "chain", "token")},
        "checks": checks, "vetoes": vetoes, "refusals": refuses,
        "warnings": warnings, "missing_required": missing,
        "params": p,
        "reasons": (vetoes or refuses or
                    [f"all required checks pass; score {score:.0f}/100"
                     + (f" with {len(warnings)} warning(s)" if warnings
                        else "")]),
    }
