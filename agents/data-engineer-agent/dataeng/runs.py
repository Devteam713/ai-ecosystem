"""ETL run log analysis: success/fail, duration, rows. Purely over the
run records supplied - no scheduler is queried."""
from __future__ import annotations

from .registry import parse_ts, unavailable

_OK = {"success", "succeeded", "ok", "passed"}
_FAIL = {"fail", "failed", "failure", "error"}


def _num(v):
    return float(v) if isinstance(v, (int, float)) \
        and not isinstance(v, bool) else None


def _stats(runs: list[dict]) -> dict:
    ok = [r for r in runs if str(r.get("status", "")).lower() in _OK]
    fail = [r for r in runs if str(r.get("status", "")).lower() in _FAIL]
    other = [r for r in runs if r not in ok and r not in fail]
    durations = [d for d in (_num(r.get("duration_s")) for r in runs)
                 if d is not None]
    rows_in = [d for d in (_num(r.get("rows_in")) for r in runs)
               if d is not None]
    rows_out = [d for d in (_num(r.get("rows_out")) for r in runs)
                if d is not None]
    decided = len(ok) + len(fail)
    return {
        "runs": len(runs),
        "success": len(ok),
        "fail": len(fail),
        "unknown_status": len(other),
        "success_rate_pct": (round(100.0 * len(ok) / decided, 2)
                             if decided else None),
        "avg_duration_s": (round(sum(durations) / len(durations), 2)
                           if durations else None),
        "max_duration_s": max(durations) if durations else None,
        "duration_records": len(durations),
        "total_rows_in": int(sum(rows_in)) if rows_in else None,
        "total_rows_out": int(sum(rows_out)) if rows_out else None,
        "row_count_records": {"rows_in": len(rows_in),
                              "rows_out": len(rows_out)},
    }


def run_log(reg, job: str | None = None) -> dict:
    if not reg.runs:
        return unavailable("no 'runs' section records in register")
    runs = reg.runs
    if job:
        runs = [r for r in runs if r.get("job") == job]
        if not runs:
            return unavailable(f"no run records for job '{job}'")
    by_job: dict[str, list[dict]] = {}
    for r in runs:
        by_job.setdefault(str(r.get("job") or "(unnamed)"), []).append(r)
    failures = []
    for r in runs:
        if str(r.get("status", "")).lower() in _FAIL:
            failures.append({
                "job": r.get("job"),
                "started_at": r.get("started_at"),
                "duration_s": _num(r.get("duration_s")),
                "error": r.get("error") or None,
            })
    failures.sort(key=lambda f: parse_ts(f["started_at"]) is None)
    latest = {}
    for name, job_runs in by_job.items():
        stamped = [(parse_ts(r.get("started_at")), r) for r in job_runs]
        stamped = [(t, r) for t, r in stamped if t is not None]
        if stamped:
            t, r = max(stamped, key=lambda x: x[0])
            latest[name] = {"started_at": t.isoformat(),
                            "status": r.get("status")}
        else:
            latest[name] = None  # no parseable timestamp: unavailable
    return {
        "available": True,
        "job_filter": job,
        "overall": _stats(runs),
        "by_job": {name: _stats(rs) for name, rs in sorted(by_job.items())},
        "latest_run_by_job": latest,
        "failures": failures,
        "note": "success rate excludes unknown-status runs; missing "
                "duration/row fields are counted, not filled in",
    }
