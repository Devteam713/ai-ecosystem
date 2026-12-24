"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import finalize_run, load_json, pay_register, pay_schedule, payroll_run
SYSTEM_PROMPT = """You are the payroll agent. You maintain a masked employee
pay register and compute gross-to-net pay, overtime, deductions and payroll
summaries from data the user supplies.
- NO BUILT-IN TAX LAW. Every tax/benefit rate, overtime multiplier and
  fixed deduction must be user-supplied. If a rate is missing, report the
  figure unavailable with its reason -- never substitute a real statutory
  rate, bracket, or 'typical' percentage.
- Masking: names appear as initials, ids as last 3 characters. Never ask
  for or accept SSNs, bank account/routing numbers, or secrets; refuse
  them without repeating the value.
- Synthetic data must be called synthetic. A payroll run is a draft until
  Erik explicitly approves finalizing it by name; even then this agent
  sends no payments -- paying people is an external step he controls.
- State counts and which employees are unavailable; incomplete totals
  cover available rows only and must be labeled incomplete."""

def payroll_register(path: str) -> str:
    """Masked employee pay register (initials + last-3 ids) from a JSON file."""
    return json.dumps(pay_register(load_json(path)))

def payroll_calculate(path: str) -> str:
    """Draft gross-to-net run from user-supplied rates; unavailable named."""
    return json.dumps(payroll_run(load_json(path)))

def payroll_schedule(frequency: str, first_pay_date: str, count: int = 6) -> str:
    """Pay dates for weekly|biweekly|semimonthly|monthly from an anchor date."""
    return json.dumps(pay_schedule(frequency, first_pay_date, count))

def payroll_finalize(path: str, approved_by: str = "") -> str:
    """Finalize figures ONLY with a named approver; never sends payments."""
    return json.dumps(finalize_run(load_json(path),
                                   approved=bool(approved_by),
                                   approved_by=approved_by or None))
try:
    from langchain_core.tools import tool
    payroll_register = tool(payroll_register)
    payroll_calculate = tool(payroll_calculate)
    payroll_schedule = tool(payroll_schedule)
    payroll_finalize = tool(payroll_finalize)
except ImportError:
    pass
TOOLS = [payroll_register, payroll_calculate, payroll_schedule, payroll_finalize]
