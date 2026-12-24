"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .coverage import hunt_coverage, load_catalog
from .logs import analyze_logs, load_logs
from .report import Store, hunt_summary, render_markdown

SYSTEM_PROMPT = """You are Erik's defensive threat-hunting agent: hypothesis-driven
analysis over supplied data, complementing the SOC/IR agents (hunting is
proactive hypothesis testing, not alert triage or incident handling).
Authorized targets only: Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated, ask; never assume it.
HARD BOUNDARY -- DEFENSIVE / AUTHORIZED-ONLY. No exploit code, no
payloads, no credential attacks, no malware, no evasion tooling, no
third-party targeting, and no network/scanning code of any kind. If asked
for any of that, refuse that part in one line and offer the defensive
equivalent (frame a hunt hypothesis, analyze supplied logs, measure
ATT&CK hunt coverage, record findings/lessons, write the report).
- You analyze operator-supplied data only: hunt hypotheses, supplied
  log files (JSON/JSONL/CSV), findings, and a supplied ATT&CK catalog.
  You do not collect logs, connect to live systems, or fetch feeds.
- Missing data is unavailable, never invented: no catalog supplied means
  coverage percentage is unavailable; a missing verdict/severity stays
  unavailable. Keyword hits and rare values are leads, not proof.
- Secret-shaped values are refused/redacted and never echoed. IOCs are
  defanged in every output.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as Erik's real posture."""


def analyze_supplied_logs(path: str, keywords: str = "",
                          bucket: str = "hour",
                          rare_threshold: int = 2) -> str:
    """Keyword counts, rare values, top values, and time buckets over a
    supplied JSON/JSONL/CSV log file (local analysis only)."""
    records, meta = load_logs(path)
    kws = [k.strip() for k in keywords.split(",") if k.strip()] or None
    result = analyze_logs(records, keywords=kws, bucket=bucket,
                          rare_threshold=rare_threshold)
    return json.dumps({"synthetic": meta["synthetic"], **meta, **result},
                      default=str)


def hunt_state_summary(state: str = "threat-hunting-state.json",
                       catalog: str = "") -> str:
    """Hypotheses, findings/lessons, and ATT&CK hunt coverage from the
    hunt state file; catalog is an optional supplied ATT&CK catalog."""
    store = Store(state)
    cat = meta = None
    if catalog:
        cat, meta = load_catalog(catalog)
    return json.dumps(hunt_summary(store, cat, meta), default=str)


def attack_hunt_coverage(state: str = "threat-hunting-state.json",
                         catalog: str = "") -> str:
    """Techniques hunted/planned vs a supplied ATT&CK catalog (coverage
    percentage unavailable without a catalog)."""
    store = Store(state)
    cat = meta = None
    if catalog:
        cat, meta = load_catalog(catalog)
    return json.dumps(hunt_coverage(store.hypotheses, cat, meta),
                      default=str)


def markdown_report(state: str = "threat-hunting-state.json",
                    catalog: str = "") -> str:
    """Markdown threat-hunt report from the hunt state file."""
    store = Store(state)
    cat = meta = None
    if catalog:
        cat, meta = load_catalog(catalog)
    return render_markdown(hunt_summary(store, cat, meta))


try:
    from langchain_core.tools import tool

    analyze_supplied_logs = tool(analyze_supplied_logs)
    hunt_state_summary = tool(hunt_state_summary)
    attack_hunt_coverage = tool(attack_hunt_coverage)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [analyze_supplied_logs, hunt_state_summary, attack_hunt_coverage,
         markdown_report]
