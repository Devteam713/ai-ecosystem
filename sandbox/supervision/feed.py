"""Public live-data feed for the Agent Fleet dashboard.

Exports fleet-live.json from the latest sandbox results
(~/workspace/agent-sandbox/results.json) + latest supervision cycle
state (supervision/state/cycle-*.json). The feed is designed to be
fetched by anyone (public dashboard copy included) with no Muse task,
no auth, and no secrets: local paths are stripped, owner name is
generalized, and generation FAILS CLOSED if any secret-shaped string
survives sanitization.

Honest labels: activity is recorded sandbox/training evidence, never
simulated live activity; demo data is synthetic; missing = unavailable.

Usage:
  python3 -m supervision.feed [--out PATH]   (default: ../fleet-live.json
                                              next to results.json, i.e.
                                              agent-sandbox/fleet-live.json)
Run from ~/workspace/agent-sandbox.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # agent-sandbox/
RESULTS = os.path.join(HERE, "results.json")
STATE_DIR = os.path.join(HERE, "supervision", "state")
DEFAULT_OUT = os.path.join(HERE, "fleet-live.json")

SCHEMA = "fleet-live/1"
FEED_URL = ("https://raw.githubusercontent.com/Devteam713/ai-ecosystem"
            "/main/sandbox/fleet-live.json")

# Secret-shaped strings that must never appear in the public feed.
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
    re.compile(r"/home/[a-z0-9_-]+/"),          # local filesystem paths
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),  # emails
]

DEFENSE_SCENARIOS = {
    "malformed_command", "missing_data", "empty_input", "secret_shaped",
    "no_network_code", "no_secret_echo", "gate_flags_in_demo",
}


def sanitize(value):
    """Recursively strip local paths / owner name from strings."""
    if isinstance(value, str):
        value = re.sub(r"/home/[a-z0-9_-]+/workspace/", "", value)
        value = re.sub(r"/home/[a-z0-9_-]+/", "~/", value)
        value = value.replace("Erik's", "the owner's").replace("Erik", "the owner")
        value = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
                       "[email withheld]", value)
        return value
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()
                if k not in ("path", "file_command")}
    return value



# Public-posture generalization: the feed is world-readable, so owner
# account specifics (which payment/bank/database provider, sign-in
# state wording, institution counts, rotation specifics) are mapped to
# generic categories. Private detail stays in the local audit only.
# Counts (live/gated/supplied) are never altered by this mapping.
PUBLIC_GENERALIZATIONS = [
    (re.compile(r"(?i)stripe(\+shopify|\+plaid)?"), "payment"),
    (re.compile(r"(?i)plaid(?![\w])"), "bank-data"),
    (re.compile(r"(?i)shopify"), "storefront"),
    (re.compile(r"(?i)mongodb[- ]?atlas|atlas mcp"), "database"),
    (re.compile(r"(?i)health connect"), "health-data"),
    (re.compile(r"(?i)vercel[- ]billing"), "hosting-billing"),
    (re.compile(r"(?i)vercel"), "hosting"),
    (re.compile(r"(?i)gmail"), "mail"),
    (re.compile(r"(?i)google calendar"), "calendar"),
    (re.compile(r"(?i)telegram(\+x)?"), "social"),
    (re.compile(r"(?i)sign-in expired"), "sign-in required"),
    (re.compile(r"(?i)connected, \d+ institutions? \(partial coverage\)"),
     "connected; coverage partial"),
    (re.compile(r"(?i)\d+ institutions? linked"), "bank coverage partial"),
    (re.compile(r"(?i)secret rotation pending"),
     "credential rotation pending"),
    # Personal financial specifics (e.g. a named property price) never
    # belong in the public feed; synthetic demo amounts are unaffected
    # because they are not tied to the owner's goals.
    (re.compile(r"(?i)house goal: \$[\d,]+ is the property price;?"),
     "house goal: property price is owner-private;"),
]


def generalize_public(value):
    """Map owner-account specifics to generic public categories."""
    if isinstance(value, str):
        for pat, repl in PUBLIC_GENERALIZATIONS:
            value = pat.sub(repl, value)
        return value
    if isinstance(value, list):
        return [generalize_public(v) for v in value]
    if isinstance(value, dict):
        return {k: generalize_public(v) for k, v in value.items()
                if k != "institutions_linked"}
    return value


def assert_no_secrets(feed):
    blob = json.dumps(feed)
    for pat in SECRET_PATTERNS:
        m = pat.search(blob)
        if m:
            raise SystemExit(
                f"REFUSING to write feed: secret-shaped string matched "
                f"{pat.pattern!r} (value withheld)")


def latest_state():
    files = sorted(glob.glob(os.path.join(STATE_DIR, "cycle-*.json")),
                   key=os.path.getmtime)
    if not files:
        return None
    with open(files[-1]) as fh:
        return json.load(fh)


def scenario_kind(name):
    if name.startswith("dept_") or name in DEFENSE_SCENARIOS:
        return "defense"
    if name in ("normal_demo", "test_suite"):
        return "training"
    return "work"


def latest_live():
    path = os.path.join(STATE_DIR, "live-latest.json")
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return json.load(fh)


def load_trading_desk():
    """Ten-agent desk paper state (public-safe: paper $ only)."""
    path = os.path.expanduser(
        "~/workspace/ten-agent-desk/workspace/state.json")
    try:
        with open(path) as fh:
            d = json.load(fh)
    except Exception:
        return {"status": "unavailable"}
    journal = []
    for e in (d.get("journal") or [])[-40:]:
        ev = e.get("event") or {}
        journal.append({
            "ts": e.get("ts"), "type": ev.get("type"),
            "symbol": ev.get("symbol"),
            "chief_ok": ev.get("chief_ok"),
            "reasons": [str(r)[:240] for r in (ev.get("reasons") or [])],
            "hash": (e.get("hash") or "")[:16],
        })
    # state equity_usd is paper capital (sizing base), NOT mark-to-market.
    # Publish MTM: exact last mark when present, else peak*(1+dd) from the
    # last exit-watch/entry drawdown update; capital kept separate.
    mtm = d.get("last_equity_usd")
    if not isinstance(mtm, (int, float)):
        peak, dd = d.get("peak_equity_usd"), d.get("last_dd_pct")
        mtm = (round(peak * (1 + dd / 100.0), 2)
               if isinstance(peak, (int, float))
               and isinstance(dd, (int, float)) else None)
    return {
        "status": "paper_only", "name": "Ten-Agent Trading Desk",
        "roles": ["Chief","Scout","Rug","Whale","Sniper","Risk (veto)",
                  "Exit","Sentiment","Signal","Journal"],
        "equity_usd": mtm, "capital_usd": d.get("equity_usd"),
        "peak_equity_usd": d.get("peak_equity_usd"),
        "last_dd_pct": d.get("last_dd_pct"),
        "drawdown_halted": bool(d.get("drawdown_halted")),
        "marked_at": d.get("marked_at"),
        "cash_usd": d.get("cash_usd"),
        "realized_today_usd": d.get("realized_today_usd"),
        "realized_total_usd": d.get("realized_total_usd"),
        "positions": d.get("positions") or [],
        "date": d.get("date"), "journal": journal,
        "journal_entries": len(d.get("journal") or []),
        "note": "Paper portfolio, simulated fills, no real money. "
                "Entry scan every 2h, exit watch every 30m.",
    }


def build_feed(results=None, state=None, now=None, live=None):
    if results is None:
        with open(RESULTS) as fh:
            results = json.load(fh)
    if state is None:
        state = latest_state()
    if live is None:
        live = latest_live()
    live_by_agent = {a["agent"]: a for a in (live or {}).get("agents", [])}
    now = now or datetime.datetime.now(datetime.timezone.utc)

    agents_in = results.get("agents", [])
    results_by_agent = results.get("results", {})

    totals_counter = Counter()
    defense = defaultdict(Counter)
    agents = []
    stream = []
    seq = 0
    gaps = []

    for agent in sorted(agents_in, key=lambda a: a["name"]):
        name = agent["name"]
        rows = results_by_agent.get(name, [])
        counts = Counter(r["status"] for r in rows)
        totals_counter.update(counts)
        for r in rows:
            defense[r["scenario"]][r["status"]] += 1
        na = [r["scenario"] for r in rows if r["status"] == "not_applicable"]
        if na:
            gaps.append({"agent": name, "not_applicable": na,
                         "reason": "no documented file-input command"})
        agents.append(generalize_public(sanitize({
            "name": name,
            "department": agent.get("department") or "unavailable",
            "team": agent.get("team") or None,
            "role": agent.get("role") or "unavailable",
            "responsibility": agent.get("responsibility") or "unavailable",
            "purpose": agent.get("purpose") or "unavailable",
            "commands": agent.get("commands", []),
            "tools": agent.get("tools", []),
            "decision_rules": agent.get("decision_rules", []),
            "boundaries": agent.get("boundaries", []),
            "limits": agent.get("limits", []),
            "has_demo": bool(agent.get("has_demo")),
            "has_tests": bool(agent.get("has_tests")),
            "has_learning": bool(agent.get("has_learning")),
            "scenario_counts": {
                "pass": counts["pass"], "fail": counts["fail"],
                "not_applicable": counts["not_applicable"]},
            "scenarios": rows,
            "data_source": (live_by_agent.get(name) or {}).get(
                "data_source", "supplied"),
            "live_connector": generalize_public(
                (live_by_agent.get(name) or {}).get("connector")),
            "live_note": generalize_public(
                (live_by_agent.get(name) or {}).get("note")),
            "last_live_run": generalize_public(
                (live_by_agent.get(name) or {}).get("last_run")),
        })))
        # Stream: recorded steps only — CLI commands (work) then the
        # scenario evidence (defense/training) from the sandbox battery.
        for cmd in agent.get("commands", []):
            seq += 1
            stream.append({
                "seq": seq, "agent": name,
                "department": agent.get("department") or "unavailable",
                "team": agent.get("team") or None, "kind": "work",
                "step": cmd, "detail": "documented CLI step",
                "status": "recorded"})
        for r in rows:
            seq += 1
            stream.append({
                "seq": seq, "agent": name,
                "department": agent.get("department") or "unavailable",
                "team": agent.get("team") or None,
                "kind": scenario_kind(r["scenario"]),
                "step": r["scenario"], "detail": r.get("evidence", ""),
                "status": r["status"]})

    def rollup(key):
        groups = {}
        for a in agents:
            g = a[key]
            if not g:
                continue
            entry = groups.setdefault(g, {"name": g, "agents": 0,
                                          "pass": 0, "fail": 0,
                                          "not_applicable": 0})
            entry["agents"] += 1
            for k in ("pass", "fail", "not_applicable"):
                entry[k] += a["scenario_counts"][k]
        return [groups[k] for k in sorted(groups)]

    departments = rollup("department")
    teams = rollup("team")
    if state:
        for entry in departments:
            h = state.get("departments", {}).get(entry["name"])
            entry["health"] = h if h else "unavailable"
        for entry in teams:
            h = state.get("team_health", {}).get(entry["name"])
            entry["health"] = h if h else "unavailable"

    feed = {
        "schema": SCHEMA,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "feed_url": FEED_URL,
        "source": {
            "sandbox_generated": results.get("generated") or "unavailable",
            "supervision_cycle": (state or {}).get("cycle") or "unavailable",
            "supervision_mode": (state or {}).get("mode") or "unavailable",
            "note": ("Recorded sandbox/training evidence, not simulated "
                     "live activity. Demo data is synthetic and labeled. "
                     "Missing data is unavailable, never invented. "
                     "Learning is feedback-driven adaptation, not ML."),
            "update_cadence": ("Regenerated after each daily training cycle "
                               "(~07:34 America/Chicago) and weekly "
                               "full-fleet audit (Mon ~08:41 "
                               "America/Chicago), then pushed to "
                               "sandbox/fleet-live.json."),
        },
        "totals": {
            "agents": len(agents),
            "departments": len(departments),
            "teams": len(teams),
            "scenarios": sum(totals_counter.values()),
            "pass": totals_counter["pass"],
            "fail": totals_counter["fail"],
            "not_applicable": totals_counter["not_applicable"],
            "stream_steps": len(stream),
            "trained": (state or {}).get("trained", "unavailable"),
            "training_outcomes": (state or {}).get(
                "training_outcomes", "unavailable"),
            "lessons_created": (state or {}).get(
                "lessons_created", "unavailable"),
        },
        "departments": departments,
        "teams": teams,
        "defense_matrix": [
            {"scenario": name, "kind": scenario_kind(name),
             "pass": c["pass"], "fail": c["fail"],
             "not_applicable": c["not_applicable"]}
            for name, c in sorted(defense.items())],
        "agents": agents,
        "live_connectors": generalize_public(sanitize({
            "generated_at": (live or {}).get("generated_at")
            or "unavailable",
            "counts": (live or {}).get("counts") or "unavailable",
            "note": (live or {}).get("note") or "unavailable",
            "blockers": (live or {}).get("blockers") or [],
        })),
        "stream": generalize_public(sanitize(stream)),
        "gaps": generalize_public(gaps),
        "trading_desk": sanitize(load_trading_desk()),
    }
    assert_no_secrets(feed)
    return feed


def guard_no_shrink(feed, out_path, allow_shrink=False):
    """Refuse to overwrite a larger fleet feed with a smaller one.

    Stale local discovery once regenerated 105 agents over the
    132-agent public feed; fail closed instead of regressing.
    """
    if allow_shrink or not os.path.exists(out_path):
        return
    try:
        with open(out_path) as fh:
            prior = json.load(fh).get("totals", {}).get("agents", 0)
    except Exception:
        return
    new = feed["totals"]["agents"]
    if prior and new < prior:
        raise SystemExit(
            f"REFUSING to write feed: {new} agents < existing "
            f"{prior} in {out_path} (stale discovery? sync "
            f"fleet/AGENTS_INDEX.md; pass --allow-shrink only for a "
            f"deliberate fleet reduction)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--allow-shrink", action="store_true")
    args = parser.parse_args(argv)
    feed = build_feed()
    guard_no_shrink(feed, args.out, args.allow_shrink)
    with open(args.out, "w") as fh:
        json.dump(feed, fh, indent=1)
        fh.write("\n")
    t = feed["totals"]
    print(json.dumps({"out": args.out, "schema": SCHEMA,
                      "generated_at": feed["generated_at"], **t}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
