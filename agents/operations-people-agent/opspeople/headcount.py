"""Headcount plan + org cost summary. Planning math only - not payroll,
tax, benefits, or HR/legal advice. Loaded cost exists only when a
benefits_load_pct is supplied; otherwise salary-only is labeled as such
and loaded cost is unavailable, never assumed at a 'typical' rate.
"""
from __future__ import annotations

import re
from collections import defaultdict

from .ingest import map_rows, parse_number, r2, unavailable

ALIASES = {
    "role": ["role", "title", "position", "job_title", "name"],
    "department": ["department", "dept", "team", "function"],
    "headcount": ["headcount", "count", "hires", "planned_hires", "quantity",
                  "fte"],
    "annual_salary": ["annual_salary", "salary", "base_salary",
                      "annual_base", "salary_annual"],
    "monthly_cost": ["monthly_cost", "monthly_salary", "cost_per_month"],
    "benefits_load_pct": ["benefits_load_pct", "benefits_load",
                          "load_pct", "burden_pct", "benefits_pct"],
    "one_time_cost": ["one_time_cost", "recruiting_cost", "setup_cost",
                      "signing_bonus"],
    "start_month": ["start_month", "start_date", "start", "hire_month",
                    "target_start"],
    "status": ["status", "type"],  # e.g. current / planned, if supplied
}

OTHER_COST_ALIASES = {
    "category": ["category", "name", "item", "cost"],
    "annual_amount": ["annual_amount", "annual_cost", "amount_annual"],
    "monthly_amount": ["monthly_amount", "monthly_cost", "amount_monthly",
                       "amount"],
}


def _month(value):
    """'2027-03' or '2027-03-15' -> (2027, 3); junk -> None."""
    if value is None:
        return None
    m = re.match(r"^(\d{4})-(\d{1,2})", str(value).strip())
    if not m or not 1 <= int(m.group(2)) <= 12:
        return None
    return int(m.group(1)), int(m.group(2))


def _month_label(ym) -> str:
    return f"{ym[0]:04d}-{ym[1]:02d}"


def _add_months(ym, k):
    total = ym[0] * 12 + (ym[1] - 1) + k
    return total // 12, total % 12 + 1


def _roles(ds):
    rows, coverage = map_rows(ds, ALIASES)
    roles, reasons = [], []
    for i, row in enumerate(rows, 1):
        headcount = parse_number(row.get("headcount"))
        annual = parse_number(row.get("annual_salary"))
        monthly = parse_number(row.get("monthly_cost"))
        derived = []
        if annual is None and monthly is not None:
            annual = monthly * 12
            derived.append("annual_salary = monthly_cost * 12 (per head)")
        load = parse_number(row.get("benefits_load_pct"))
        loaded_per_head = None
        if annual is not None and load is not None:
            loaded_per_head = annual * (1 + load / 100.0)
        role = {
            "role": row.get("role"), "department": row.get("department"),
            "status": row.get("status"),
            "headcount": r2(headcount),
            "annual_salary_per_head": r2(annual),
            "benefits_load_pct": r2(load),
            "loaded_annual_per_head": r2(loaded_per_head),
            "annual_salary_total": (r2(annual * headcount)
                                    if None not in (annual, headcount)
                                    else None),
            "loaded_annual_total": (r2(loaded_per_head * headcount)
                                    if None not in (loaded_per_head,
                                                    headcount) else None),
            "one_time_cost_total": (
                r2(parse_number(row.get("one_time_cost")) * headcount)
                if None not in (parse_number(row.get("one_time_cost")),
                                headcount) else None),
            "start_month": (_month_label(_month(row.get("start_month")))
                            if _month(row.get("start_month")) else None),
            "derived": derived,
            "_start": _month(row.get("start_month")),
            "_annual": annual, "_loaded": loaded_per_head,
            "_hc": headcount,
            "_one_time": parse_number(row.get("one_time_cost")),
        }
        if annual is None:
            reasons.append(f"row {i} ({row.get('role')}): no annual_salary "
                           "or monthly_cost - cost unavailable")
        if headcount is None:
            reasons.append(f"row {i} ({row.get('role')}): no headcount")
        if annual is not None and load is None:
            reasons.append(f"row {i} ({row.get('role')}): no "
                           "benefits_load_pct - loaded cost unavailable, "
                           "salary-only shown")
        roles.append(role)
    return roles, coverage, reasons


def _public(role):
    return {k: v for k, v in role.items() if not k.startswith("_")}


def headcount_plan(ds, budget=None, horizon_months: int = 12) -> dict:
    if horizon_months < 1 or horizon_months > 60:
        raise ValueError("horizon_months must be 1..60")
    roles, coverage, reasons = _roles(ds)
    dated = [r for r in roles if r["_start"]]
    timeline = None
    if not dated:
        timeline = unavailable("no role has a parseable start_month "
                               "(YYYY-MM); timeline vs budget unavailable")
    else:
        first = min(r["_start"] for r in dated)
        months, cum_cost, cum_heads = [], 0.0, 0.0
        first_over = None
        for k in range(horizon_months):
            ym = _add_months(first, k)
            active = [r for r in dated if r["_start"] <= ym]
            starting = [r for r in dated if r["_start"] == ym]
            # Monthly run-rate: loaded where load supplied, else salary-only;
            # basis flagged if any active role lacks a load.
            run_rate, salary_only = 0.0, False
            for r in active:
                per_head = r["_loaded"] if r["_loaded"] is not None \
                    else r["_annual"]
                if r["_loaded"] is None and r["_annual"] is not None:
                    salary_only = True
                if per_head is not None and r["_hc"] is not None:
                    run_rate += per_head * r["_hc"] / 12.0
            one_time = sum((r["_one_time"] or 0) * (r["_hc"] or 0)
                           for r in starting)
            cum_cost += run_rate + one_time
            cum_heads = sum(r["_hc"] or 0 for r in active)
            if budget is not None and first_over is None and \
                    cum_cost > budget:
                first_over = _month_label(ym)
            months.append({
                "month": _month_label(ym),
                "hires_starting": r2(sum(r["_hc"] or 0 for r in starting)),
                "cumulative_headcount": r2(cum_heads),
                "monthly_run_rate": r2(run_rate),
                "one_time_costs": r2(one_time),
                "cumulative_cost": r2(cum_cost),
                "run_rate_includes_salary_only_roles": salary_only,
            })
        timeline = {
            "available": True, "start_month": _month_label(first),
            "horizon_months": horizon_months, "months": months,
            "total_cost_over_horizon": r2(cum_cost),
            "final_headcount": r2(cum_heads),
            "budget": ({"value": r2(budget), "available": True,
                        "variance": r2(budget - cum_cost),
                        "within_budget": cum_cost <= budget,
                        "first_month_cumulative_exceeds_budget": first_over,
                        "basis": "budget compared to cumulative cost over "
                                 "the horizon (run-rate + one-time)"}
                       if budget is not None else
                       unavailable("no --budget supplied")),
            "undated_roles_excluded": [r["role"] for r in roles
                                       if not r["_start"]],
        }
    return {
        "coverage": coverage,
        "roles": [_public(r) for r in roles],
        "totals": {
            "planned_headcount": r2(sum(r["_hc"] or 0 for r in roles)),
            "annual_salary_total": r2(sum(
                r["annual_salary_total"] or 0 for r in roles)),
            "loaded_annual_total": (
                r2(sum(r["loaded_annual_total"] for r in roles))
                if roles and all(r["loaded_annual_total"] is not None
                                 for r in roles)
                else unavailable("at least one role lacks salary, headcount "
                                 "or benefits_load_pct")),
            "one_time_cost_total": r2(sum(
                r["one_time_cost_total"] or 0 for r in roles)),
        },
        "timeline": timeline,
        "unavailable_reasons": reasons,
        "notes": ["Monthly run-rate = annual cost / 12 from each role's "
                  "start month (full month in the start month; no partial-"
                  "month proration). One-time costs land in the start month.",
                  "Planning math only: not payroll, tax, benefits or "
                  "employment-law advice."],
    }


def org_cost_summary(ds, other_costs_ds=None) -> dict:
    roles, coverage, reasons = _roles(ds)
    by_dept = defaultdict(list)
    for r in roles:
        by_dept[r["department"] or "(department not supplied)"].append(r)
    departments = []
    for dept, members in sorted(by_dept.items()):
        salary = sum(m["annual_salary_total"] or 0 for m in members)
        loaded_ok = all(m["loaded_annual_total"] is not None for m in members)
        heads = sum(m["_hc"] or 0 for m in members)
        departments.append({
            "department": dept, "headcount": r2(heads),
            "roles": [m["role"] for m in members],
            "annual_salary_total": r2(salary),
            "loaded_annual_total": (r2(sum(m["loaded_annual_total"]
                                           for m in members))
                                    if loaded_ok else None),
            "avg_salary_per_head": r2(salary / heads) if heads else None,
        })
    total_salary = sum(d["annual_salary_total"] for d in departments)
    total_heads = sum(d["headcount"] or 0 for d in departments)
    for d in departments:
        d["share_of_salary_pct"] = (r2(d["annual_salary_total"] / total_salary
                                       * 100) if total_salary else None)
    loaded_total = (r2(sum(d["loaded_annual_total"] for d in departments))
                    if departments and all(
                        d["loaded_annual_total"] is not None
                        for d in departments)
                    else unavailable("at least one role lacks "
                                     "benefits_load_pct (or salary/"
                                     "headcount); salary-only total is "
                                     "shown separately, not dressed up as "
                                     "loaded cost"))
    other = unavailable("no --other-costs file supplied")
    other_total = None
    if other_costs_ds is not None:
        orows, ocoverage = map_rows(other_costs_ds, OTHER_COST_ALIASES)
        items = []
        for row in orows:
            annual = parse_number(row.get("annual_amount"))
            monthly = parse_number(row.get("monthly_amount"))
            if annual is None and monthly is not None:
                annual = monthly * 12
            items.append({"category": row.get("category"),
                          "annual_amount": r2(annual)})
        known = [i["annual_amount"] for i in items
                 if i["annual_amount"] is not None]
        other_total = r2(sum(known)) if known else None
        other = {"available": bool(known), "coverage": ocoverage,
                 "items": items, "annual_total": other_total,
                 "basis": f"{len(known)}/{len(items)} categories with an "
                          "amount (monthly x 12 when annual absent)"}
    if isinstance(loaded_total, (int, float)):
        people_basis, basis_name = loaded_total, "loaded people cost"
    else:
        people_basis, basis_name = total_salary, "salary-only people cost"
    return {
        "coverage": coverage,
        "departments": departments,
        "totals": {
            "headcount": r2(total_heads),
            "annual_salary_total": r2(total_salary),
            "loaded_annual_total": loaded_total,
            "avg_salary_per_head": (r2(total_salary / total_heads)
                                    if total_heads else None),
            "other_costs": other,
            "org_annual_total": (
                {"value": r2(people_basis + other_total), "available": True,
                 "basis": f"{basis_name} + other costs"}
                if other_total is not None else
                {"value": r2(people_basis), "available": True,
                 "basis": f"{basis_name} only; other costs unavailable"}),
        },
        "unavailable_reasons": reasons,
        "notes": ["Org total states its basis explicitly; salary-only is "
                  "never presented as fully-loaded cost.",
                  "Planning math only: not payroll, tax, benefits or "
                  "employment-law advice."],
    }
