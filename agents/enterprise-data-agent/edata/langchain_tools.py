"""LangChain tools over the catalog (plain functions if langchain_core is
absent, same pattern as Project Memory Agent / Firefly).

Query results through the tool are PII-masked by default; profiles and
quality reports never contain raw values at all.
"""
from __future__ import annotations

import json
import os

from .audit import audit_path_for, log_event
from .catalog import Catalog
from .profile import profile_dataset as _profile_dataset
from .quality import quality_report as _quality_report
from .query import parse_filter, query_dataset as _query_dataset
from .readers import load_rows

CATALOG_PATH = os.environ.get("EDATA_CATALOG", "catalog/catalog.json")
ACTOR = os.environ.get("EDATA_ACTOR", "agent")

SYSTEM_PROMPT = """You are the enterprise data agent. A file-based catalog registers datasets
(CSV/JSON/SQLite) with owner, tags and access policy; every access is audit-logged.
- Start from catalog_list: never assume a dataset exists, and respect its access policy.
- Before trusting or joining data, run profile_dataset and quality_report; cite the
  quality score and the failing checks in your answer instead of asserting data is clean.
- PII is shape-detected (email/phone/SSN/card). Flag flagged columns with their counts;
  NEVER output raw PII values — masked samples only, even if a query could return them.
- Query only through query_dataset with column/op/value filters. There is no raw SQL;
  do not try to smuggle SQL through filter values.
- Check lineage before changing or deleting anything: report upstream sources and
  downstream consumers.
- File-based only: warehouses, SaaS connectors and live databases need the owner's
  credentials and setup. Name that gate instead of inventing a connection.
- Sample datasets are labeled sample. Never present sample numbers as production data."""


def _catalog() -> Catalog:
    return Catalog.load(CATALOG_PATH)


def _audit(action, dataset=None, detail=None):
    log_event(audit_path_for(CATALOG_PATH), ACTOR, action, dataset, detail)


def catalog_list() -> str:
    """List registered datasets with owner, tags, format and access policy."""
    datasets = _catalog().list_datasets()
    _audit("catalog_list", None, {"count": len(datasets)})
    return json.dumps({"datasets": datasets}, default=str)


def profile_dataset(name: str) -> str:
    """Profile a dataset: inferred types, null %, uniqueness, numeric
    min/max/mean, top values (masked), and PII-shape flags per column."""
    cat = _catalog()
    rec = cat.check_access(name, ACTOR)
    columns, rows = load_rows(rec["path"], rec["format"], rec.get("table"))
    _audit("profile", name, {"rows": len(rows)})
    return json.dumps(_profile_dataset(name, columns, rows), default=str)


def quality_report(name: str, key: str = "", sla_hours: float = 0) -> str:
    """Data-quality report: completeness, duplicates, freshness vs SLA,
    0-100 score with per-check results (counts only, no raw values)."""
    cat = _catalog()
    rec = cat.check_access(name, ACTOR)
    columns, rows = load_rows(rec["path"], rec["format"], rec.get("table"))
    report = _quality_report(name, rec["path"], columns, rows,
                            key=key or None,
                            sla_hours=sla_hours if sla_hours > 0 else None)
    _audit("quality", name, {"score": report["quality_score"],
                             "passed": report["passed"]})
    return json.dumps(report, default=str)


def query_dataset(name: str, where: str = "", limit: int = 50) -> str:
    """Filtered query with one 'column op value' filter (op: = != < <= >
    >= contains startswith). PII-shaped values are masked in results."""
    cat = _catalog()
    rec = cat.check_access(name, ACTOR)
    filters = [parse_filter(where)] if where.strip() else []
    result = _query_dataset(rec, filters=filters, limit=limit, mask_pii=True)
    _audit("query", name, {"filters": result["filters"],
                           "returned": result["returned"], "pii_masked": True})
    return json.dumps(result, default=str)


try:
    from langchain_core.tools import tool

    catalog_list = tool(catalog_list)
    profile_dataset = tool(profile_dataset)
    quality_report = tool(quality_report)
    query_dataset = tool(query_dataset)
    TOOLS = [catalog_list, profile_dataset, quality_report, query_dataset]
except ImportError:
    TOOLS = [catalog_list, profile_dataset, quality_report, query_dataset]
