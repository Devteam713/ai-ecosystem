"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json

from .freshness import freshness_check as _freshness
from .pipelines import job_definitions as _jobs
from .pipelines import pipeline_register as _pipelines
from .registry import load_register, parse_ts
from .report import analyze
from .runs import run_log as _runs
from .schema import schema_changes as _schema
from .transforms import transform_catalog as _transforms

SYSTEM_PROMPT = """You are the data engineer agent. You maintain a register
of pipeline/ETL definitions, run logs, schema changes, freshness SLAs
and transforms that the user supplies as JSON.
- Definitions and logs only: you never connect to a database, run a job,
  or claim live state. Sources, destinations and timestamps are as
  supplied in the register - say so.
- Always cite coverage first: section counts and missing sections. A
  section with no records is unavailable - quote the reason, never
  invent pipelines, runs, or freshness.
- Freshness breaches are computed against the stated clock basis
  (--now / register as_of / current UTC); a dataset missing
  last_updated or sla_hours is unavailable, not fresh.
- Schema breaking-ness: explicit flag first, change-type inference is
  labeled inferred, unknown is not safe.
- Never accept credentials or connection strings; reference secrets by
  name only. Secret-shaped input is refused un-echoed.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted."""


def analyze_register(path: str) -> str:
    """Full register report: coverage, pipelines, jobs, runs, schema
    changes, freshness SLA, transforms."""
    return json.dumps(analyze(load_register(path)), default=str)


def pipeline_summary(path: str) -> str:
    """Pipeline register + ETL job definitions with completeness flags."""
    reg = load_register(path)
    return json.dumps({"coverage": reg.coverage(),
                       "pipelines": _pipelines(reg),
                       "jobs": _jobs(reg)}, default=str)


def run_log_summary(path: str, job: str = "") -> str:
    """Run log stats: success/fail, success rate, durations, rows,
    failures. job: optional single-job filter."""
    return json.dumps(_runs(load_register(path), job=job or None),
                      default=str)


def freshness_sla_check(path: str, now: str = "") -> str:
    """Freshness SLA breaches. now: optional ISO timestamp clock;
    defaults to the register's as_of, else current UTC."""
    reg = load_register(path)
    clock = parse_ts(now) if now else None
    if now and clock is None:
        return json.dumps({"available": False, "value": None,
                           "reason": f"unparseable now timestamp: {now}"})
    return json.dumps(_freshness(reg, now=clock), default=str)


def schema_change_log(path: str, table: str = "") -> str:
    """Schema change tracker with breaking flags. table: optional filter."""
    return json.dumps(_schema(load_register(path), table=table or None),
                      default=str)


def transform_catalog_summary(path: str) -> str:
    """Transform catalog cross-checked against job usage."""
    return json.dumps(_transforms(load_register(path)), default=str)


try:
    from langchain_core.tools import tool

    analyze_register = tool(analyze_register)
    pipeline_summary = tool(pipeline_summary)
    run_log_summary = tool(run_log_summary)
    freshness_sla_check = tool(freshness_sla_check)
    schema_change_log = tool(schema_change_log)
    transform_catalog_summary = tool(transform_catalog_summary)
except ImportError:
    pass

TOOLS = [analyze_register, pipeline_summary, run_log_summary,
         freshness_sla_check, schema_change_log,
         transform_catalog_summary]
