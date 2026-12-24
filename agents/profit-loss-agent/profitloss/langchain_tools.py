"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .breakdown import breakdown as _breakdown
from .breakeven import break_even as _break_even
from .compare import compare_periods as _compare
from .ingest import load_dataset
from .statement import build_statement, parse_category_map

SYSTEM_PROMPT = """You are the profit & loss agent. You build granular P&L
statements from CSV/JSON transactions the user supplies: revenue, COGS,
operating expenses, other income/expense, gross/operating/net margins,
period comparisons with variance drivers, per-product/per-channel
breakdowns, and break-even.
- Always cite coverage first: rows, date range, mapped and missing fields,
  period and basis view. A figure whose inputs are missing is unavailable -
  say so with the reason, never estimate or invent it.
- State the sign convention and category mapping used. Unclassified
  categories are excluded from net profit; name them and ask for a mapping
  instead of guessing their direction.
- Cash vs accrual views only filter by the supplied timing tag; never
  claim a conversion between bases, and never relabel all-rows numbers as
  cash or accrual when no timing field exists.
- Variance drivers decompose the net-profit change arithmetically; they
  do not prove causation. Segment profit after tagged opex is a
  contribution figure unless fully_allocated is true.
- Break-even is arithmetic at stated inputs (state whether price, unit
  cost and fixed costs were explicit or derived, and the fixed/variable
  assumption). It is not a forecast and never a profit promise.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real results.
- This is educational P&L math, not accounting or tax advice. For broad
  cash-flow, runway or financing questions, that is the CFO agent's lane;
  this agent is granular P&L analysis."""


def _load(path: str, mapping: str):
    return load_dataset(path, map_override=mapping or None)


def profit_loss_statement(path: str, period: str = "", basis: str = "all",
                          mapping: str = "",
                          category_map: str = "") -> str:
    """P&L statement with margins for a CSV/JSON transaction file.
    period: '' (all), YYYY-MM, YYYY-Qn or YYYY. basis: all|cash|accrual
    (cash/accrual need a timing field). mapping: 'amount=col,category=col'.
    category_map: 'Rent=opex,Sales=revenue'."""
    ds = _load(path, mapping)
    return json.dumps(build_statement(
        ds, period=period or None, basis=basis,
        category_overrides=parse_category_map(category_map or None)),
        default=str)


def compare_periods(path: str, period_a: str = "", period_b: str = "",
                    basis: str = "all", mapping: str = "") -> str:
    """Period comparison with variance drivers (defaults: last two
    observed months). Driver contributions sum to the net-profit change."""
    ds = _load(path, mapping)
    return json.dumps(_compare(ds, period_a=period_a or None,
                               period_b=period_b or None, basis=basis),
                      default=str)


def breakdown_by(path: str, by: str = "product", period: str = "",
                 basis: str = "all", mapping: str = "") -> str:
    """Per-product or per-channel P&L breakdown; untagged opex stays in an
    explicit unallocated bucket so totals reconcile."""
    ds = _load(path, mapping)
    return json.dumps(_breakdown(ds, by=by, period=period or None,
                                 basis=basis), default=str)


def break_even_analysis(path: str = "", price: float = 0.0,
                        variable_cost: float = 0.0,
                        fixed_costs: float = 0.0, period: str = "") -> str:
    """Break-even units and revenue. Any input left 0 is derived from the
    transaction file at path (price=revenue/quantity, variable
    cost=COGS/quantity, fixed=opex+other_expense-other_income) with the
    assumption stated; with no path, all three inputs are required."""
    ds = load_dataset(path) if path else None
    return json.dumps(_break_even(
        price=price or None, variable_cost=variable_cost or None,
        fixed_costs=fixed_costs or None, ds=ds, period=period or None),
        default=str)


try:
    from langchain_core.tools import tool

    profit_loss_statement = tool(profit_loss_statement)
    compare_periods = tool(compare_periods)
    breakdown_by = tool(breakdown_by)
    break_even_analysis = tool(break_even_analysis)
except ImportError:
    pass

TOOLS = [profit_loss_statement, compare_periods, breakdown_by,
         break_even_analysis]
