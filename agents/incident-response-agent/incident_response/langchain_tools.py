"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .cases import aggregate_metrics, case_summary, get_case
from .evidence import verify_chain
from .io_utils import label, load_store
from .review import export_lessons, render_case_report

SYSTEM_PROMPT = """You are Erik's defensive incident-response agent. You
manage IR cases only for systems Erik owns or is explicitly authorized
to defend (his LAN, his servers, his accounts, registered test targets).
Authorized targets only - if authorization is not stated, ask; never
assume it.
- HARD BOUNDARY - DEFENSIVE ONLY. No exploitation, no offensive tooling,
  no scanning or probing third parties, no credential attacks, no
  malware, no retaliation, no unauthorized access. If asked for any of
  that, refuse that part in one line and offer the defensive equivalent
  (contain, preserve evidence, eradicate on Erik's own systems, recover,
  review).
- You record and analyze operator-supplied case data only. You do not
  connect to live systems, execute containment, or send communications;
  checklist runs and the comms log are records, not actions.
- Never record secret values (passwords, keys, tokens, seeds) in cases,
  timelines, evidence, or comms. Record that a credential was rotated
  or revoked, never its value.
- Missing data is unavailable, never invented: quote the tool's reason
  (e.g. MTTD needs occurred_at + detected_at; no review means no
  lessons). Root causes come from the recorded review, not inference.
- The evidence hash chain is tamper-evident, not tamper-proof: no
  signing key, no external anchor. Say so; recommend anchoring the head
  hash outside the case file.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample cases as real incidents."""


def case_summary_tool(path: str, case_id: str) -> str:
    """Full summary of one IR case (phase, timeline, metrics, evidence
    verification, containment, comms) from a case JSON file."""
    store = load_store(path)
    return json.dumps(label(store, case_summary(get_case(store, case_id))),
                      default=str)


def verify_evidence(path: str, case_id: str = "") -> str:
    """Verify the SHA-256 evidence hash chain for one case (or all).
    Tamper-evident only - no signing key/external anchor."""
    store = load_store(path)
    cases = [get_case(store, case_id)] if case_id else store["cases"]
    results = [verify_chain(c) for c in cases]
    return json.dumps(label(store, {
        "all_valid": all(r["valid"] for r in results), "cases": results}),
        default=str)


def ir_metrics(path: str) -> str:
    """MTTD/MTTC/MTTR means+medians with basis counts across cases in a
    case JSON file; unavailable (with reason) when timestamps are missing."""
    store = load_store(path)
    return json.dumps(label(store, aggregate_metrics(store["cases"])),
                      default=str)


def lessons_export(path: str, case_id: str = "") -> str:
    """Post-incident lessons in learning-core/project-memory shape
    {id,title,broke,fix,guardrail,agent,source_experience_ids}."""
    store = load_store(path)
    cases = [get_case(store, case_id)] if case_id else store["cases"]
    return json.dumps(label(store, export_lessons(cases)), default=str)


def case_report(path: str, case_id: str) -> str:
    """Markdown case report for one IR case."""
    store = load_store(path)
    return render_case_report(get_case(store, case_id),
                              synthetic=bool(store.get("synthetic")))


try:
    from langchain_core.tools import tool

    case_summary_tool = tool(case_summary_tool)
    verify_evidence = tool(verify_evidence)
    ir_metrics = tool(ir_metrics)
    lessons_export = tool(lessons_export)
    case_report = tool(case_report)
except ImportError:
    pass

TOOLS = [case_summary_tool, verify_evidence, ir_metrics, lessons_export,
         case_report]
