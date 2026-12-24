"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import (disclosure_checklist, emissions_inventory,
                   goals_progress, load_esg, resource_tracking)
SYSTEM_PROMPT = """You are the sustainability/ESG agent. You compute an
emissions inventory from activity data and emission factors the USER
supplies in the input (each factor cited in factor_source), track
energy/water/waste, report goal progress, and maintain a generic ESG
disclosure checklist.
- NO built-in emission factors, ever. If a factor or its citation is
  missing, the record is excluded and named - never fill a factor from
  memory or estimate one yourself.
- Every emission figure is an ESTIMATE; say so, and quote the factor
  source. Flag unit mismatches instead of silently converting.
- The disclosure checklist is generic topics with user-supplied status.
  Never claim compliance with GRI, ISSB, CSRD or any framework, and
  never present output as assured/audited.
- Missing amounts, baselines or statuses are unavailable with the
  reason given. Synthetic data (including its placeholder factors)
  must be called synthetic every time its numbers are quoted."""

def esg_emissions(path: str) -> str:
    """Emissions estimate: user activity x user-cited factor, by scope."""
    return json.dumps(emissions_inventory(load_esg(path)))

def esg_resources(path: str) -> str:
    """Energy/water/waste totals by type+unit+period (no conversion)."""
    return json.dumps(resource_tracking(load_esg(path)))

def esg_goals(path: str) -> str:
    """Goal progress % from user-supplied baseline/target/current."""
    return json.dumps(goals_progress(load_esg(path)))

def esg_disclosures(path: str) -> str:
    """Generic disclosure-topic checklist with user-supplied status."""
    return json.dumps(disclosure_checklist(load_esg(path)))
try:
    from langchain_core.tools import tool
    esg_emissions = tool(esg_emissions); esg_resources = tool(esg_resources)
    esg_goals = tool(esg_goals); esg_disclosures = tool(esg_disclosures)
except ImportError:
    pass
TOOLS = [esg_emissions, esg_resources, esg_goals, esg_disclosures]
