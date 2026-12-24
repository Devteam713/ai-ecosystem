"""Payroll: masked pay register, gross-to-net from USER-SUPPLIED rates only.

No built-in tax law, brackets, or statutory rates anywhere in this module:
every rate/fixed deduction must be supplied by the user in the input, and
a missing rate, multiplier, or deduction list makes the affected figure
``unavailable`` -- never invented, never defaulted to a real-world rate.
Names/ids are masked in every output; SSN/bank/secret fields are refused
without echoing their values. Stdlib only; no payments are ever sent.
"""
from __future__ import annotations
import calendar, json, re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

FORBIDDEN_FIELDS = {"ssn", "social_security", "social_security_number",
                    "bank_account", "bank_account_number", "routing_number",
                    "account_number", "password", "api_key", "token",
                    "private_key", "seed", "date_of_birth", "dob"}
FREQUENCIES = ("weekly", "biweekly", "semimonthly", "monthly")

class RefusedError(ValueError):
    """Sensitive field offered; refused without echoing the value."""

def _money(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), ROUND_HALF_UP))

def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}

def _check_forbidden(obj, where="input"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in FORBIDDEN_FIELDS and v not in (None, ""):
                raise RefusedError(
                    f"sensitive field '{k}' refused in {where}: never supply "
                    "SSNs, bank details, or secrets to this agent")
            _check_forbidden(v, where)
    elif isinstance(obj, list):
        for v in obj:
            _check_forbidden(v, where)

def mask_name(name):
    if not name:
        return None
    return " ".join((w[0] + "***") if w else w for w in str(name).split())

def mask_id(eid):
    s = str(eid or "")
    return ("***" + s[-3:]) if len(s) > 3 else "***"

def load_json(path):
    p = Path(path)
    if not p.exists():
        raise ValueError(f"file not found: {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    _check_forbidden(data)
    return data

def _num(v, field, minimum=0.0):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"'{field}' must be a number, got {type(v).__name__}")
    if v < minimum:
        raise ValueError(f"'{field}' must be >= {minimum}, got {v}")
    return float(v)

def _validate_deduction(d, where):
    if not isinstance(d, dict) or not str(d.get("name") or "").strip():
        raise ValueError(f"{where}: deduction needs a 'name'")
    kind = str(d.get("kind") or "").strip().lower()
    if kind not in ("rate", "fixed"):
        raise ValueError(f"{where} '{d['name']}': kind must be rate|fixed")
    out = {"name": str(d["name"]).strip(), "kind": kind,
           "category": str(d.get("category") or "other").strip().lower(),
           "pre_tax": bool(d.get("pre_tax", False)),
           "source": "user_supplied"}
    if kind == "rate":
        if d.get("rate") is None:
            out["rate"] = None  # -> unavailable at calc time, not invented
        else:
            out["rate"] = _num(d["rate"], "rate")
            if out["rate"] > 1:
                raise ValueError(f"{where} '{d['name']}': rate must be a "
                                 "fraction in [0,1] (e.g. 0.10), not a percent")
        basis = d.get("basis")
        out["basis"] = str(basis).strip().lower() if basis else None
        if out["basis"] not in (None, "gross", "taxable"):
            raise ValueError(f"{where} '{d['name']}': basis must be gross|taxable")
    else:
        out["amount"] = (None if d.get("amount") is None
                         else _num(d["amount"], "amount"))
    return out

def validate_employee(e, idx=0):
    if not isinstance(e, dict):
        raise ValueError(f"employee #{idx} must be a JSON object")
    _check_forbidden(e, f"employee #{idx}")
    if not e.get("id"):
        raise ValueError(f"employee #{idx}: 'id' is required")
    pay_type = str(e.get("pay_type") or "").strip().lower()
    if pay_type not in ("hourly", "salary"):
        raise ValueError(f"employee {mask_id(e['id'])}: pay_type must be "
                         "hourly|salary")
    out = {"id": str(e["id"]), "name": e.get("name"),
           "department": e.get("department"), "pay_type": pay_type,
           "status": str(e.get("status") or "active").strip().lower()}
    for f in ("hourly_rate", "hours_regular", "hours_overtime",
              "overtime_multiplier", "salary_amount", "bonus", "other_pay"):
        out[f] = None if e.get(f) is None else _num(e[f], f)
    # deductions: absent (None) != explicitly empty list -- absent means
    # net is unavailable; empty means user stated there are none.
    out["deductions"] = (None if e.get("deductions") is None else
                         [_validate_deduction(d, f"employee {mask_id(e['id'])}")
                          for d in e["deductions"]])
    out["employer_contributions"] = (
        None if e.get("employer_contributions") is None else
        [_validate_deduction(d, f"employee {mask_id(e['id'])} employer")
         for d in e["employer_contributions"]])
    return out

def employees_of(data):
    if isinstance(data, dict):
        raw = data.get("employees", [])
    else:
        raw = data
    if not isinstance(raw, list):
        raise ValueError("employees must be a list")
    emps = [validate_employee(e, i) for i, e in enumerate(raw)]
    ids = [e["id"] for e in emps]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate employee ids in input")
    return emps

def pay_register(data) -> dict:
    """Masked register: who is on the run, never raw names/ids."""
    emps = employees_of(data)
    period = data.get("pay_period") if isinstance(data, dict) else None
    return {"pay_period": period, "employee_count": len(emps),
            "by_pay_type": dict(sorted(Counter(e["pay_type"]
                                               for e in emps).items())),
            "by_status": dict(sorted(Counter(e["status"]
                                             for e in emps).items())),
            "by_department": dict(sorted(Counter(
                e["department"] or "(not supplied)" for e in emps).items())),
            "employees": [{"employee": mask_id(e["id"]),
                           "name_masked": mask_name(e["name"]),
                           "department": e["department"],
                           "pay_type": e["pay_type"], "status": e["status"]}
                          for e in emps],
            "masking": "names reduced to initials, ids to last 3 chars; "
                       "raw values never appear in output"}

def _gross(e):
    """(gross, components, unavailable_reason)"""
    comp = {}
    if e["pay_type"] == "hourly":
        if e["hourly_rate"] is None:
            return None, comp, "hourly_rate not supplied"
        if e["hours_regular"] is None and e["hours_overtime"] is None:
            return None, comp, "no hours supplied (regular or overtime)"
        reg_h = e["hours_regular"] or 0.0
        ot_h = e["hours_overtime"] or 0.0
        comp["regular_pay"] = _money(reg_h * e["hourly_rate"])
        comp["hours_regular"] = reg_h
        comp["hours_overtime"] = ot_h
        if ot_h > 0:
            if e["overtime_multiplier"] is None:
                return None, comp, ("overtime hours present but "
                                    "overtime_multiplier not supplied by "
                                    "user (no statutory multiplier assumed)")
            comp["overtime_multiplier_user_supplied"] = e["overtime_multiplier"]
            comp["overtime_pay"] = _money(
                ot_h * e["hourly_rate"] * e["overtime_multiplier"])
        else:
            comp["overtime_pay"] = 0.0
    else:
        if e["salary_amount"] is None:
            return None, comp, "salary_amount (per pay period) not supplied"
        comp["salary_pay"] = _money(e["salary_amount"])
    comp["bonus"] = _money(e["bonus"]) if e["bonus"] is not None else 0.0
    comp["other_pay"] = (_money(e["other_pay"])
                         if e["other_pay"] is not None else 0.0)
    gross = _money(sum(v for k, v in comp.items()
                       if k.endswith("_pay") or k in ("bonus", "other_pay")))
    return gross, comp, None

def _apply_deductions(deductions, gross):
    """Pre-tax first (rate on gross), taxable = gross - pre-tax, then the
    rest (rate on its user-stated basis). Returns (lines, total, taxable,
    unavailable_reasons)."""
    lines, reasons = [], []
    def amount_of(d, taxable):
        if d["kind"] == "fixed":
            return (None, f"fixed amount not supplied for '{d['name']}'") \
                if d["amount"] is None else (_money(d["amount"]), None)
        if d["rate"] is None:
            return None, (f"rate not supplied for '{d['name']}' "
                          "(no built-in tax/benefit rate exists here)")
        if d["basis"] is None:
            return None, f"basis (gross|taxable) not supplied for '{d['name']}'"
        base = gross if d["basis"] == "gross" else taxable
        if base is None:
            return None, f"taxable base unavailable for '{d['name']}'"
        return _money(base * d["rate"]), None
    pre_total, pre_ok = 0.0, True
    for d in deductions:
        if not d["pre_tax"]:
            continue
        amt, why = amount_of(d, gross)
        lines.append({**{k: d[k] for k in ("name", "kind", "category",
                                           "pre_tax", "source")},
                      "amount": amt})
        if amt is None:
            reasons.append(why); pre_ok = False
        else:
            pre_total = _money(pre_total + amt)
    taxable = _money(gross - pre_total) if pre_ok else None
    total = pre_total if pre_ok else None
    for d in deductions:
        if d["pre_tax"]:
            continue
        amt, why = amount_of(d, taxable)
        lines.append({**{k: d[k] for k in ("name", "kind", "category",
                                           "pre_tax", "source")},
                      "amount": amt})
        if amt is None:
            reasons.append(why); total = None
        elif total is not None:
            total = _money(total + amt)
    return lines, total, taxable, reasons

def calculate_employee(e) -> dict:
    gross, comp, why = _gross(e)
    base = {"employee": mask_id(e["id"]), "name_masked": mask_name(e["name"]),
            "department": e["department"], "pay_type": e["pay_type"],
            "components": comp}
    if gross is None:
        return {**base, "gross": _unavailable(why),
                "net": _unavailable("gross unavailable: " + why),
                "deductions": [], "taxable_gross": _unavailable(why)}
    base["gross"] = gross
    if e["deductions"] is None:
        return {**base, "deductions": _unavailable(
                    "no deductions list supplied for this employee; net "
                    "cannot be computed without user-supplied rates/amounts"),
                "taxable_gross": _unavailable("deductions not supplied"),
                "net": _unavailable("deductions not supplied")}
    lines, total, taxable, reasons = _apply_deductions(e["deductions"], gross)
    base["deductions"] = lines
    base["taxable_gross"] = (taxable if taxable is not None
                             else _unavailable("; ".join(reasons)))
    base["total_deductions"] = (total if total is not None
                                else _unavailable("; ".join(reasons)))
    base["net"] = (_money(gross - total) if total is not None
                   else _unavailable("; ".join(reasons)))
    if e["employer_contributions"] is None:
        base["employer_contributions"] = _unavailable(
            "employer_contributions not supplied")
        base["employer_cost"] = _unavailable(
            "employer contributions not supplied")
    else:
        elines, etotal, _, ereasons = _apply_deductions(
            e["employer_contributions"], gross)
        base["employer_contributions"] = elines
        base["employer_cost"] = (_money(gross + etotal)
                                 if etotal is not None
                                 else _unavailable("; ".join(ereasons)))
    return base

def _total(rows, key):
    vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
    complete = len(vals) == len(rows)
    return {"total_of_available": _money(sum(vals)), "complete": complete,
            "available_count": len(vals), "employee_count": len(rows),
            **({} if complete else
               {"note": "incomplete: some employees unavailable, total "
                        "covers available rows only"})}

def payroll_run(data) -> dict:
    emps = employees_of(data)
    rows = [calculate_employee(e) for e in emps]
    period = data.get("pay_period") if isinstance(data, dict) else None
    return {"pay_period": period, "status": "draft_pending_approval",
            "payments_sent": False,
            "approval_gate": "finalize requires explicit approval "
                             "(--approve --approved-by NAME); this tool "
                             "never sends payments",
            "rates_policy": "all tax/benefit rates user-supplied; no "
                            "built-in tax law or statutory rates",
            "employee_count": len(rows), "employees": rows,
            "summary": {"gross": _total(rows, "gross"),
                        "net": _total(rows, "net"),
                        "total_deductions": _total(rows, "total_deductions"),
                        "employer_cost": _total(rows, "employer_cost")}}

def finalize_run(data, approved=False, approved_by=None) -> dict:
    run = payroll_run(data)
    if not approved or not str(approved_by or "").strip():
        return {**run, "status": "approval_required", "finalized": False,
                "gate": "refusing to finalize: pass explicit approval with "
                        "an approver name; no payments sent either way"}
    incomplete = [r["employee"] for r in run["employees"]
                  if not isinstance(r.get("net"), (int, float))]
    return {**run, "status": "finalized_for_external_processing",
            "finalized": True, "approved_by": str(approved_by).strip(),
            "payments_sent": False,
            "employees_with_unavailable_net": incomplete,
            "note": "finalized means approved figures only; paying people "
                    "happens in an external payroll/bank system Erik "
                    "controls, never from this tool"}

def _add_months(d, months):
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))

def pay_schedule(frequency, first_pay_date, count=6) -> dict:
    freq = str(frequency or "").strip().lower()
    if freq not in FREQUENCIES:
        raise ValueError(f"frequency must be one of {FREQUENCIES}")
    if not isinstance(count, int) or not 1 <= count <= 52:
        raise ValueError("count must be an integer in [1, 52]")
    try:
        d = date.fromisoformat(str(first_pay_date)[:10])
    except ValueError:
        raise ValueError("first_pay_date must be an ISO date (YYYY-MM-DD)")
    dates = [d]
    while len(dates) < count:
        last = dates[-1]
        if freq == "weekly":
            nxt = last + timedelta(days=7)
        elif freq == "biweekly":
            nxt = last + timedelta(days=14)
        elif freq == "monthly":
            nxt = _add_months(last, 1)
        else:  # semimonthly: 15th and month-end
            eom = date(last.year, last.month,
                       calendar.monthrange(last.year, last.month)[1])
            if last.day < 15:
                nxt = date(last.year, last.month, 15)
            elif last < eom:
                nxt = eom
            else:
                nm = _add_months(date(last.year, last.month, 1), 1)
                nxt = date(nm.year, nm.month, 15)
        dates.append(nxt)
    return {"frequency": freq, "first_pay_date": dates[0].isoformat(),
            "count": count, "pay_dates": [x.isoformat() for x in dates],
            "note": "calendar arithmetic only; holidays/banking days are "
                    "not modeled and must be checked by the user"}
