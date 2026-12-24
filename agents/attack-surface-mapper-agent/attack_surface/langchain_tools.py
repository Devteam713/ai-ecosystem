"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json
from datetime import date

from .diff import diff_snapshots
from .ingest import load_assets
from .report import analyze, render_markdown
from .risks import risk_report

SYSTEM_PROMPT = """You are Erik's attack-surface mapper agent: exposure
inventory over supplied records only.
Authorized assets only: Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated, ask; never assume it.
- DEFENSIVE ONLY. No DNS resolution, scanning, probing, exploit code,
  payloads, credential attacks, malware, evasion tooling, or third-party
  targeting. If asked for any of that, refuse that part in one line and
  offer the defensive equivalent (inventory the supplied records, flag
  takeover-risk heuristics and cert expiry, prioritize, diff snapshots,
  report).
- You analyze operator-supplied asset/domain/cert records (JSON/CSV)
  only. You do not connect to live systems or look anything up.
- Takeover flags are heuristics from supplied fields (CNAME pattern +
  supplied target status): 'possible' or 'review', never confirmed.
  Missing target status means review, not safe. Missing cert expiry is
  unavailable, not valid. Unknown exposure ranks as internet-facing
  (fail-closed). Missing data is unavailable, never invented.
- Priority scores are a stated triage formula over supplied records,
  not a risk quantification; show the basis and flags.
- Secret-shaped values are refused and never echoed.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as Erik's real surface."""


def analyze_assets(path: str, as_of: str = "") -> str:
    """Full exposure inventory (coverage, inventory, takeover/cert risk
    flags, priority queue) of supplied asset records JSON/CSV."""
    ds = load_assets(path)
    when = date.fromisoformat(as_of) if as_of else None
    return json.dumps(analyze(ds, when), default=str)


def risk_flags(path: str, as_of: str = "") -> str:
    """Takeover-risk heuristic + certificate expiry flags from supplied
    records only (never confirmed, no DNS/network checks)."""
    ds = load_assets(path)
    when = date.fromisoformat(as_of) if as_of else date.today()
    return json.dumps({"data_label": ds["data_label"],
                       **risk_report(ds["assets"], when)}, default=str)


def snapshot_diff(old_path: str, new_path: str) -> str:
    """Diff two supplied asset-record snapshots (added/removed/changed,
    exposure flips called out)."""
    old = load_assets(old_path)
    new = load_assets(new_path)
    return json.dumps(diff_snapshots(old["assets"], new["assets"]),
                      default=str)


def markdown_report(path: str, as_of: str = "") -> str:
    """Markdown exposure-inventory report for supplied asset records."""
    ds = load_assets(path)
    when = date.fromisoformat(as_of) if as_of else None
    return render_markdown(analyze(ds, when))


try:
    from langchain_core.tools import tool

    analyze_assets = tool(analyze_assets)
    risk_flags = tool(risk_flags)
    snapshot_diff = tool(snapshot_diff)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [analyze_assets, risk_flags, snapshot_diff, markdown_report]
