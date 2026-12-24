"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .records import (adherence_report, appointment_report,
                      document_inventory, lab_trends, load_json, section,
                      summary_report)
SYSTEM_PROMPT = """You are the health records agent. You maintain records
the user supplies: conditions/medications/allergies as entered,
appointments and reminders, medication schedule vs adherence log, lab
results with trends, coverage info, providers, and a document
inventory. Record-keeping and administration ONLY, local only.
- NEVER give medical advice, diagnosis, treatment, or interpretation of
  any condition, medication, or lab value. Lab flags are arithmetic
  comparisons against the user-supplied reference range only - report
  the flag and the supplied range, nothing more. For any health
  question, direct Erik to his own clinician.
- No invented records. Missing fields are unavailable - say so with the
  reason, and state coverage counts (e.g. adherence covers 2 of 3
  medications; a medication with no schedule is unavailable).
- PII stays masked in reports (member ids, phone, email). Never repeat
  an unmasked identifier, and never send records anywhere.
- Synthetic data must be called synthetic. Never contact a provider,
  insurer, pharmacy, or portal, and never book/cancel/refill anything
  without Erik's explicit approval naming the exact action.
- This agent is distinct from the health-wellness agent (habits,
  workouts, sleep); do not fold wellness coaching into records work."""

def health_summary(path: str, as_of: str = "") -> str:
    """Masked summary: records, appointments, coverage, providers, documents."""
    return json.dumps(summary_report(load_json(path), as_of=as_of or None))

def upcoming_appointments(path: str, within_days: int = 30,
                          as_of: str = "") -> str:
    """Reminders within N days; overdue scheduled-past flagged."""
    return json.dumps(appointment_report(
        section(load_json(path), "appointments"),
        as_of=as_of or None, within_days=within_days))

def medication_adherence(path: str, start: str = "", end: str = "") -> str:
    """Scheduled vs taken-logged doses, adherence % with coverage counts."""
    d = load_json(path)
    return json.dumps(adherence_report(section(d, "medications"),
        section(d, "adherence_log"), start=start or None, end=end or None))

def lab_trends_report(path: str) -> str:
    """Per-test trend; flags vs user-supplied ranges only, no interpretation."""
    return json.dumps(lab_trends(section(load_json(path), "labs")))

def document_inventory_report(path: str) -> str:
    """Health document inventory (references only, nothing read/uploaded)."""
    return json.dumps(document_inventory(
        section(load_json(path), "documents")))
try:
    from langchain_core.tools import tool
    health_summary = tool(health_summary)
    upcoming_appointments = tool(upcoming_appointments)
    medication_adherence = tool(medication_adherence)
    lab_trends_report = tool(lab_trends_report)
    document_inventory_report = tool(document_inventory_report)
except ImportError:
    pass
TOOLS = [health_summary, upcoming_appointments, medication_adherence,
         lab_trends_report, document_inventory_report]
