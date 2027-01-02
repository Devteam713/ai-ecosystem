"""LangChain tools over the CLI functions (plain functions returning
JSON strings if langchain_core is absent, same pattern as the other
agents). PAPER ONLY: no tool here can place an order, connect to a
broker/exchange, or use a key - those capabilities do not exist here.
"""
from __future__ import annotations

import json

from .cli import demo, signal_file


def commodity_demo() -> str:
    """Labeled synthetic demo of the paper-only commodity trader."""
    return json.dumps(demo())


def commodity_signal(path: str, symbol: str = "GLD") -> str:
    """Latest paper signal from a supplied daily-bars CSV
    (date,open,close). Fails closed on missing/short/secret input."""
    return json.dumps(signal_file(path, symbol=symbol))
