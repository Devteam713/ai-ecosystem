"""Purple-team test-case register + supplied observed results.

A case is only valid with an authorization reference: without one it is
counted as invalid and excluded, never silently accepted (fail-closed).
Results are records of what the operator observed; nothing is executed.
Missing fields stay None -> reported unavailable, never invented.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime
from pathlib import Path

from .safety import SafetyError, check_no_secrets, norm_technique

OUTCOMES = ("detected", "partial", "missed")
TACTICS = (
    "reconnaissance", "resource-development", "initial-access", "execution",
    "persistence", "privilege-escalation", "defense-evasion",
    "credential-access", "discovery", "lateral-movement", "collection",
    "command-and-control", "exfiltration", "impact",
)

CASE_ALIASES = {
    "case_id": ("case_id", "id", "test_id", "test_case_id"),
    "title": ("title", "name", "description"),
    "technique_id": ("technique_id", "technique", "attack_technique",
                     "mitre_technique", "tid"),
    "tactic": ("tactic", "attack_tactic", "mitre_tactic"),
    "expected_telemetry": ("expected_telemetry", "telemetry",
                           "telemetry_source", "expected_telemetry_source",
                           "log_source"),
    "expected_alert": ("expected_alert", "alert", "expected_detection",
                       "detection"),
    "safety_notes": ("safety_notes", "safety", "notes"),
    "authorization_ref": ("authorization_ref", "authorization",
                          "auth_ref", "authorization_reference", "scope_ref"),
    "platform": ("platform", "os", "environment"),
    "target_scope": ("target_scope", "scope", "target"),
    "owner": ("owner", "assignee"),
    "created": ("created", "created_date"),
    "retest_interval_days": ("retest_interval_days", "interval_days",
                             "retest_days"),
}
RESULT_ALIASES = {
    "case_id": ("case_id", "id", "test_id", "test_case_id"),
    "outcome": ("outcome", "result", "verdict", "status"),
    "run_date": ("run_date", "date", "observed_at", "tested_at", "run_at"),
    "time_to_detect_minutes": ("time_to_detect_minutes", "ttd_minutes",
                               "time_to_detect", "ttd"),
    "started_at": ("started_at", "start_time"),
    "detected_at": ("detected_at", "detection_time", "alert_time"),
    "observer": ("observer", "tester", "analyst"),
    "alert_ref": ("alert_ref", "alert_id", "ticket_ref"),
    "notes": ("notes", "observation", "observations"),
}


class RegisterError(ValueError):
    pass


def _pick(row, aliases):
    lowered = {str(k).strip().lower().replace(" ", "_").replace("-", "_"): v
               for k, v in row.items()}
    out = {}
    for canon, names in aliases.items():
        out[canon] = next((lowered[n] for n in names
                           if lowered.get(n) not in (None, "")), None)
    return out


def _clean(v):
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def parse_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    s = str(value).strip()
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        raise RegisterError(f"invalid date (want YYYY-MM-DD): {s!r}")


def _parse_dt(value):
    if value in (None, ""):
        return None
    s = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def normalize_case(row, index=0):
    """Return (case, error). Exactly one is not None."""
    try:
        check_no_secrets(row, f"case[{index}]")
    except SafetyError as exc:
        return None, str(exc)
    raw = _pick(row, CASE_ALIASES)
    case_id = _clean(raw["case_id"])
    if not case_id:
        return None, f"case[{index}]: missing case_id"
    technique = norm_technique(raw["technique_id"])
    if not technique:
        return None, (f"{case_id}: missing/invalid ATT&CK technique_id "
                      "(want Txxxx or Txxxx.yyy)")
    auth = _clean(raw["authorization_ref"])
    if not auth:
        return None, (f"{case_id}: authorization_ref required -- case "
                      "refused (authorized targets only; name the scope/"
                      "approval reference)")
    tactic = _clean(raw["tactic"])
    tactic = tactic.lower().replace(" ", "-").replace("_", "-") if tactic else None
    interval = raw["retest_interval_days"]
    try:
        interval = int(interval) if interval not in (None, "") else None
        if interval is not None and interval <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, f"{case_id}: retest_interval_days must be a positive integer"
    try:
        created = parse_date(raw["created"])
    except RegisterError as exc:
        return None, f"{case_id}: {exc}"
    case = {
        "case_id": case_id,
        "title": _clean(raw["title"]),
        "technique_id": technique,
        "tactic": tactic,
        "tactic_known": tactic in TACTICS if tactic else None,
        "expected_telemetry": _clean(raw["expected_telemetry"]),
        "expected_alert": _clean(raw["expected_alert"]),
        "safety_notes": _clean(raw["safety_notes"]),
        "authorization_ref": auth,
        "platform": (_clean(raw["platform"]) or None),
        "target_scope": _clean(raw["target_scope"]),
        "owner": _clean(raw["owner"]),
        "created": created.isoformat() if created else None,
        "retest_interval_days": interval,
        "missing_fields": [f for f in ("title", "tactic",
                                       "expected_telemetry", "expected_alert",
                                       "safety_notes")
                           if not _clean(raw[f])],
    }
    if case["platform"]:
        case["platform"] = case["platform"].lower()
    return case, None


def normalize_result(row, index=0):
    try:
        check_no_secrets(row, f"result[{index}]")
    except SafetyError as exc:
        return None, str(exc)
    raw = _pick(row, RESULT_ALIASES)
    case_id = _clean(raw["case_id"])
    if not case_id:
        return None, f"result[{index}]: missing case_id"
    outcome = (_clean(raw["outcome"]) or "").lower()
    outcome = {"detect": "detected", "miss": "missed",
               "partially_detected": "partial"}.get(outcome, outcome)
    if outcome not in OUTCOMES:
        return None, (f"{case_id}: outcome must be one of "
                      f"{'/'.join(OUTCOMES)} (got {outcome or 'unavailable'})")
    try:
        run_date = parse_date(raw["run_date"])
    except RegisterError as exc:
        return None, f"{case_id}: {exc}"
    ttd = raw["time_to_detect_minutes"]
    ttd_source = "supplied" if ttd not in (None, "") else None
    if ttd in (None, ""):
        start, det = _parse_dt(raw["started_at"]), _parse_dt(raw["detected_at"])
        if start and det:
            ttd = (det - start).total_seconds() / 60.0
            ttd_source = "computed_from_supplied_timestamps"
    try:
        ttd = float(ttd) if ttd not in (None, "") else None
        if ttd is not None and ttd < 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, f"{case_id}: time_to_detect_minutes must be >= 0"
    if outcome == "missed" and ttd is not None:
        ttd, ttd_source = None, "discarded_missed_has_no_detection_time"
    return {
        "case_id": case_id, "outcome": outcome,
        "run_date": run_date.isoformat() if run_date else None,
        "time_to_detect_minutes": round(ttd, 2) if ttd is not None else None,
        "ttd_source": ttd_source,
        "observer": _clean(raw["observer"]),
        "alert_ref": _clean(raw["alert_ref"]),
        "notes": _clean(raw["notes"]),
    }, None


def _rows_from_text(text, keys):
    text = text.strip()
    if not text:
        raise RegisterError("empty input file")
    if text[0] in "[{":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RegisterError(f"invalid JSON: {exc}")
        if isinstance(data, list):
            return data, False, {}
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic")) or \
                "synthetic" in str(data.get("note", "")).lower()
            for key in keys:
                if isinstance(data.get(key), list):
                    return data[key], synthetic, data
            raise RegisterError(
                f"JSON object has none of {keys} as a list")
        raise RegisterError("JSON must be a list or object")
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    synthetic = "synthetic" in text.lower().splitlines()[0] \
        if text.splitlines() else False
    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    if not reader.fieldnames:
        raise RegisterError("CSV has no header row")
    return list(reader), synthetic, {}


def load_register(path, results_path=None):
    """Load cases (+results embedded or from results_path). Returns dict
    with cases, results, invalid rows named, synthetic label, coverage."""
    p = Path(path)
    if not p.exists():
        raise RegisterError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8")
    rows, synthetic, container = _rows_from_text(
        text, ("cases", "test_cases", "register", "data", "records"))
    cases, invalid, seen = [], [], {}
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            invalid.append(f"case[{i}]: not an object")
            continue
        case, err = normalize_case(row, i)
        if err:
            invalid.append(err)
        elif case["case_id"] in seen:
            invalid.append(f"{case['case_id']}: duplicate case_id "
                           "(first kept, duplicate refused)")
        else:
            seen[case["case_id"]] = case
            cases.append(case)
    result_rows = []
    if isinstance(container.get("results"), list):
        result_rows += container["results"]
    if results_path:
        rp = Path(results_path)
        if not rp.exists():
            raise RegisterError(f"results file not found: {results_path}")
        rrows, rsynth, _ = _rows_from_text(
            rp.read_text(encoding="utf-8"),
            ("results", "observations", "data", "records"))
        result_rows += rrows
        synthetic = synthetic or rsynth
    results, invalid_results, unmatched = [], [], []
    for i, row in enumerate(result_rows):
        if not isinstance(row, dict):
            invalid_results.append(f"result[{i}]: not an object")
            continue
        result, err = normalize_result(row, i)
        if err:
            invalid_results.append(err)
        elif result["case_id"] not in seen:
            unmatched.append(result["case_id"])
        else:
            results.append(result)
    return {
        "cases": cases, "results": results,
        "synthetic": synthetic,
        "data_label": ("SYNTHETIC sample data (not Erik's real posture)"
                       if synthetic else "operator-supplied data"),
        "invalid_cases": invalid,
        "invalid_results": invalid_results,
        "unmatched_result_case_ids": sorted(set(unmatched)),
        "coverage": {
            "case_rows": len(rows), "valid_cases": len(cases),
            "invalid_cases": len(invalid),
            "result_rows": len(result_rows), "valid_results": len(results),
            "invalid_results": len(invalid_results),
            "cases_missing_expected_telemetry":
                sum(1 for c in cases if not c["expected_telemetry"]),
            "cases_missing_expected_alert":
                sum(1 for c in cases if not c["expected_alert"]),
            "cases_missing_safety_notes":
                sum(1 for c in cases if not c["safety_notes"]),
            "cases_missing_tactic":
                sum(1 for c in cases if not c["tactic"]),
        },
    }


def latest_results(results):
    """Latest result per case (by run_date, then file order). Undated
    results sort before dated ones; ties keep the later row."""
    latest = {}
    for r in results:
        cur = latest.get(r["case_id"])
        if cur is None or (r["run_date"] or "") >= (cur["run_date"] or ""):
            latest[r["case_id"]] = r
    return latest


def append_record(register_path, kind, record):
    """Append a case or result to a register JSON file (created if absent).
    Validation happens before writing; invalid records are refused."""
    p = Path(register_path)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RegisterError(f"existing register is invalid JSON: {exc}")
        if isinstance(data, list):
            data = {"cases": data, "results": []}
    else:
        data = {"cases": [], "results": []}
    data.setdefault("cases", [])
    data.setdefault("results", [])
    if kind == "case":
        case, err = normalize_case(record)
        if err:
            raise RegisterError(err)
        if any(c.get("case_id") == case["case_id"] for c in data["cases"]
               if isinstance(c, dict)):
            raise RegisterError(f"{case['case_id']}: duplicate case_id")
        stored = {k: v for k, v in case.items()
                  if k not in ("missing_fields", "tactic_known")}
        data["cases"].append(stored)
        out = case
    elif kind == "result":
        result, err = normalize_result(record)
        if err:
            raise RegisterError(err)
        known = {c.get("case_id") for c in data["cases"]
                 if isinstance(c, dict)}
        if known and result["case_id"] not in known:
            raise RegisterError(
                f"{result['case_id']}: no such case in register "
                "(add the case first; result refused)")
        data["results"].append(result)
        out = result
    else:
        raise RegisterError(f"unknown record kind: {kind}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"written": str(p), "kind": kind, "record": out,
            "cases": len(data["cases"]), "results": len(data["results"])}
