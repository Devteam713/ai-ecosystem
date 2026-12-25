"""Optional DexScreener public-data adapter (no key required).

OFF by default: supplied data is the default everywhere. Fetching only
happens on an explicit CLI `--live` flag, fails closed on any error,
and returns parsed pool facts -- it never trades, signs, or sends.
"""
from __future__ import annotations

import json
import urllib.request

from .amm import InputError, reject_secret_shaped

API = "https://api.dexscreener.com/latest/dex/pairs"


def parse_pair(payload: dict) -> dict:
    """DexScreener pair payload -> supplied-data shape for risk/paper."""
    pairs = (payload or {}).get("pairs") or []
    if not pairs:
        raise InputError("no pairs in DexScreener payload (unavailable)")
    p = pairs[0]
    liq = (p.get("liquidity") or {}).get("usd")
    created = p.get("pairCreatedAt")
    age_hours = None
    if created:
        import datetime
        now = datetime.datetime.now(datetime.timezone.utc).timestamp()
        age_hours = max(0.0, (now - created / 1000) / 3600)
    return {
        "symbol": (p.get("baseToken") or {}).get("symbol"),
        "price_usd": float(p["priceUsd"]) if p.get("priceUsd") else None,
        "liquidity_usd": float(liq) if liq is not None else None,
        "volume_24h_usd": (p.get("volume") or {}).get("h24"),
        "age_hours": age_hours,
        "dex": p.get("dexId"), "chain": p.get("chainId"),
        # Contract safety facts are NOT in this payload: left missing so
        # the risk gate refuses until Erik supplies them. Never assumed.
        "sell_check_passed": None, "mint_authority_revoked": None,
        "freeze_authority_revoked": None, "lp_locked_or_burned": None,
        "source": "dexscreener-public",
    }


def fetch_pair(chain: str, pair_address: str, timeout: float = 10.0) -> dict:
    reject_secret_shaped(pair_address, "pair_address")
    if not chain.isalnum() or not pair_address.isalnum():
        raise InputError("chain and pair_address must be alphanumeric")
    url = f"{API}/{chain}/{pair_address}"
    req = urllib.request.Request(url, headers={"User-Agent": "dex-trading-agent"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # fail closed, no partial data
        raise InputError(f"DexScreener fetch failed closed: {exc}")
    return parse_pair(payload)
