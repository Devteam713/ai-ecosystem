"""Unified advisor core: Firefly CFO analysis + manual assets/debts +
goals + alerts + Rekit paper status (read-only)."""
from __future__ import annotations
import json, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firefly-agent"))
from firefly import analysis as ff          # noqa: E402
from firefly.plaid_data import fetch_snapshot, default_runner  # noqa: E402
from firefly.report import render_brief as firefly_brief       # noqa: E402
from .planners import goal_progress, debt_plan                 # noqa: E402

STALE_DAYS = 90

def manual_assets_summary(assets, today=None) -> dict:
    today = today or date.today()
    rows, total = [], 0.0
    for a in assets:
        age = (today - date.fromisoformat(a["valued_on"])).days
        rows.append({**a, "age_days": age, "stale": age > STALE_DAYS})
        total += float(a["value"])
    return {"total": round(total, 2), "rows": rows,
            "stale": [r["name"] for r in rows if r["stale"]]}

def unified_net_worth(snap, profile, today=None) -> dict:
    nw = ff.net_worth(snap)
    manual = manual_assets_summary(profile.get("manual_assets", []), today)
    manual_debt = round(sum(float(d["balance"]) for d in profile.get("manual_debts", [])), 2)
    return {"plaid_net_worth": round(nw["net_worth"], 2), "cash": round(nw["cash"], 2),
            "invested": round(nw["invested"], 2), "plaid_debt": round(nw["debt"], 2),
            "manual_assets": manual, "manual_debt": manual_debt,
            "net_worth": round(nw["net_worth"] + manual["total"] - manual_debt, 2),
            "partial": nw["partial"], "unknown_balance": nw["unknown_balance"]}

def all_debts(snap, profile) -> list[dict]:
    debts = []
    for d in profile.get("manual_debts", []):
        debts.append({**d, "source": "manual"})
    liab = snap.liabilities or {}
    for kind in ("credit", "student", "mortgage"):
        for item in liab.get(kind, []) or []:
            bal = item.get("last_statement_balance") or item.get("outstanding_balance")                 or item.get("principal_balance")
            if isinstance(bal, (int, float)) and bal > 0:
                debts.append({"name": f"Plaid {kind} liability", "balance": float(bal),
                              "apr": None, "minimum": item.get("minimum_payment_amount"),
                              "due_day": None, "source": "plaid"})
    return debts

def alerts(snap, profile, a: dict, unw: dict, today=None) -> list[dict]:
    today = today or date.today()
    out = []
    def add(sev, msg): out.append({"severity": sev, "message": msg})
    rw = a.get("runway", {})
    if rw.get("months") is not None and rw["months"] < 3:
        add("high", f"Cash runway {rw['months']} months (<3) at current burn.")
    for d in a.get("due_soon", []):
        add("medium", f"Due soon: {d.get('name','payment')} {d.get('due_date','')} "
                      f"minimum {d.get('minimum')}")
    for name in unw["manual_assets"]["stale"]:
        add("low", f"Stale valuation (> {STALE_DAYS}d): {name} — revalue.")
    for tx in snap.transactions:
        amt = tx.get("amount")
        if isinstance(amt, (int, float)) and amt >= 500:
            add("medium", f"Large outflow ${amt:,.2f} on {tx.get('date')} "
                          f"({tx.get('merchant_name') or tx.get('name') or 'unknown'}).")
    for g in profile.get("goals", []):
        gp = goal_progress(g, unw["net_worth"], unw["cash"], today)
        if gp["status"] == "needs-target":
            add("medium", f"Goal '{g['name']}' has no target amount set.")
        elif gp["status"] == "behind":
            add("high", f"Goal '{g['name']}' behind: ${gp['remaining']:,.2f} left, "
                        f"date {gp['target_date']}.")
    for d in all_debts(snap, profile):
        if (d.get("apr") or 0) >= 20:
            add("high", f"High-APR debt: {d['name']} at {d['apr']}% APR.")
    if unw["partial"]:
        add("low", "Partial coverage: totals cover linked accounts only.")
    return out

def rekit_paper_status(root=None) -> dict:
    """Read-only peek at Rekit paper state files. Never trades, never
    touches live gates/keys. Absence is reported, not invented."""
    root = Path(root or Path(__file__).resolve().parents[1])
    candidates = list(root.glob("*paper*state*.json")) + \
        list((root / "rekit-app" / "paper").glob("*.json")) if (root / "rekit-app").exists() else []
    found = []
    for p in candidates[:5]:
        try:
            data = json.loads(p.read_text())
            found.append({"file": p.name,
                          "keys": sorted(data)[:10] if isinstance(data, dict) else type(data).__name__})
        except Exception:
            found.append({"file": p.name, "keys": "unreadable"})
    return {"mode": "paper/human-gate (unchanged)", "state_files": found,
            "note": "Read-only status only; advisor tools cannot place trades. "
                    "Live trading stays refused without Erik's explicit enable."}

def unified_brief(snap, profile, today=None) -> str:
    today = today or date.today()
    a = ff.analyze(snap)
    unw = unified_net_worth(snap, profile, today)
    debts = all_debts(snap, profile)
    plan = debt_plan(debts) if debts else None
    lines = [firefly_brief(snap, a), "", "## Rekit Advisor — goals, assets, debts, alerts", "",
             f"**Unified net worth: ${unw['net_worth']:,.2f}** = Plaid ${unw['plaid_net_worth']:,.2f} "
             f"+ manual assets ${unw['manual_assets']['total']:,.2f} "
             f"− manual debt ${unw['manual_debt']:,.2f}"
             + (" (PARTIAL coverage)" if unw["partial"] else ""), ""]
    if unw["manual_assets"]["rows"]:
        lines.append("### Manual assets (user-valued)")
        for r in unw["manual_assets"]["rows"]:
            lines.append(f"- {r['name']} ({r['kind']}): ${r['value']:,.2f} "
                         f"valued {r['valued_on']} ({r['age_days']}d ago"
                         f"{', STALE' if r['stale'] else ''}) source: {r.get('source') or 'user entry'}")
        lines.append("")
    lines.append("### Goals")
    for g in profile.get("goals", []):
        gp = goal_progress(g, unw["net_worth"], unw["cash"], today)
        if gp["status"] == "needs-target":
            lines.append(f"- {g['name']}: target not set. {gp['flag']} {g.get('note','')}")
        else:
            lines.append(f"- {g['name']}: ${gp['saved_amount']:,.2f} of ${gp['target_amount']:,.2f} "
                         f"({gp['pct']}%), status {gp['status']}"
                         + (f", needs ${gp['required_monthly']:,.2f}/mo by {gp['target_date']}"
                            if gp.get("required_monthly") is not None else ""))
    lines += ["", "### Debts"]
    if plan:
        lines.append(f"- Total ${plan['total_balance']:,.2f}; avalanche order "
                     f"{plan['avalanche_order']}; snowball order {plan['snowball_order']}. "
                     f"{plan['disclaimer']}")
    else:
        lines.append("- No debts reported (Plaid liabilities + manual).")
    lines += ["", "### Alerts"]
    al = alerts(snap, profile, a, unw, today)
    lines += [f"- [{x['severity']}] {x['message']}" for x in al] or ["- None."]
    lines += ["", "### Rekit paper status (read-only)",
              f"- {rekit_paper_status()['note']}",
              "", "_Educational only, not financial advice. Read-only: no money "
              "movement, no trades from advisor tools._"]
    return "\n".join(lines)

def live_brief(profile, days=90, runner=default_runner) -> str:
    return unified_brief(fetch_snapshot(runner=runner, days=days), profile)
