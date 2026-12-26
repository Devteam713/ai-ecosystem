# Desk Signal Agent core logic.

# Shared contract: stdlib only, JSON stdout, exit 0/2, no traceback,
# secret-shaped input refused without echo, missing data fails closed,
# paper_only True / signed False / sent False on every output.
from __future__ import annotations
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

SECRET_RE = re.compile(
    r"(sk_live_|sk_test_|ghp_|github_pat_|AKIA[0-9A-Z]{16}|xox[bap]-|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|api[_-]?key\s*[:=]\s*\S+|"
    r"password\s*[:=]\s*\S+|bearer\s+[A-Za-z0-9._-]{16,}|"
    r"seed\s*phrase\s*[:=]\s*\S+|mnemonic\s*[:=]\s*\S+|"
    r"private[_-]?key\s*[:=]\s*\S+)", re.I)


class InputError(ValueError):
    pass


def reject_secret_shaped(text, where="input"):
    if text and isinstance(text, str) and SECRET_RE.search(text):
        raise InputError("secret-shaped value in " + where +
                         " refused (not echoed); this agent takes "
                         "supplied desk data only, never credentials")


def scan_secrets(obj, where="input"):
    if isinstance(obj, str):
        reject_secret_shaped(obj, where)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            scan_secrets(str(k), where)
            scan_secrets(v, where)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            scan_secrets(v, where)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) \
        and math.isfinite(float(v))


def opt_num(d, key):
    v = d.get(key)
    if v is None:
        return None
    if not is_num(v):
        raise InputError(key + " must be a finite number")
    return float(v)


def opt_str(d, key):
    v = d.get(key)
    if v is None:
        return None
    if not isinstance(v, str) or not v.strip():
        raise InputError(key + " must be a non-empty string")
    return v.strip()


def envelope(agent, **kw):
    out = {"agent": agent, "department": "Trading Desk",
           "team": "Ten-Agent Trading Desk", "paper_only": True,
           "signed": False, "sent": False}
    out.update(kw)
    return out


def load_json(path):
    p = Path(path)
    if not p.is_file():
        raise InputError("input file not found: " + str(path))
    raw = p.read_text(encoding="utf-8")
    reject_secret_shaped(raw, "input file")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise InputError("input file is not valid JSON (line %d)" % e.lineno)
    if not isinstance(data, dict):
        raise InputError("input JSON must be an object")
    scan_secrets(data, "input file")
    return data


def parse_ts(value, key="timestamp"):
    if not isinstance(value, str):
        raise InputError(key + " must be an ISO-8601 string")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise InputError(key + " must be an ISO-8601 string")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


AGENT = "desk-signal-agent"
OVEREXTENDED_PCT = 50.0
DEFAULT_TTL_MINUTES = 30.0
DEFAULT_MIN_LIQUIDITY_USD = 25000.0


def evaluate_signal(c, ttl_minutes=DEFAULT_TTL_MINUTES,
                    min_liquidity_usd=DEFAULT_MIN_LIQUIDITY_USD):
    if not isinstance(c, dict):
        raise InputError("candidate must be a JSON object")
    scan_secrets(c, "candidate")
    if not is_num(ttl_minutes) or ttl_minutes <= 0:
        raise InputError("ttl_minutes must be positive")
    if not is_num(min_liquidity_usd) or min_liquidity_usd < 0:
        raise InputError("min_liquidity_usd cannot be negative")
    price = opt_num(c, "price")
    momentum = opt_num(c, "momentum_pct")
    window_move = None
    closes = c.get("closes")
    if closes is not None:
        if not isinstance(closes, list) or len(closes) < 2 or \
                any(not is_num(x) or x <= 0 for x in closes):
            raise InputError("closes must be a list of 2+ positive numbers")
        window_move = (closes[-1] / closes[0] - 1.0) * 100.0
        if momentum is None:
            momentum = window_move
        if price is None:
            price = float(closes[-1])
    volume_ratio = opt_num(c, "volume_ratio")
    if volume_ratio is None:
        vol, avg = opt_num(c, "volume"), opt_num(c, "avg_volume")
        if vol is not None and avg:
            volume_ratio = vol / avg
    liquidity = opt_num(c, "liquidity_usd")
    liq_trend = opt_num(c, "liquidity_trend_pct")
    spread = opt_num(c, "spread_pct")
    age = opt_num(c, "signal_age_minutes")
    if age is None and c.get("generated_at") and c.get("now"):
        age = (parse_ts(c["now"], "now")
               - parse_ts(c["generated_at"], "generated_at")
               ).total_seconds() / 60.0
    if age is not None and age < 0:
        raise InputError("signal_age_minutes cannot be negative")
    if price is not None and price <= 0:
        raise InputError("price must be positive")

    missing = [k for k, v in (("price", price), ("momentum_pct", momentum),
                              ("volume_ratio", volume_ratio),
                              ("liquidity_usd", liquidity),
                              ("liquidity_trend_pct", liq_trend),
                              ("signal_age_minutes", age)) if v is None]
    base = envelope(AGENT, ok=True, symbol=opt_str(c, "symbol"),
                    requires_risk_veto=True, ttl_minutes=ttl_minutes,
                    signal_age_minutes=age,
                    expires_in_minutes=(round(ttl_minutes - age, 3)
                                        if age is not None else None))
    if missing:
        return {**base, "verdict": "REFUSED_INSUFFICIENT_DATA",
                "score": None, "missing": missing,
                "note": "Missing data fails closed; no signal is guessed."}
    move = max(momentum, window_move) if window_move is not None \
        else momentum
    if move > OVEREXTENDED_PCT:
        return {**base, "verdict": "REFUSED_OVEREXTENDED", "score": None,
                "momentum_pct": round(momentum, 4),
                "window_move_pct": (round(window_move, 4)
                                    if window_move is not None else None),
                "note": "Move over +50%: overextended, refused outright "
                        "regardless of score. No chasing."}
    if age > ttl_minutes:
        return {**base, "verdict": "REFUSED_EXPIRED", "score": None,
                "note": "Signal age %.1f min exceeds %.1f min TTL; "
                        "stale signals are refused." % (age, ttl_minutes)}
    if liquidity < min_liquidity_usd:
        return {**base, "verdict": "REFUSED_ILLIQUID", "score": None,
                "liquidity_usd": liquidity,
                "min_liquidity_usd": min_liquidity_usd,
                "note": "Liquidity below the desk floor; refused."}
    if spread is not None and spread > 5.0:
        return {**base, "verdict": "REFUSED_WIDE_SPREAD", "score": None,
                "spread_pct": spread,
                "note": "Spread over 5%; refused."}
    warnings = []
    if spread is not None and spread > 2.0:
        warnings.append("spread %.2f%% is wide (>2%%)" % spread)
    if momentum > 35:
        warnings.append("momentum %.1f%% is hot; near the +50%% "
                        "overextension refusal" % momentum)
    mom_pts = 40.0 * clamp((momentum + 10.0) / 40.0, 0.0, 1.0)
    vol_pts = 30.0 * clamp((volume_ratio - 0.5) / 2.5, 0.0, 1.0)
    depth_pts = 15.0 * clamp(
        math.log10(max(liquidity, 1.0) / max(min_liquidity_usd, 1.0)) / 2.0,
        0.0, 1.0) if min_liquidity_usd > 0 else 15.0
    trend_pts = 15.0 * clamp((liq_trend + 10.0) / 30.0, 0.0, 1.0)
    score = round(mom_pts + vol_pts + depth_pts + trend_pts, 1)
    verdict = ("STRONG_PAPER_CANDIDATE" if score >= 70 else
               "WATCH" if score >= 50 else "NO_SIGNAL")
    return {**base, "verdict": verdict, "score": score,
            "components": {"momentum_pts_of_40": round(mom_pts, 1),
                           "volume_pts_of_30": round(vol_pts, 1),
                           "liquidity_depth_pts_of_15": round(depth_pts, 1),
                           "liquidity_trend_pts_of_15": round(trend_pts, 1)},
            "momentum_pct": round(momentum, 4),
            "volume_ratio": round(volume_ratio, 4),
            "liquidity_usd": liquidity,
            "liquidity_trend_pct": liq_trend,
            "warnings": warnings,
            "note": "Paper candidate only. desk-risk-agent holds the "
                    "absolute veto; Erik decides any real trade."}
