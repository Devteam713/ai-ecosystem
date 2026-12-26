# Desk Journal Agent core logic.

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


AGENT = "desk-journal-agent"
GENESIS = "0" * 64
ENTRY_TYPES = ("verdict", "trade_open", "trade_close", "note")


def entry_hash(entry):
    body = {k: v for k, v in entry.items() if k != "hash"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"),
                           default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def make_entry(prev_entry, fields):
    if not isinstance(fields, dict):
        raise InputError("entry fields must be an object")
    scan_secrets(fields, "journal entry")
    etype = opt_str(fields, "type")
    if etype not in ENTRY_TYPES:
        raise InputError("type must be one of " + ", ".join(ENTRY_TYPES))
    symbol = opt_str(fields, "symbol")
    if etype != "note" and symbol is None:
        raise InputError("symbol is required for " + etype + " entries")
    verdict = opt_str(fields, "verdict")
    if etype == "verdict" and verdict is None:
        raise InputError("verdict is required for verdict entries")
    pnl = opt_num(fields, "pnl_usd")
    if etype == "trade_close" and pnl is None:
        raise InputError("pnl_usd is required for trade_close entries")
    ts = fields.get("timestamp")
    if ts is None:
        ts = datetime.now(timezone.utc).isoformat()
    else:
        parse_ts(ts)
    data = fields.get("data") or {}
    if not isinstance(data, dict):
        raise InputError("data must be an object")
    entry = {"seq": (prev_entry["seq"] + 1) if prev_entry else 1,
             "timestamp": ts, "type": etype, "symbol": symbol,
             "agent": opt_str(fields, "agent"), "verdict": verdict,
             "reason": opt_str(fields, "reason"), "pnl_usd": pnl,
             "data": data,
             "prev_hash": prev_entry["hash"] if prev_entry else GENESIS}
    entry["hash"] = entry_hash(entry)
    return entry


def verify_entries(entries):
    prev_hash, problems = GENESIS, []
    for i, e in enumerate(entries, start=1):
        if not isinstance(e, dict):
            problems.append({"seq": i, "problem": "entry is not an object"})
            break
        if e.get("seq") != i:
            problems.append({"seq": i, "problem":
                             "seq discontinuity: expected %d" % i})
            break
        if e.get("prev_hash") != prev_hash:
            problems.append({"seq": i, "problem":
                             "prev_hash does not match previous entry"})
            break
        if e.get("hash") != entry_hash(e):
            problems.append({"seq": i, "problem":
                             "hash mismatch: entry content was altered"})
            break
        prev_hash = e["hash"]
    valid = not problems
    return envelope(AGENT, ok=True, valid=valid, entries=len(entries),
                    head_hash=prev_hash if entries else GENESIS,
                    first_bad_seq=problems[0]["seq"] if problems else None,
                    problems=problems,
                    note="Hash chain verified." if valid else
                    "TAMPER DETECTED: chain invalid at seq %s; accounting "
                    "refused." % problems[0]["seq"])


def load_entries(path):
    p = Path(path)
    if not p.is_file():
        raise InputError("journal file not found: " + str(path))
    entries = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        reject_secret_shaped(line, "journal file")
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            raise InputError("journal line %d is not valid JSON" % n)
    return entries


def append_entry(path, fields):
    p = Path(path)
    entries = load_entries(path) if p.is_file() else []
    if entries:
        check = verify_entries(entries)
        if not check["valid"]:
            raise InputError("refusing to append: existing journal chain "
                             "is invalid at seq %s (fail closed)"
                             % check["first_bad_seq"])
    entry = make_entry(entries[-1] if entries else None, fields)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return envelope(AGENT, ok=True, appended=entry,
                    journal_entries=len(entries) + 1,
                    note="Paper journal entry appended; nothing signed "
                         "or sent.")


def pnl_report(entries):
    check = verify_entries(entries)
    if not check["valid"]:
        return envelope(AGENT, ok=True, valid=False,
                        accounting_refused=True,
                        first_bad_seq=check["first_bad_seq"],
                        note="P&L accounting refused on a tampered chain "
                             "(fail closed); no numbers reported.")
    closed = [e for e in entries if e.get("type") == "trade_close"]
    pnls = [float(e["pnl_usd"]) for e in closed]
    wins = [x for x in pnls if x > 0]
    losses = [x for x in pnls if x < 0]
    gross_profit, gross_loss = sum(wins), sum(losses)
    by_symbol, by_agent, verdicts = {}, {}, {}
    for e in closed:
        by_symbol[e.get("symbol")] = round(
            by_symbol.get(e.get("symbol"), 0.0) + float(e["pnl_usd"]), 2)
        key = e.get("agent") or "unattributed"
        by_agent[key] = round(by_agent.get(key, 0.0)
                              + float(e["pnl_usd"]), 2)
    for e in entries:
        if e.get("type") == "verdict":
            verdicts[e.get("verdict")] = verdicts.get(e.get("verdict"), 0) + 1
    return envelope(AGENT, ok=True, valid=True, accounting_refused=False,
        journal_entries=len(entries), closed_trades=len(closed),
        total_pnl_usd=round(sum(pnls), 2), wins=len(wins),
        losses=len(losses), breakeven=len(pnls) - len(wins) - len(losses),
        win_rate=round(len(wins) / len(closed), 4) if closed else None,
        gross_profit_usd=round(gross_profit, 2),
        gross_loss_usd=round(gross_loss, 2),
        profit_factor=(round(gross_profit / abs(gross_loss), 4)
                       if gross_loss else None),
        avg_win_usd=round(gross_profit / len(wins), 2) if wins else None,
        avg_loss_usd=round(gross_loss / len(losses), 2) if losses else None,
        pnl_by_symbol=by_symbol, pnl_by_agent=by_agent,
        verdict_counts=verdicts,
        note="Paper P&L accounting over a verified hash chain.")


def demo_chain():
    fields = [
        {"type": "verdict", "symbol": "SYNTH", "agent": "desk-risk-agent",
         "verdict": "VETO", "reason": "synthetic: risk over 1% cap",
         "timestamp": "2026-12-25T20:00:00+00:00"},
        {"type": "verdict", "symbol": "SYNTH", "agent": "desk-risk-agent",
         "verdict": "APPROVE_PAPER", "reason": "synthetic: within caps",
         "timestamp": "2026-12-25T20:01:00+00:00"},
        {"type": "trade_close", "symbol": "SYNTH",
         "agent": "desk-exit-agent", "pnl_usd": 42.50,
         "reason": "synthetic take-profit",
         "timestamp": "2026-12-25T20:02:00+00:00"},
        {"type": "trade_close", "symbol": "SYNTH2",
         "agent": "desk-exit-agent", "pnl_usd": -20.00,
         "reason": "synthetic stop-loss",
         "timestamp": "2026-12-25T20:03:00+00:00"}]
    entries, prev = [], None
    for f in fields:
        prev = make_entry(prev, f)
        entries.append(prev)
    return envelope(AGENT, ok=True, data_label="synthetic_sample",
                    entries=entries, verification=verify_entries(entries),
                    pnl=pnl_report(entries),
                    note="SYNTHETIC in-memory demo chain; nothing written, "
                         "signed, or sent.")
