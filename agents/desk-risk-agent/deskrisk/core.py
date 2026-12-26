# Desk Risk Agent core logic.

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


AGENT = "desk-risk-agent"
PER_TRADE_RISK_CAP_PCT = 1.0
SINGLE_POSITION_CAP_PCT = 5.0
TOTAL_EXPOSURE_CAP_PCT = 15.0
SECTOR_CAP_PCT = 10.0
DAILY_LOSS_LOCKOUT_PCT = -2.0
MAX_OPEN_POSITIONS = 3
CORRELATION_VETO = 0.70
CORRELATION_WARN = 0.50


def limits():
    return envelope(AGENT, ok=True, caps={
        "per_trade_risk_cap_pct_of_bankroll": PER_TRADE_RISK_CAP_PCT,
        "single_position_cap_pct_of_bankroll": SINGLE_POSITION_CAP_PCT,
        "total_exposure_cap_pct_of_bankroll": TOTAL_EXPOSURE_CAP_PCT,
        "sector_cap_pct_of_bankroll": SECTOR_CAP_PCT,
        "daily_loss_lockout_pct": DAILY_LOSS_LOCKOUT_PCT,
        "max_open_positions": MAX_OPEN_POSITIONS,
        "correlation_veto_at_or_above": CORRELATION_VETO,
        "override_allowed": False})


def evaluate_risk(p):
    if not isinstance(p, dict):
        raise InputError("proposal must be a JSON object")
    scan_secrets(p, "proposal")
    checks, reasons, warnings, missing = [], [], [], []

    def check(name, status, detail, actual=None, limit=None):
        checks.append({"check": name, "status": status, "detail": detail,
                       "actual": actual, "limit": limit})
        if status == "fail":
            reasons.append(name + ": " + detail)
        elif status == "unavailable":
            missing.append(name)
            reasons.append(name + ": unavailable (" + detail +
                           ") - fail closed")

    bankroll = opt_num(p, "bankroll")
    symbol = opt_str(p, "symbol")
    sector = opt_str(p, "sector")
    notional = opt_num(p, "proposed_notional")
    stop_pct = opt_num(p, "stop_loss_pct")
    daily_pct = opt_num(p, "daily_pnl_pct")
    if daily_pct is None and opt_num(p, "daily_pnl_usd") is not None \
            and bankroll:
        daily_pct = opt_num(p, "daily_pnl_usd") / bankroll * 100.0
    corr = opt_num(p, "correlation_to_portfolio")
    existing = p.get("existing_positions")
    if existing is not None:
        if not isinstance(existing, list) or \
                any(not isinstance(x, dict) for x in existing):
            raise InputError("existing_positions must be a list of objects")
        for x in existing:
            if opt_num(x, "notional") is None or opt_num(x, "notional") < 0:
                raise InputError("each existing position needs notional >= 0")
            opt_str(x, "symbol")
    if corr is not None and not -1.0 <= corr <= 1.0:
        raise InputError("correlation_to_portfolio must be between -1 and 1")
    if stop_pct is not None and not 0 < stop_pct <= 100:
        raise InputError("stop_loss_pct must be in (0, 100]")

    if bankroll is None or bankroll <= 0:
        check("bankroll", "unavailable", "bankroll missing or not positive")
        bankroll = None
    if symbol is None:
        check("symbol", "unavailable", "symbol missing")
    if notional is None or notional <= 0:
        check("proposed_notional", "unavailable",
              "proposed_notional missing or not positive")
        notional = None
    if stop_pct is None:
        check("stop_loss_pct", "unavailable",
              "stop_loss_pct missing; per-trade risk cannot be sized")
    if daily_pct is None:
        check("daily_pnl", "unavailable",
              "daily_pnl_pct (or daily_pnl_usd) missing; lockout unknown")
    if existing is None:
        check("existing_positions", "unavailable",
              "existing_positions missing; exposure unknown, not assumed 0")
        existing = []

    existing_total = sum(float(x["notional"]) for x in existing)
    same_symbol = sum(float(x["notional"]) for x in existing
                      if symbol and str(x.get("symbol", "")).upper()
                      == symbol.upper())
    is_new = same_symbol == 0
    same_sector = sum(float(x["notional"]) for x in existing
                      if sector and str(x.get("sector", "")).lower()
                      == sector.lower())

    if daily_pct is not None:
        if daily_pct <= DAILY_LOSS_LOCKOUT_PCT:
            check("daily_loss_lockout", "fail",
                  "daily P&L %.2f%% hit the -2%% lockout; no new trades"
                  % daily_pct, round(daily_pct, 4), DAILY_LOSS_LOCKOUT_PCT)
        else:
            check("daily_loss_lockout", "pass",
                  "daily P&L %.2f%% above -2%% lockout" % daily_pct,
                  round(daily_pct, 4), DAILY_LOSS_LOCKOUT_PCT)
    if p.get("existing_positions") is not None:
        if is_new and len(existing) >= MAX_OPEN_POSITIONS:
            check("max_positions", "fail",
                  "%d positions open; maximum is 3" % len(existing),
                  len(existing), MAX_OPEN_POSITIONS)
        else:
            check("max_positions", "pass",
                  "%d positions open (max 3)" % len(existing),
                  len(existing), MAX_OPEN_POSITIONS)

    risk_usd = max_notional = None
    if bankroll and notional and stop_pct:
        risk_usd = notional * stop_pct / 100.0
        cap = bankroll * PER_TRADE_RISK_CAP_PCT / 100.0
        check("per_trade_risk", "pass" if risk_usd <= cap else "fail",
              "risk $%.2f vs 1%% cap $%.2f" % (risk_usd, cap),
              round(risk_usd, 2), round(cap, 2))
    if bankroll and notional:
        single = same_symbol + notional
        cap = bankroll * SINGLE_POSITION_CAP_PCT / 100.0
        check("single_position_cap", "pass" if single <= cap else "fail",
              "position $%.2f vs 5%% cap $%.2f" % (single, cap),
              round(single, 2), round(cap, 2))
        total = existing_total + notional
        cap = bankroll * TOTAL_EXPOSURE_CAP_PCT / 100.0
        check("total_exposure_cap", "pass" if total <= cap else "fail",
              "exposure after $%.2f vs 15%% cap $%.2f" % (total, cap),
              round(total, 2), round(cap, 2))
    if existing and sector is None:
        check("sector_concentration", "unavailable",
              "sector missing while positions are open")
    elif bankroll and notional:
        sec_total = same_sector + notional
        cap = bankroll * SECTOR_CAP_PCT / 100.0
        check("sector_concentration", "pass" if sec_total <= cap else "fail",
              "sector exposure after $%.2f vs 10%% cap $%.2f"
              % (sec_total, cap), round(sec_total, 2), round(cap, 2))
    if existing and corr is None:
        check("correlation", "unavailable",
              "correlation_to_portfolio missing while positions are open")
    elif corr is not None:
        if corr >= CORRELATION_VETO:
            check("correlation", "fail",
                  "correlation %.2f >= 0.70 veto line" % corr,
                  corr, CORRELATION_VETO)
        else:
            check("correlation", "pass",
                  "correlation %.2f below 0.70 veto line" % corr,
                  corr, CORRELATION_VETO)
            if corr >= CORRELATION_WARN:
                warnings.append("correlation %.2f is elevated "
                                "(0.50-0.69); concentration risk" % corr)
    if bankroll and stop_pct:
        room = [bankroll * SINGLE_POSITION_CAP_PCT / 100.0 - same_symbol,
                bankroll * PER_TRADE_RISK_CAP_PCT / stop_pct,
                bankroll * TOTAL_EXPOSURE_CAP_PCT / 100.0 - existing_total,
                bankroll * SECTOR_CAP_PCT / 100.0 - same_sector]
        max_notional = round(max(0.0, min(room)), 2)

    veto = bool(reasons)
    return envelope(
        AGENT, ok=True, verdict="VETO" if veto else "APPROVE_PAPER",
        absolute_veto=True, override_allowed=False,
        symbol=symbol, veto_reasons=reasons, warnings=warnings,
        missing_or_unavailable=missing, checks=checks,
        risk_usd=round(risk_usd, 2) if risk_usd is not None else None,
        existing_exposure_usd=round(existing_total, 2),
        exposure_after_usd=(round(existing_total + notional, 2)
                            if notional else None),
        max_notional_fitting_caps_usd=max_notional,
        note="Approval is paper-only. A veto is absolute: no other desk "
             "agent may override it. Erik decides any real action.")
