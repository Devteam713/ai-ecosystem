"""Flint Core: shared operating layer for Erik's 158-agent fleet.

Gives every agent Flint's working habits as code, not vibes:
memory, tool registry with safety gates, live verification with evidence,
gap detection/fix loop, and honest reporting (live/gated/supplied labels).

Honest limit: this is deterministic stdlib code. It does not give an agent
a model, keys, or tools it does not have. Those stay named gates per agent
in its FLINT.md manifest. No fake capabilities.
"""
from .memory import Memory
from .tools import ToolRegistry, ToolSpec
from .verify import Verifier, CheckResult
from .gapfix import Gap, GapFixLoop
from .report import Report, label_status
from .safety import SafetyGate, refuse_secret_shaped

__all__ = ["Memory", "ToolRegistry", "ToolSpec", "Verifier", "CheckResult",
           "Gap", "GapFixLoop", "Report", "label_status", "SafetyGate",
           "refuse_secret_shaped"]
__version__ = "1.0.0"
