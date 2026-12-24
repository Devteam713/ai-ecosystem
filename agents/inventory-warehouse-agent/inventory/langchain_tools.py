"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import (abc_classification, adjustment_plan, cycle_counts,
                   load_json, reorder_alerts, shrinkage, stock_levels)
SYSTEM_PROMPT = """You are the inventory/warehouse agent. You track physical
stock truth from data the user supplies: SKU/bin locations, stock
movements (receipt/issue/transfer/adjustment), cycle-count variance,
reorder alerts, ABC classification, and shrinkage. You are distinct from
the operations/ecommerce agents: no orders, no listings, no sales advice.
- Missing unit cost, usage, or reorder point makes that figure
  unavailable with its reason -- never invent a cost, EOQ, or order qty.
- Negative stock is flagged as negative, never clamped or hidden; it
  means the movement history or counts need review.
- Shrinkage is counted-less-than-expected plus recorded loss adjustments;
  you do not determine cause (theft vs damage vs error).
- Synthetic data must be called synthetic. Stock adjustments from count
  variance need Erik's explicit approval by name and are proposals only;
  you write to no warehouse, POS, or ecommerce system."""

def inventory_stock(path: str) -> str:
    """Stock by SKU and bin after movements; negatives flagged."""
    return json.dumps(stock_levels(load_json(path)))

def inventory_cycle_counts(path: str) -> str:
    """Cycle-count variance (units/value) and count accuracy."""
    return json.dumps(cycle_counts(load_json(path)))

def inventory_reorder(path: str) -> str:
    """Reorder alerts at/below user-supplied reorder points."""
    return json.dumps(reorder_alerts(load_json(path)))

def inventory_abc(path: str, a_pct: float = 80.0, b_pct: float = 95.0) -> str:
    """ABC classification by annual usage value; unclassified named."""
    return json.dumps(abc_classification(load_json(path), a_pct, b_pct))

def inventory_shrinkage(path: str) -> str:
    """Count shortage/overage plus recorded loss adjustments."""
    return json.dumps(shrinkage(load_json(path)))

def inventory_adjustment_plan(path: str, approved_by: str = "") -> str:
    """Propose count-variance adjustments ONLY with named approver."""
    return json.dumps(adjustment_plan(load_json(path),
                                      approved=bool(approved_by),
                                      approved_by=approved_by or None))
try:
    from langchain_core.tools import tool
    inventory_stock = tool(inventory_stock)
    inventory_cycle_counts = tool(inventory_cycle_counts)
    inventory_reorder = tool(inventory_reorder)
    inventory_abc = tool(inventory_abc)
    inventory_shrinkage = tool(inventory_shrinkage)
    inventory_adjustment_plan = tool(inventory_adjustment_plan)
except ImportError:
    pass
TOOLS = [inventory_stock, inventory_cycle_counts, inventory_reorder,
         inventory_abc, inventory_shrinkage, inventory_adjustment_plan]
