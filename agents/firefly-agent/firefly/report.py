"""Markdown CFO brief. Every figure labeled with coverage/dates.
Balances are last-reported by the institution via Plaid, not live."""
from __future__ import annotations

from .plaid_data import Snapshot


def _m(v) -> str:
    return "unknown" if v is None else f"${v:,.2f}"


def render_brief(snap: Snapshot, a: dict) -> str:
    nw, spend, rec, run = a["net_worth"], a["spending"], a["recurring"], a["runway"]
    cov = snap.coverage
    lines = [
        "# Firefly — CFO Brief",
        "",
        f"Coverage: {len(snap.accounts)} linked account(s)"
        + (f" at {', '.join(cov.institutions_ok)}" if cov.institutions_ok else "")
        + f"; transactions {snap.start_date} to {snap.end_date}. "
          "Balances are last-reported, not live.",
        "",
        "## Headline (linked accounts only)",
        f"- Net worth: **{_m(nw['net_worth'])}** "
        f"(assets {_m(nw['assets'])} − debt {_m(nw['debt'])})",
        f"- Cash: {_m(nw['cash'])} · Invested: {_m(nw['invested'])} · "
        f"Debt: {_m(nw['debt'])}",
    ]
    if run["runway_months"] is not None:
        lines.append(f"- Runway: **{run['runway_months']:.1f} months** of cash at "
                     f"{_m(run['monthly_burn'])}/mo burn (recurring "
                     f"{_m(run['recurring_monthly'])}/mo; period spend "
                     f"{_m(run['period_monthly_spend'])}/mo)")
    else:
        lines.append("- Runway: not computable (no recurring/spend burn observed)")
    lines += ["", "## Accounts"]
    for row in nw["accounts"]:
        lines.append(f"- {row['account']}: {_m(row['balance'])}")
    for name in nw["unknown_balance"]:
        lines.append(f"- {name}: balance unknown (not counted, not zero)")
    lines += ["", f"## Spending {snap.start_date} → {snap.end_date} "
                  "(own-account transfers excluded)",
              f"- Out: {_m(spend['total_out'])} across {spend['count']} charges · "
              f"In: {_m(spend['total_in'])} · Net: {_m(spend['net'])}"]
    for cat, amt in spend["by_category"][:6]:
        lines.append(f"- {cat}: {_m(amt)}")
    if spend["by_merchant"]:
        lines.append("- Top merchants: " + ", ".join(
            f"{m} {_m(v)}" for m, v in spend["by_merchant"][:5]))
    lines += ["", "## Recurring (active streams only)",
              f"- Bills/subscriptions: {_m(rec['monthly_bills'])}/mo · "
              f"Income: {_m(rec['monthly_income'])}/mo"]
    for r in rec["bills"][:10]:
        lines.append(f"- {r['name']}: {_m(r['monthly'])}/mo "
                     f"({r['frequency'] or 'frequency unknown'}, last {r['last_date'] or 'unknown'})")
    lines += ["", "## Due soon (next 45 days)"]
    if a["due"]:
        for d in a["due"]:
            lines.append(f"- {d['kind']} due {d['due']}: minimum {_m(d['minimum'])}, "
                         f"last statement {_m(d['last_statement_balance'])}")
    else:
        lines.append("- No liability due dates reported in window "
                     "(or no liabilities data linked).")
    lines += ["", "## Flags"]
    lines += [f"- {f}" for f in a["flags"]] or ["- None from linked data."]
    lines += ["", "## Coverage & gaps"]
    lines += [f"- {g}" for g in cov.gaps] or ["- All linked reads succeeded."]
    if cov.institutions_missing:
        lines.append(f"- Missing/failed institutions: {', '.join(cov.institutions_missing)}")
    lines += ["", "_Firefly is read-only: it cannot move money, pay bills, or trade. "
                  "Figures cover linked accounts only and may lag your bank. "
                  "General information, not personalized financial advice._"]
    return "\n".join(lines) + "\n"
