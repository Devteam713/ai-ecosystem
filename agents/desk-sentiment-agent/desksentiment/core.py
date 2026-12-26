# Desk Sentiment Agent core logic.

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


AGENT = "desk-sentiment-agent"
CORE_FIELDS = ("mentions", "mentions_baseline", "unique_authors",
               "bot_share_pct")


def evaluate_sentiment(m):
    if not isinstance(m, dict):
        raise InputError("metrics must be a JSON object")
    scan_secrets(m, "metrics")
    vals = {}
    for k in CORE_FIELDS + ("total_posts", "repeated_text_share_pct",
                            "new_account_share_pct", "top_author_share_pct",
                            "positive", "negative", "neutral"):
        vals[k] = opt_num(m, k)
        if vals[k] is not None and vals[k] < 0:
            raise InputError(k + " cannot be negative")
    for k in ("bot_share_pct", "repeated_text_share_pct",
              "new_account_share_pct", "top_author_share_pct"):
        if vals[k] is not None and vals[k] > 100:
            raise InputError(k + " must be <= 100")
    missing = [k for k in CORE_FIELDS if vals[k] is None]
    unavailable = [k for k in ("repeated_text_share_pct",
                               "new_account_share_pct",
                               "top_author_share_pct", "positive/negative")
                   if (vals.get(k) is None if "/" not in k else
                       vals["positive"] is None or vals["negative"] is None)]
    base = envelope(AGENT, ok=True, symbol=opt_str(m, "symbol"),
                    external_action="none", posted=False, promoted=False,
                    unavailable_checks=unavailable)
    if missing:
        return {**base, "verdict": "INSUFFICIENT_DATA", "missing": missing,
                "organic_score": None, "hype_score": None, "flags": [],
                "note": "Missing core metrics fail closed. Analysis "
                        "only: nothing is posted or promoted."}
    if vals["mentions_baseline"] <= 0:
        raise InputError("mentions_baseline must be positive")
    total = vals["total_posts"] or vals["mentions"]
    if total <= 0:
        raise InputError("mentions/total_posts must be positive")
    if vals["unique_authors"] > total:
        raise InputError("unique_authors cannot exceed total posts")
    spike = vals["mentions"] / vals["mentions_baseline"]
    unique_ratio = vals["unique_authors"] / total
    flags = []

    def flag(code, severity, detail):
        flags.append({"flag": code, "severity": severity,
                      "detail": detail})

    bot = vals["bot_share_pct"]
    if bot >= 30:
        flag("bot_share_high", "high", "bot share %.1f%% >= 30%%" % bot)
    elif bot >= 15:
        flag("bot_share_elevated", "elevated",
             "bot share %.1f%% >= 15%%" % bot)
    if unique_ratio < 0.30:
        flag("low_unique_author_ratio", "high",
             "unique authors are %.0f%% of posts (<30%%)"
             % (unique_ratio * 100))
    rep = vals["repeated_text_share_pct"]
    if rep is not None and rep >= 25:
        flag("wash_repeated_text", "high",
             "repeated-text share %.1f%% >= 25%%" % rep)
    new = vals["new_account_share_pct"]
    if new is not None and new >= 40:
        flag("new_account_flood", "elevated",
             "new-account share %.1f%% >= 40%%" % new)
    top = vals["top_author_share_pct"]
    if top is not None and top >= 50:
        flag("author_concentration", "high",
             "top authors produce %.1f%% of posts >= 50%%" % top)
    if spike >= 5 and unique_ratio < 0.40:
        flag("coordinated_burst", "high",
             "mentions %.1fx baseline with only %.0f%% unique authors"
             % (spike, unique_ratio * 100))
    polarity = pos_share = None
    if vals["positive"] is not None and vals["negative"] is not None:
        polar = vals["positive"] + vals["negative"]
        if polar > 0:
            pos_share = vals["positive"] / polar
            polarity = round((vals["positive"] - vals["negative"])
                             / polar, 4)
            if pos_share >= 0.90 and polar >= 50:
                flag("one_sided_skew", "elevated",
                     "%.0f%% of polar posts are positive" % (pos_share * 100))

    score = 100.0
    score -= min(40.0, bot * 0.8)
    if rep is not None:
        score -= min(20.0, rep * 0.5)
    if new is not None:
        score -= min(20.0, new * 0.4)
    if top is not None:
        score -= clamp((top - 20.0) * 0.4, 0.0, 20.0)
    score -= clamp((0.60 - unique_ratio) * 40.0, 0.0, 20.0)
    if spike >= 5 and unique_ratio < 0.40:
        score -= 15.0
    if pos_share is not None and pos_share >= 0.90:
        score -= 8.0
    organic = round(clamp(score, 0.0, 100.0), 1)
    high = sum(1 for f in flags if f["severity"] == "high")
    if organic < 35 or high >= 2:
        verdict = "MANIPULATED_LIKELY"
    elif organic < 55:
        verdict = "HYPE_DRIVEN"
    elif organic < 75:
        verdict = "MIXED"
    else:
        verdict = "ORGANIC"
    return {**base, "verdict": verdict, "organic_score": organic,
            "hype_score": round(100.0 - organic, 1),
            "mention_spike_x_baseline": round(spike, 3),
            "unique_author_ratio": round(unique_ratio, 4),
            "polarity": polarity, "flags": flags,
            "note": "Heuristic indicators over supplied metrics, not "
                    "proof of manipulation and not a trade signal. "
                    "Analysis only: nothing posted or promoted."}
