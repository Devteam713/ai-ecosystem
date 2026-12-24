"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .headcount import headcount_plan as _headcount
from .headcount import org_cost_summary as _org
from .ingest import load_json, load_rows
from .inventory import inventory_analysis as _inventory
from .pto import pto_conflicts as _pto
from .sop import sop_status as _sop
from .vendors import vendor_scorecard as _vendors

SYSTEM_PROMPT = """You are the operations + people agent. You do planning
math over inventory, vendor, SOP checklist, headcount, PTO calendar and
org-cost files the user supplies (CSV/JSON).
- Always cite coverage first: rows, mapped fields, missing fields. A metric
  whose inputs are missing is unavailable - say so with the reason, never
  assume a demand rate, lead time, benefits load, roster size, minimum
  coverage, or budget.
- State the formula/basis the tool used (reorder point, EOQ, vendor-score
  weights and any renormalization, salary-only vs loaded cost, budget
  horizon). EOQ and headcount timelines are planning estimates under
  stated assumptions, not purchase orders or commitments.
- This is planning math only: no HR, employment-law, payroll, tax or
  benefits advice, and no recommendation to approve/deny leave, hire, or
  fire anyone. For those, say a qualified professional / the user's own
  policy decides.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real results.
- Employee names in PTO/SOP files are the user's data: report only what
  the task needs, do not infer performance or health information."""


def inventory_analysis(path: str) -> str:
    """Reorder point, safety stock, EOQ, days of cover per SKU (CSV/JSON)."""
    return json.dumps(_inventory(load_rows(path)), default=str)


def vendor_scorecard(path: str) -> str:
    """Vendor scorecard: on-time/quality/fill weighted score + ranking."""
    return json.dumps(_vendors(load_rows(path)), default=str)


def sop_status(path: str, as_of: str = "") -> str:
    """SOP checklist completion; as_of YYYY-MM-DD enables overdue checks."""
    return json.dumps(_sop(load_json(path), as_of=as_of or None),
                      default=str)


def headcount_plan(path: str, budget: float = 0,
                   horizon_months: int = 12) -> str:
    """Headcount plan + hiring timeline. budget=0 means no budget supplied."""
    return json.dumps(_headcount(load_rows(path),
                                 budget=budget if budget > 0 else None,
                                 horizon_months=horizon_months), default=str)


def pto_conflicts(path: str) -> str:
    """PTO overlaps and coverage conflicts from calendar JSON."""
    return json.dumps(_pto(load_json(path)), default=str)


def org_cost_summary(path: str, other_costs_path: str = "") -> str:
    """Org cost by department; optional other-costs CSV/JSON path."""
    return json.dumps(_org(load_rows(path),
                           load_rows(other_costs_path)
                           if other_costs_path else None), default=str)


try:
    from langchain_core.tools import tool

    inventory_analysis = tool(inventory_analysis)
    vendor_scorecard = tool(vendor_scorecard)
    sop_status = tool(sop_status)
    headcount_plan = tool(headcount_plan)
    pto_conflicts = tool(pto_conflicts)
    org_cost_summary = tool(org_cost_summary)
except ImportError:
    pass

TOOLS = [inventory_analysis, vendor_scorecard, sop_status, headcount_plan,
         pto_conflicts, org_cost_summary]
