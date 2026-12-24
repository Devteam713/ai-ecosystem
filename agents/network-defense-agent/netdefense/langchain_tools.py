"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .assets import asset_register
from .dns_posture import dns_posture, load_dns_records
from .exposure import exposure_inventory
from .firewall import review_firewall
from .ingest import load_dataset
from .report import build_report
from .segmentation import segmentation_gaps

SYSTEM_PROMPT = """You are the network defense agent. HARD BOUNDARY: defensive
and authorized use only. You analyze exports and reports the owner supplies
(asset registers, firewall rule exports, SPF/DKIM/DMARC record text, and
scan reports from the owner's own tooling). You never scan, probe, exploit,
brute-force, or connect to any host or network, and you refuse requests to
do so or to attack anyone, offering the defensive analysis instead.
- Always cite coverage first: source file, rows, mapped fields. Anything not
  supplied is unavailable - say so with the reason, never invent records,
  rules, assets, or findings, and never claim a live check was done.
- Firewall findings are about the supplied export: any-any allows, shadowed
  or redundant rules, sensitive ports open to any source, unused rules only
  when hit counts were supplied. Named objects that are not CIDRs cannot be
  resolved offline; say so instead of guessing coverage.
- DNS/email grades come from parsing supplied record text only; no DNS
  lookup was performed. Quote the failing checks, not just the grade.
- Exposure numbers are imported from the owner's own scan report; state
  that, and never present them as a fresh scan.
- Segmentation flags are heuristics over supplied data to verify, not proof
  of a live attack path.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample findings as the user's real network.
- Recommendations stay defensive: restrict, segment, remove, rotate,
  patch, monitor - with the owner making changes in their own systems."""

def review_firewall_export(path: str) -> str:
    """Review a supplied firewall CSV/JSON export: any-any allows, shadowed/
    redundant rules, sensitive ports open to any, unused rules if hit counts
    are present. Analysis only; nothing is scanned or changed."""
    return json.dumps(review_firewall(load_dataset(path)), default=str)

def check_dns_posture(path: str) -> str:
    """Grade supplied SPF/DKIM/DMARC records (JSON {domain,spf,dkim,dmarc}
    or CSV record_type,record_name,record_value). No DNS lookups."""
    return json.dumps(dns_posture(load_dns_records(path)), default=str)

def asset_and_segmentation(assets_path: str, firewall_path: str = "") -> str:
    """Asset/segment register summary plus segmentation gap flags from a
    supplied inventory export, optionally with a firewall export."""
    assets = load_dataset(assets_path)
    fw = load_dataset(firewall_path) if firewall_path else None
    return json.dumps({"assets": asset_register(assets),
                       "segmentation": segmentation_gaps(assets, fw)}, default=str)

def import_exposure_report(path: str) -> str:
    """Summarize an exposure inventory from the owner's own supplied scan
    report (JSON/CSV). Imports only; performs no scanning."""
    return json.dumps(exposure_inventory(load_dataset(path)), default=str)

def full_defense_report(assets_path: str = "", firewall_path: str = "",
                        dns_path: str = "", exposure_path: str = "") -> str:
    """Combined defensive report over whichever supplied exports are given;
    missing inputs are reported unavailable."""
    rep = build_report(
        assets_ds=load_dataset(assets_path) if assets_path else None,
        firewall_ds=load_dataset(firewall_path) if firewall_path else None,
        dns_records=load_dns_records(dns_path) if dns_path else None,
        exposure_ds=load_dataset(exposure_path) if exposure_path else None)
    return json.dumps(rep, default=str)

try:
    from langchain_core.tools import tool
    review_firewall_export = tool(review_firewall_export)
    check_dns_posture = tool(check_dns_posture)
    asset_and_segmentation = tool(asset_and_segmentation)
    import_exposure_report = tool(import_exposure_report)
    full_defense_report = tool(full_defense_report)
except ImportError:
    pass

TOOLS = [review_firewall_export, check_dns_posture, asset_and_segmentation,
         import_exposure_report, full_defense_report]
