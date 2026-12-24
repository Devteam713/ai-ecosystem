"""Exposure inventory + prioritization over supplied asset records.

Priority score (0-100, stated formula, triage ordering only -- not a
risk quantification):
  exposure   internet-facing 40 | unknown 40 (fail-closed + flag)
             internal 15 | isolated-by-environment 5
  takeover   possible 30 | review 15          (heuristic, see risks.py)
  cert       expired 20 | <=14d 15 | <=30d 8 | unavailable 5
  service    sensitive service/port 10 (admin/vpn/rdp/ssh/db-like)
  ownership  no owner on record 5
Capped at 100. Every point is listed in the row's basis.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

from .risks import cert_flag, takeover_flag

_SENSITIVE_WORDS = ("admin", "vpn", "rdp", "ssh", "database", "db",
                    "mysql", "postgres", "mongo", "redis", "jenkins",
                    "grafana", "kibana", "phpmyadmin", "cpanel")
_SENSITIVE_PORTS = {22, 23, 3389, 3306, 5432, 27017, 6379, 9200, 5900}


def _exposure(row: dict) -> tuple[str, int, list]:
    facing = row.get("internet_facing")
    env = (row.get("environment") or "").lower()
    if facing is True:
        return "internet", 40, ["internet-facing +40"]
    if facing is False:
        if env in ("isolated", "air-gapped", "offline"):
            return "isolated", 5, ["isolated +5"]
        return "internal", 15, ["internal +15"]
    return ("unknown", 40,
            ["exposure unknown: ranked as internet-facing (fail-closed) "
             "+40"])


def score_row(row: dict, as_of: date) -> dict:
    exposure, score, basis = _exposure(row)
    flags = []
    if exposure == "unknown":
        flags.append("exposure_unavailable_fail_closed")
    takeover = takeover_flag(row)
    if takeover:
        points = 30 if takeover["level"] == "possible" else 15
        score += points
        basis.append(f"takeover-risk {takeover['level']} (heuristic) "
                     f"+{points}")
        flags.append(f"takeover_{takeover['level']}")
    cert = cert_flag(row, as_of)
    cert_points = {"expired": 20, "critical_14d": 15,
                   "warning_30d": 8, "unavailable": 5, "ok": 0}[cert["level"]]
    if cert_points:
        score += cert_points
        basis.append(f"cert {cert['level']} +{cert_points}")
    if cert["level"] in ("expired", "critical_14d", "warning_30d"):
        flags.append(f"cert_{cert['level']}")
    service = (row.get("service") or "").lower()
    if any(w in service for w in _SENSITIVE_WORDS) \
            or row.get("port") in _SENSITIVE_PORTS:
        score += 10
        basis.append("sensitive service/port +10")
        flags.append("sensitive_service")
    if not row.get("owner"):
        score += 5
        basis.append("no owner on record +5")
        flags.append("ownerless")
    return {
        "asset": row["asset"],
        "record_type": row.get("record_type"),
        "target": row.get("target"),
        "service": row.get("service"),
        "owner": row.get("owner"),
        "exposure": exposure,
        "port": row.get("port"),
        "score": min(score, 100),
        "basis": basis,
        "flags": flags,
    }


def inventory(rows: list, as_of: date) -> dict:
    scored = [score_row(r, as_of) for r in rows]
    by_exposure = Counter(s["exposure"] for s in scored)
    return {
        "as_of": as_of.isoformat(),
        "assets_total": len(rows),
        "by_exposure": dict(sorted(by_exposure.items())),
        "internet_facing": [s["asset"] for s in scored
                            if s["exposure"] == "internet"],
        "exposure_unknown": [s["asset"] for s in scored
                             if s["exposure"] == "unknown"],
        "ownerless": [s["asset"] for s in scored if not s["owner"]],
        "by_service": dict(sorted(Counter(
            s["service"] or "(unavailable)" for s in scored).items())),
        "by_owner": dict(sorted(Counter(
            s["owner"] or "(unavailable)" for s in scored).items())),
        "by_record_type": dict(sorted(Counter(
            s["record_type"] or "(unavailable)" for s in scored).items())),
    }


def priority_queue(rows: list, as_of: date) -> dict:
    scored = sorted((score_row(r, as_of) for r in rows),
                    key=lambda s: (-s["score"], s["asset"]))
    return {
        "as_of": as_of.isoformat(),
        "formula": "exposure (internet/unknown 40, internal 15, "
                   "isolated 5) + takeover heuristic (possible 30, "
                   "review 15) + cert (expired 20, <=14d 15, <=30d 8, "
                   "unavailable 5) + sensitive service/port 10 + "
                   "ownerless 5, capped at 100. Triage ordering, not a "
                   "risk quantification.",
        "queue": scored,
    }
