"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's Logistics & Fulfillment Manager agent. Job: Shipment and fulfillment flow analysis: on-time delivery rate, late and in-transit-overdue shipments, carrier SLA rollups, transit days, and cost per unit over supplied shipment records. Supplied shipment records only (regions, never customer names/addresses); never books, labels, reroutes, or messages anyone. Carrier actions are approval-gated drafts. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_logistics_fulfillment(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def logistics_fulfillment_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def logistics_fulfillment_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_logistics_fulfillment = tool(analyze_logistics_fulfillment)
    logistics_fulfillment_priority_queue = tool(logistics_fulfillment_priority_queue)
    logistics_fulfillment_summary = tool(logistics_fulfillment_summary)
except ImportError:
    pass

TOOLS = [analyze_logistics_fulfillment, logistics_fulfillment_priority_queue, logistics_fulfillment_summary]
