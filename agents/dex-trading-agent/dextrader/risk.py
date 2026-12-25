"""Token/pool risk gate over supplied contract + pool data.

Fail-closed: missing safety data = refuse, never assume safe.
Honeypot lesson (VISH): if you cannot sell, you do not buy -- a
sell-check that fails or is missing refuses the trade.
"""
from __future__ import annotations

DEFAULTS = {
    "min_liquidity_usd": 25000.0,
    "min_age_hours": 24.0,
    "max_price_impact_percent": 3.0,
    "max_top_holder_percent": 25.0,
    "max_sell_tax_percent": 10.0,
    "max_buy_tax_percent": 10.0,
}

# Fields that must be present (supplied) or the trade is refused.
REQUIRED = ("liquidity_usd", "age_hours", "sell_check_passed",
            "mint_authority_revoked", "freeze_authority_revoked",
            "lp_locked_or_burned")


def assess(token: dict, quote: dict | None = None,
           limits: dict | None = None) -> dict:
    """token: supplied facts. Unknown/missing required fact -> refuse."""
    if not isinstance(token, dict) or not token:
        return {"verdict": "refuse", "reasons": ["no token data supplied"],
                "flags": [], "missing": list(REQUIRED)}
    lim = {**DEFAULTS, **(limits or {})}
    reasons, flags = [], []
    missing = [f for f in REQUIRED if token.get(f) is None]
    if missing:
        reasons.append("missing required safety data (fail-closed): "
                       + ", ".join(missing))
    if token.get("sell_check_passed") is False:
        reasons.append("HONEYPOT: sell-check failed -- cannot sell, refuse")
    if token.get("mint_authority_revoked") is False:
        reasons.append("mint authority not revoked (supply can be inflated)")
    if token.get("freeze_authority_revoked") is False:
        reasons.append("freeze authority not revoked (wallet can be frozen)")
    if token.get("lp_locked_or_burned") is False:
        reasons.append("LP not locked or burned (liquidity can be pulled)")
    liq = token.get("liquidity_usd")
    if liq is not None and float(liq) < lim["min_liquidity_usd"]:
        reasons.append(f"liquidity ${float(liq):,.0f} below floor "
                       f"${lim['min_liquidity_usd']:,.0f}")
    age = token.get("age_hours")
    if age is not None and float(age) < lim["min_age_hours"]:
        reasons.append(f"pool age {float(age):.1f}h below floor "
                       f"{lim['min_age_hours']:.0f}h")
    for tax_field, lim_key in (("sell_tax_percent", "max_sell_tax_percent"),
                               ("buy_tax_percent", "max_buy_tax_percent")):
        v = token.get(tax_field)
        if v is not None and float(v) > lim[lim_key]:
            reasons.append(f"{tax_field} {float(v):.1f}% above cap "
                           f"{lim[lim_key]:.0f}%")
    top = token.get("top_holder_percent")
    if top is not None and float(top) > lim["max_top_holder_percent"]:
        flags.append(f"concentration: top holder {float(top):.1f}% "
                     f"> {lim['max_top_holder_percent']:.0f}%")
    # Wash-volume heuristic: volume dwarfing liquidity is a flag, not proof.
    vol = token.get("volume_24h_usd")
    if vol is not None and liq:
        ratio = float(vol) / float(liq)
        if ratio > 10:
            flags.append(f"wash-volume heuristic: 24h volume is "
                         f"{ratio:.1f}x liquidity")
    if token.get("owner_renounced") is False:
        flags.append("ownership not renounced (owner can change rules)")
    if quote is not None:
        impact = quote.get("price_impact_percent")
        if impact is not None and impact > lim["max_price_impact_percent"]:
            reasons.append(f"price impact {impact:.2f}% above cap "
                           f"{lim['max_price_impact_percent']:.0f}%")
    return {
        "verdict": "refuse" if reasons else "pass",
        "reasons": reasons, "flags": flags, "missing": missing,
        "limits": lim,
        "note": "Supplied-data check only; passing is not a safety "
                "guarantee. Missing data refuses, never assumes safe.",
    }
