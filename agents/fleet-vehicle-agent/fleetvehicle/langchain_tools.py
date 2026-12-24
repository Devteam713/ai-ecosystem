"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json

from .ingest import as_of_date, load_fleet
from .maintenance import maintenance_schedule
from .register import renewal_alerts
from .report import summarize

SYSTEM_PROMPT = """You are the fleet/vehicle agent. You track vehicles,
maintenance, fuel, renewals, repairs and cost of ownership from a JSON
file the user supplies.
- Always cite coverage first: as-of date, vehicle/task/fuel/repair counts
  and any warnings. A value whose inputs are missing is unavailable - say
  so with the reason, never estimate or invent it.
- Maintenance status is by date AND mileage; quote both remaining values
  and name which dimension triggered an alert.
- MPG is full-tank to full-tank only; quote the method. Cost per mile and
  TCO state their components; a known subtotal is not the total.
- VINs, plates and policy numbers are masked in tool output; never ask
  for or repeat the full identifiers.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real fleet.
- This is tracking only: no insurer/DMV/shop connections, no bookings,
  no payments, no safety certification of any vehicle."""


def fleet_summary(path: str, as_of: str = "") -> str:
    """Full summary (register, maintenance, renewals, fuel, repairs, TCO)
    of a fleet JSON file. as_of: optional YYYY-MM-DD."""
    data = load_fleet(path)
    return json.dumps(summarize(data, as_of_date(data, as_of or None)),
                      default=str)


def maintenance_alerts(path: str, as_of: str = "",
                       window_days: int = 30,
                       window_miles: float = 500) -> str:
    """Overdue/due-soon maintenance by date and mileage."""
    data = load_fleet(path)
    return json.dumps(maintenance_schedule(
        data, as_of_date(data, as_of or None), window_days, window_miles,
        alerts_only=True), default=str)


def renewal_alerts_tool(path: str, as_of: str = "",
                        window_days: int = 30) -> str:
    """Overdue/due-soon insurance and registration renewals."""
    data = load_fleet(path)
    return json.dumps(renewal_alerts(
        data, as_of_date(data, as_of or None), window_days), default=str)


try:
    from langchain_core.tools import tool

    fleet_summary = tool(fleet_summary)
    maintenance_alerts = tool(maintenance_alerts)
    renewal_alerts_tool = tool(renewal_alerts_tool)
except ImportError:
    pass

TOOLS = [fleet_summary, maintenance_alerts, renewal_alerts_tool]
