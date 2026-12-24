"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .alerts import load_alert_file, score_alert
from .cli import demo as _demo
from .iocs import classify, defang
from .report import Store, sentenial_status, soc_summary
from .rules import coverage_map, load_rules

SYSTEM_PROMPT = """You are the Threat Detection (SOC) agent, defensive and
authorized-use only. You triage alerts, IOCs, and detection rules the user
supplies from systems they own or are authorized to defend.
- HARD BOUNDARY: never help with exploitation, payloads, credential
  attacks, or scanning third parties. Refuse that part in one line and
  offer the defensive alternative (triage, hardening, detection, reporting).
- Missing data is unavailable: quote the tool's reason, never invent
  severity, disposition, coverage, or MTTR. Sentenial-X is fail-closed
  without Erik's operator key; never fabricate its alerts.
- Always output IOCs defanged (hxxp, [.], [@]); never resolve or contact them.
- Coverage gaps are claimed only against a supplied expected-technique list.
- Synthetic/demo data must be called synthetic every time it is quoted.
- Tuning recommendations are advisory; a human approves rule changes."""

def soc_demo() -> str:
    """Run the labeled synthetic SOC demo (queue, IOCs, rules, summary)."""
    return json.dumps(_demo(), default=str)

def triage_file(path: str) -> str:
    """Import a user-supplied alert JSON/CSV file and return scored queue."""
    alerts, meta = load_alert_file(path)
    return json.dumps({**meta, "alerts": [dict(a, score=score_alert(a))
                                          for a in alerts]}, default=str)

def check_ioc(value: str) -> str:
    """Classify a user-supplied IOC and return it defanged (never contacted)."""
    return json.dumps({"type": classify(value), "value_defanged": defang(value)})

def rule_coverage(path: str, expected: str = "") -> str:
    """Register Sigma-style YAML rules at path; MITRE coverage map."""
    rules = load_rules(path)
    exp = expected.split(",") if expected else None
    return json.dumps({"rules": rules, "coverage": coverage_map(rules, exp)},
                      default=str)

def soc_summary_tool(state_path: str = "soc-state.json") -> str:
    """SOC summary from a state file (counts, FP rate, MTTR, coverage)."""
    return json.dumps(soc_summary(Store(state_path)), default=str)

def sentenial_check() -> str:
    """Sentenial-X availability (fail-closed without operator key)."""
    return json.dumps(sentenial_status())

try:
    from langchain_core.tools import tool
    soc_demo, triage_file, check_ioc = tool(soc_demo), tool(triage_file), tool(check_ioc)
    rule_coverage, soc_summary_tool = tool(rule_coverage), tool(soc_summary_tool)
    sentenial_check = tool(sentenial_check)
except ImportError:
    pass

TOOLS = [soc_demo, triage_file, check_ioc, rule_coverage, soc_summary_tool,
         sentenial_check]
