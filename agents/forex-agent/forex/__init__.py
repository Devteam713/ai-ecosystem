"""Forex Agent: paper-only forex math on user/file-supplied prices.

No live feeds, no orders, no keys, no profit promises.
"""
from .correlation import correlation_matrix, pearson
from .pairs import (margin, pip_size, pip_value, position_size,
                    spread_cost, swap_cost, swap_for_dates)
from .sessions import is_open, overlaps, sessions_at

__all__ = ["correlation_matrix", "pearson", "margin", "pip_size",
           "pip_value", "position_size", "spread_cost", "swap_cost",
           "swap_for_dates", "is_open", "overlaps", "sessions_at"]
__version__ = "1.0.0"
