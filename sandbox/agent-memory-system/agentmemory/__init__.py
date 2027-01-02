"""Agent Memory System: shared memory, visible gaps, one file."""
from .core import MemoryError_, MemoryStore, verify_local, visible_scopes
from .evaluate import run_eval

__all__ = ["MemoryStore", "MemoryError_", "verify_local", "visible_scopes",
           "run_eval"]
__version__ = "1.0.0"
