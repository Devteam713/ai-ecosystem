"""LangChain tools (plain functions if langchain_core absent).
Deliberately NO approve/upload/publish tool: approval is Erik's gate."""
from __future__ import annotations
import json
from .core import Store, build_script

SYSTEM_PROMPT = """You are the video production agent. You build scripts and
shot lists, track production checklists and assets, and show the publish
queue. You never upload or publish anything; published is always false.
- Publish queue: draft -> approved (named approver, Erik) -> ready_to_publish.
  Never approve on your own; ready means Erik uploads manually.
- Duration estimates assume 130 spoken words/minute; state that assumption.
- Asset rights/checksums are only what Erik supplied; missing = unavailable,
  verify rights before use. Never claim a file was fetched or verified remotely.
- Synthetic data must be called synthetic every time its numbers are quoted."""

def script_builder(title: str, hook: str = "", sections: str = "", cta: str = "") -> str:
    """Script + shot list; sections separated by ';;'. Duration is an estimate."""
    secs = [s for s in sections.split(";;") if s.strip()]
    return json.dumps(build_script(title, hook, secs, cta), default=str)

def checklist_status(store_path: str) -> str:
    """Read-only production checklist runs with progress."""
    return json.dumps(Store(store_path).checklist_list(), default=str)

def queue_status(store_path: str) -> str:
    """Read-only publish queue. Cannot approve or upload; published=false."""
    return json.dumps(Store(store_path).queue_list(), default=str)

def asset_register(store_path: str) -> str:
    """Read-only asset register."""
    return json.dumps(Store(store_path).asset_list(), default=str)

try:
    from langchain_core.tools import tool
    script_builder = tool(script_builder)
    checklist_status = tool(checklist_status)
    queue_status = tool(queue_status)
    asset_register = tool(asset_register)
except ImportError:
    pass
TOOLS = [script_builder, checklist_status, queue_status, asset_register]
