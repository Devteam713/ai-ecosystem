# Desk Exit Agent core logic.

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


AGENT = "desk-exit-agent"
TAKE_PROFIT_PCT = 40.0
TRAILING_DRAWDOWN_PCT = 35.0
STOP_LOSS_PCT = -20.0
MAX_HOLD_HOURS = 72.0


def scale_out_plan(entry_price, qty, side="long"):
    if not is_num(entry_price) or entry_price <= 0:
        raise InputError("entry_price must be a positive number")
    if not is_num(qty) or qty <= 0:
        raise InputError("qty must be a positive number")
    if side not in ("long", "short"):
        raise InputError("side must be long or short")
    s = 1 if side == "long" else -1
    tp = entry_price * (1 + s * TAKE_PROFIT_PCT / 100.0)
    stop = entry_price * (1 + s * STOP_LOSS_PCT / 100.0)
    return envelope(AGENT, ok=True, side=side, entry_price=entry_price,
        qty=qty, tranches=[
            {"tranche": 1, "fraction_of_position": 0.5, "qty": qty * 0.5,
             "trigger": "take_profit_+40pct", "trigger_price": round(tp, 8)},
            {"tranche": 2, "fraction_of_position": 0.5, "qty": qty * 0.5,
             "trigger": "trailing_35pct_from_peak_or_72h_max_hold",
             "trigger_price": None,
             "note": "after tranche 1, stop on the remainder moves to "
                     "entry (breakeven); trailing exit at 35% drawdown "
                     "from peak; hard exit at 72h regardless"}],
        hard_stop_price=round(stop, 8), stop_loss_pct=STOP_LOSS_PCT,
        max_hold_hours=MAX_HOLD_HOURS,
        note="Paper plan only; no order is placed, signed, or sent.")


def evaluate_exit(p):
    if not isinstance(p, dict):
        raise InputError("position must be a JSON object")
    scan_secrets(p, "position")
    side = (opt_str(p, "side") or "long").lower()
    if side not in ("long", "short"):
        raise InputError("side must be long or short")
    entry = opt_num(p, "entry_price")
    current = opt_num(p, "current_price")
    peak = opt_num(p, "peak_price")
    qty = opt_num(p, "qty")
    held = opt_num(p, "held_hours")
    if held is None and p.get("entry_time") and p.get("now"):
        held = (parse_ts(p["now"], "now")
                - parse_ts(p["entry_time"], "entry_time")
                ).total_seconds() / 3600.0
    missing = [k for k, v in (("entry_price", entry),
                              ("current_price", current), ("qty", qty),
                              ("held_hours", held)) if v is None]
    if entry is not None and entry <= 0:
        raise InputError("entry_price must be positive")
    if current is not None and current <= 0:
        raise InputError("current_price must be positive")
    if qty is not None and qty <= 0:
        raise InputError("qty must be positive")
    if held is not None and held < 0:
        raise InputError("held_hours cannot be negative")
    if missing:
        return envelope(AGENT, ok=True,
            verdict="UNAVAILABLE_FAIL_CLOSED", action="none",
            symbol=opt_str(p, "symbol"), missing=missing,
            note="Missing data fails closed: no hold/exit verdict is "
                 "issued on incomplete position data.")
    s = 1 if side == "long" else -1
    pnl_pct = s * (current / entry - 1.0) * 100.0
    pnl_usd = s * (current - entry) * qty
    triggered, unavailable = [], []
    if pnl_pct <= STOP_LOSS_PCT:
        triggered.append("EXIT_STOP_LOSS")
    drawdown = peak_pnl = None
    if peak is None:
        unavailable.append("trailing_stop (peak_price missing)")
    else:
        if peak <= 0:
            raise InputError("peak_price must be positive")
        if (side == "long" and peak < current) or \
                (side == "short" and peak > current):
            raise InputError("peak_price must be the favorable extreme "
                             "since entry (long: >= current; "
                             "short: <= current)")
        peak_pnl = s * (peak / entry - 1.0) * 100.0
        drawdown = (1.0 - current / peak) * 100.0 if side == "long" \
            else (current / peak - 1.0) * 100.0
        if peak_pnl > 0 and drawdown >= TRAILING_DRAWDOWN_PCT:
            triggered.append("EXIT_TRAILING_STOP")
    if held >= MAX_HOLD_HOURS:
        triggered.append("EXIT_MAX_HOLD")
    if pnl_pct >= TAKE_PROFIT_PCT:
        triggered.append("EXIT_TAKE_PROFIT")
    precedence = ["EXIT_STOP_LOSS", "EXIT_TRAILING_STOP", "EXIT_MAX_HOLD",
                  "EXIT_TAKE_PROFIT"]
    primary = next((x for x in precedence if x in triggered), None)
    if primary:
        verdict, action = primary, "exit_paper_position"
    elif unavailable:
        verdict, action = "INCOMPLETE_FAIL_CLOSED", "none_until_peak_supplied"
    else:
        verdict, action = "HOLD_PAPER", "hold"
    tp_price = entry * (1 + s * TAKE_PROFIT_PCT / 100.0)
    stop_price = entry * (1 + s * STOP_LOSS_PCT / 100.0)
    trail_price = None
    if peak is not None:
        trail_price = peak * (1 - TRAILING_DRAWDOWN_PCT / 100.0) \
            if side == "long" else peak * (1 + TRAILING_DRAWDOWN_PCT / 100.0)
    return envelope(AGENT, ok=True, verdict=verdict, action=action,
        symbol=opt_str(p, "symbol"), side=side,
        entry_price=entry, current_price=current, peak_price=peak,
        qty=qty, held_hours=round(held, 4),
        pnl_pct=round(pnl_pct, 4), pnl_usd=round(pnl_usd, 2),
        peak_pnl_pct=round(peak_pnl, 4) if peak_pnl is not None else None,
        drawdown_from_peak_pct=(round(drawdown, 4)
                                if drawdown is not None else None),
        triggered_rules=triggered, unavailable_checks=unavailable,
        trigger_prices={"take_profit_+40pct": round(tp_price, 8),
                        "stop_loss_-20pct": round(stop_price, 8),
                        "trailing_35pct_from_peak":
                            round(trail_price, 8) if trail_price else None},
        hours_to_max_hold=round(max(0.0, MAX_HOLD_HOURS - held), 4),
        scale_out_plan=scale_out_plan(entry, qty, side)["tranches"],
        note="Paper verdict only; no order is placed, signed, or sent.")
