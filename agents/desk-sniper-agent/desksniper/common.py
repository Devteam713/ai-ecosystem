"""Shared guards: secret refusal, input validation, paper-only envelope.

Standard library only. No network, no wallet, no signing, no sending:
every output of this agent is a paper verdict/quote for Erik's desk.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

AGENT = "desk-sniper-agent"
MAX_FILE_BYTES = 5_000_000

SECRET_RE = re.compile(
    r"(sk_live_|sk_test_|sk-[A-Za-z0-9]{20,}|ghp_|github_pat_|"
    r"AKIA[0-9A-Z]{16}|xox[bap]-|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"api[_-]?key\s*[:=]\s*\S+|password\s*[:=]\s*\S+|"
    r"private[_-]?key\s*[:=]\s*\S+|seed[_ ]?phrase\s*[:=]|"
    r"mnemonic\s*[:=]|bearer\s+[A-Za-z0-9._-]{16,}|"
    r"\[\s*(?:\d{1,3}\s*,\s*){60,}\d{1,3}\s*\])", re.I)


class InputError(ValueError):
    """Bad user input; CLI maps this to exit 2 without a traceback."""


def reject_secret_shaped(text, where="input"):
    if isinstance(text, str) and text and SECRET_RE.search(text):
        raise InputError(
            f"secret-shaped value in {where} refused (not echoed); "
            "this agent takes supplied market data only, never credentials, "
            "keys, or seed phrases")


def scan_for_secrets(obj, where="input"):
    if isinstance(obj, str):
        reject_secret_shaped(obj, where)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            reject_secret_shaped(str(k), where)
            scan_for_secrets(v, where)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            scan_for_secrets(v, where)


def load_json_file(path):
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as e:
        raise InputError(f"cannot read input file: {e.strerror or e}")
    if len(raw) > MAX_FILE_BYTES:
        raise InputError("input file too large (5 MB cap)")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("input file is not UTF-8 text")
    reject_secret_shaped(text, "input file")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"invalid JSON in input file: {e.msg} "
                         f"(line {e.lineno} col {e.colno})")
    scan_for_secrets(data, "input file")
    return data


def data_source(data):
    if isinstance(data, dict) and data.get("_synthetic") is True:
        return "synthetic_sample"
    return "supplied"


def envelope(result, source="supplied"):
    """Every output is paper-only: nothing signed, nothing sent."""
    out = dict(result)
    out["agent"] = AGENT
    out["department"] = "Trading Desk"
    out["team"] = "Ten-Agent Trading Desk"
    out["data_source"] = source
    out["paper_only"] = True
    out["signed"] = False
    out["sent"] = False
    out.setdefault("note", "Paper-first desk verdict over supplied data. "
                           "No order placed, nothing signed or sent; any "
                           "real trade is Erik's own manual decision.")
    return out


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) \
        and math.isfinite(v)


def opt_num(obj, field, where="input"):
    """Optional numeric field: None if absent/null, InputError if bad."""
    v = obj.get(field)
    if v is None:
        return None
    if not is_number(v):
        raise InputError(f"{where}.{field} must be a finite number")
    return float(v)


def req_num(obj, field, where="input"):
    v = opt_num(obj, field, where)
    if v is None:
        raise InputError(f"{where}.{field} is required (missing = refused, "
                         "never invented)")
    return v


def opt_str(obj, field, where="input"):
    v = obj.get(field)
    if v is None:
        return None
    if not isinstance(v, str):
        raise InputError(f"{where}.{field} must be a string")
    return v


def round2(v):
    return None if v is None else round(float(v), 2)


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))
