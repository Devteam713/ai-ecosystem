"""Engagement file intake + authorized-targets register.

An engagement is a JSON file the operator supplies:

    {
      "synthetic": true,                      (optional label)
      "engagement": {"name": ..., "status": "draft|approved|...",
                     "approver": ...},
      "targets": [{"target": ..., "owner": ...,
                   "authorization_basis": "own_asset|registered_target|"
                       "bug_bounty_scope|written_authorization",
                   "authorization_ref": ...,   (ticket / program URL / doc id)
                   "authorization_expiry": "YYYY-MM-DD",
                   "scope_in": [...], "scope_out": [...]}],
      "roe": {...}, "technique_selections": [...], "timeline": [...]
    }

Fail-closed: a target with missing/unknown authorization basis, missing
owner, or missing/expired expiry is NOT authorized. Authorization is
never assumed and never invented; the register states the exact reason.
This module reads a supplied file only -- no network, no scanning, no
execution capability of any kind.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from .secrets import scrub


class EngagementError(ValueError):
    pass


AUTHORIZATION_BASES = {
    "own_asset": "Erik's own asset",
    "registered_target": "registered target (Erik's target register)",
    "bug_bounty_scope": "published bug-bounty scope, own accounts",
    "written_authorization": "written authorization on file",
}


def parse_date(value):
    if value in (None, "") or isinstance(value, (int, float)):
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%m/%d/%Y"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def load_engagement(path) -> dict:
    p = Path(path)
    if not p.exists():
        raise EngagementError(f"file not found: {path}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EngagementError(f"invalid JSON in {path}: {exc}") from exc
    if isinstance(raw, list):  # bare targets list
        raw = {"targets": raw}
    if not isinstance(raw, dict):
        raise EngagementError("engagement file must be a JSON object")
    counter = [0]
    data = scrub(raw, counter)
    data["_secret_shaped_refused"] = counter[0]
    data["_source"] = str(path)
    return data


def data_label(data: dict) -> str:
    if data.get("synthetic") is True or str(
            data.get("data_label", "")).lower().startswith("synthetic"):
        return "synthetic (labeled in source file)"
    return "operator-supplied (not labeled synthetic)"


def _as_list(value) -> list:
    if value in (None, ""):
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [s.strip() for s in str(value).split(",") if s.strip()]


def evaluate_target(row: dict, as_of: date) -> dict:
    """One register row -> authorization verdict, fail-closed."""
    problems, warnings = [], []
    target = str(row.get("target") or "").strip() or None
    owner = str(row.get("owner") or "").strip() or None
    basis = str(row.get("authorization_basis") or "").strip().lower() or None
    ref = str(row.get("authorization_ref") or "").strip() or None
    expiry_raw = row.get("authorization_expiry")
    expiry = parse_date(expiry_raw)
    scope_in = _as_list(row.get("scope_in"))
    scope_out = _as_list(row.get("scope_out"))

    if not target:
        problems.append("target missing")
    if not owner:
        problems.append("owner missing (unavailable, never assumed)")
    if not basis:
        problems.append("authorization_basis missing -- NOT authorized")
    elif basis not in AUTHORIZATION_BASES:
        problems.append(
            f"authorization_basis '{basis}' not recognized "
            f"(allowed: {', '.join(sorted(AUTHORIZATION_BASES))}) "
            "-- NOT authorized")
    if expiry_raw in (None, ""):
        problems.append("authorization_expiry missing -- NOT authorized "
                        "(open-ended authorization is not accepted)")
    elif expiry is None:
        problems.append(f"authorization_expiry '{expiry_raw}' unparseable "
                        "-- NOT authorized")
    elif expiry < as_of:
        problems.append(f"authorization expired {expiry.isoformat()} "
                        f"(as of {as_of.isoformat()}) -- NOT authorized")
    if not ref:
        warnings.append("authorization_ref missing (ticket/program/doc id "
                        "unavailable)")
    if not scope_in:
        warnings.append("scope_in empty (what is in scope is unavailable)")
    overlap = sorted(set(s.lower() for s in scope_in)
                     & set(s.lower() for s in scope_out))
    if overlap:
        problems.append(f"scope conflict, in and out: {', '.join(overlap)}")

    return {
        "target": target,
        "owner": owner,
        "authorization_basis": basis,
        "authorization_basis_label": AUTHORIZATION_BASES.get(basis),
        "authorization_ref": ref,
        "authorization_expiry": expiry.isoformat() if expiry else None,
        "days_until_expiry": (expiry - as_of).days if expiry else None,
        "scope_in": scope_in,
        "scope_out": scope_out,
        "authorized": not problems,
        "problems": problems,
        "warnings": warnings,
    }


def register(data: dict, as_of: date | None = None) -> dict:
    as_of = as_of or date.today()
    rows = data.get("targets")
    if rows is None:
        rows = []
    if not isinstance(rows, list):
        raise EngagementError("'targets' must be a list")
    evaluated = [evaluate_target(r if isinstance(r, dict) else {}, as_of)
                 for r in rows]
    names = [r["target"].lower() for r in evaluated if r["target"]]
    dupes = sorted({n for n in names if names.count(n) > 1})
    return {
        "as_of": as_of.isoformat(),
        "targets_total": len(evaluated),
        "authorized": sum(1 for r in evaluated if r["authorized"]),
        "not_authorized": sum(1 for r in evaluated if not r["authorized"]),
        "duplicate_targets": dupes,
        "all_authorized": bool(evaluated)
        and all(r["authorized"] for r in evaluated) and not dupes,
        "targets": evaluated,
    }
