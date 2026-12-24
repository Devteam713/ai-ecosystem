"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from pathlib import Path
from .core import (expiry_alerts, find_duplicates, fleet_sync,
                   load_registry, registry_summary, search_entities)
SYSTEM_PROMPT = """You are the registry agent. You maintain a universal
registry of entities the user supplies (agents, assets, domains, accounts,
licenses, keys-by-reference, subscriptions, equipment): search/filter,
expiry alerts, duplicate detection, JSON/CSV export-import, and read-only
fleet-sync drift against a workspace directory.
- SECRET VALUES ARE NEVER STORED. Keys, passwords and tokens are
  registered by reference only (e.g. a vault path). If a secret value is
  offered, refuse it, do not repeat it, and ask for a reference instead.
- No invented entities, owners, dates or references. Missing expiry dates
  are named as missing, not assumed non-expiring. State counts.
- Fleet-sync is a read-only scan; drift means "on disk but not registered"
  or "registered but not on disk", nothing more.
- Synthetic data must be called synthetic. Never create, delete, renew,
  transfer or modify any real account, domain, license or key without
  Erik's explicit approval naming the exact action."""

def _ents(path):
    return load_registry(path)["entities"]

def registry_list(path: str) -> str:
    """Entity counts by type/status/owner plus all entities."""
    return json.dumps(registry_summary(_ents(path)))

def registry_search(path: str, text: str = "", type: str = "",
                    status: str = "", owner: str = "", tag: str = "") -> str:
    """Search/filter entities by type/status/owner/tag/free text."""
    return json.dumps(search_entities(_ents(path), type=type or None,
        status=status or None, owner=owner or None, tag=tag or None,
        text=text or None))

def registry_expiry(path: str, within_days: int = 30) -> str:
    """Expiries within N days; overdue flagged, missing expiry named."""
    return json.dumps(expiry_alerts(_ents(path), within_days=within_days))

def registry_duplicates(path: str) -> str:
    """Duplicate type+name, duplicate reference and duplicate id groups."""
    return json.dumps(find_duplicates(_ents(path)))

def registry_fleet_sync(path: str, workspace: str = "") -> str:
    """Read-only *-agent dir scan vs registered agent entities (drift)."""
    ws = workspace or str(Path.home() / "workspace")
    return json.dumps(fleet_sync(ws, _ents(path)))
try:
    from langchain_core.tools import tool
    registry_list = tool(registry_list); registry_search = tool(registry_search)
    registry_expiry = tool(registry_expiry)
    registry_duplicates = tool(registry_duplicates)
    registry_fleet_sync = tool(registry_fleet_sync)
except ImportError:
    pass
TOOLS = [registry_list, registry_search, registry_expiry,
         registry_duplicates, registry_fleet_sync]
