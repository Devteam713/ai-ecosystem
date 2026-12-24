"""Exposure surface inventory imported from Erik's OWN scan reports.

Imports a JSON/CSV report he already produced with his own tooling and
summarizes it. This module never scans, probes, or connects to anything.
"""
from __future__ import annotations
from collections import Counter
from .firewall import SENSITIVE_PORTS
from .ingest import unavailable

SEV_ORDER = ["critical", "high", "medium", "low", "info", "unknown"]

def exposure_inventory(ds):
    if not ds.has("host"):
        return {"available": False, "reason": "no host/ip column in supplied report",
                "coverage": ds.coverage()}
    rows = ds.rows
    open_rows = [r for r in rows
                 if str(r.get("state", "open")).strip().lower() in ("open", "open|filtered", "")]
    hosts = Counter(str(r["host"]) for r in open_rows)
    ports = Counter()
    sensitive = []
    for r in open_rows:
        try: port = int(float(str(r.get("port", "")).strip()))
        except ValueError: continue
        ports[port] += 1
        if port in SENSITIVE_PORTS:
            sensitive.append({"host": str(r["host"]), "port": port,
                              "service": r.get("service", SENSITIVE_PORTS[port]),
                              "detail": f"{SENSITIVE_PORTS[port]} exposed in supplied report; confirm it is intended and restricted"})
    if ds.has("severity"):
        sev = Counter(str(r.get("severity", "unknown")).strip().lower() or "unknown"
                      for r in rows)
        sev_out = {"available": True,
                   "counts": {s: sev[s] for s in SEV_ORDER if sev.get(s)} |
                             {k: v for k, v in sev.items() if k not in SEV_ORDER}}
    else:
        sev_out = unavailable("no severity column in supplied report")
    findings = []
    if ds.has("finding"):
        for r in rows:
            if str(r.get("severity", "")).strip().lower() in ("critical", "high"):
                findings.append({"host": str(r["host"]), "finding": r.get("finding"),
                                 "severity": str(r["severity"]).lower(),
                                 "cve": r.get("cve") or unavailable("no CVE in report row")})
    return {"available": True, "coverage": ds.coverage(),
            "method": "imported from supplied scan report only; nothing was scanned",
            "rows": len(rows), "open_entries": len(open_rows),
            "hosts": {"count": len(hosts), "open_entries_by_host": dict(hosts.most_common())},
            "open_ports": ({"available": True,
                            "counts": {str(p): c for p, c in ports.most_common()}}
                           if ds.has("port") else unavailable("no port column supplied")),
            "sensitive_services_exposed": sensitive,
            "severity": sev_out,
            "high_or_critical_findings": findings}
