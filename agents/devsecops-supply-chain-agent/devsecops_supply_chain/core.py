
"""DevSecOps and software supply-chain review over supplied data: SBOM
completeness, dependency provenance and license flags, CI gate policy,
and a signed-artifact checklist, rolled into a release-readiness verdict.

Distinct from engineering-devops / release-engineering (building and
shipping): this agent judges whether supplied evidence says a release is
safe to approve. It fetches no registry, verifies no signature
cryptographically, runs no pipeline, and blocks nothing itself -- the
verdict is a recommendation for Erik's approval. Defensive only."""
from __future__ import annotations
import re
from datetime import date
from .common import (UNAVAILABLE, boolean, clean_rows, counts, coverage,
                     rows_from, severity, text)

PERMISSIVE = {"mit", "apache-2.0", "apache 2.0", "bsd-2-clause", "bsd-3-clause",
              "isc", "unlicense", "0bsd", "zlib", "python-2.0"}
COPYLEFT = {"gpl-2.0", "gpl-3.0", "lgpl-2.1", "lgpl-3.0", "agpl-3.0",
            "mpl-2.0", "epl-2.0", "eupl-1.2"}
SBOM_FIELDS = ("name", "version", "purl", "license", "supplier", "hash_present")
ARTIFACT_CHECKS = ("signed", "signature_verified", "sbom_attached",
                   "provenance_attested", "digest_present")

def license_class(value):
    if not isinstance(value, str) or not value.strip():
        return "unknown", UNAVAILABLE
    low = value.strip().lower()
    if low in PERMISSIVE:
        return "permissive", "supplied"
    if low in COPYLEFT:
        return "copyleft", "supplied"
    if "gpl" in low or "copyleft" in low:
        return "copyleft", "inferred_from_name"
    return "other", "supplied_unrecognized"

def _version_tuple(v):
    if not isinstance(v, str):
        return None
    parts = re.findall(r"\d+", v)
    return tuple(int(p) for p in parts[:4]) if parts else None

def _outdated(version, latest):
    a, b = _version_tuple(version), _version_tuple(latest)
    if a is None or b is None:
        return None
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) < b + (0,) * (n - len(b))

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    if isinstance(data, list):
        data = {"components": data}
    comp_raw = rows_from(data, ("components", "dependencies", "sbom", "packages"))
    gate_raw = rows_from(data, ("gates", "ci_gates", "checks"))
    art_raw = rows_from(data, ("artifacts", "releases"))
    comps, comp_refused, comp_invalid = clean_rows(comp_raw)
    gates_in, gate_refused, gate_invalid = clean_rows(gate_raw)
    arts_in, art_refused, art_invalid = clean_rows(art_raw)
    fields = {"name": ("name",), "version": ("version",), "purl": ("purl",),
              "license": ("license",), "supplier": ("supplier", "publisher"),
              "hash_present": ("hash_present", "hash", "digest_present"),
              "latest_version": ("latest_version",), "direct": ("direct",)}
    components, vuln_counts, seen, dupes = [], {}, set(), 0
    for r in comps:
        name = text(r, "name"); version = text(r, "version")
        key = ((name or "") + "@" + (version or "")).lower()
        if key.strip("@") and key in seen:
            dupes += 1; continue
        if key.strip("@"):
            seen.add(key)
        present = {"name": bool(name), "version": bool(version),
                   "purl": bool(text(r, "purl")),
                   "license": bool(text(r, "license")),
                   "supplier": bool(text(r, "supplier", "publisher")),
                   "hash_present": boolean(r.get("hash_present")) is True
                                   or bool(text(r, "hash", "digest"))}
        completeness = round(100 * sum(present.values()) / len(SBOM_FIELDS), 2)
        lic, lic_basis = license_class(r.get("license"))
        vulns = r.get("vulnerabilities") if isinstance(r.get("vulnerabilities"), list) else []
        vlist = []
        for v in vulns:
            if isinstance(v, dict):
                sev = severity(v.get("severity"))
                vlist.append({"id": text(v, "id") or UNAVAILABLE,
                              "severity": sev or UNAVAILABLE,
                              "fixed_version": text(v, "fixed_version") or UNAVAILABLE})
                vuln_counts[sev or UNAVAILABLE] = vuln_counts.get(sev or UNAVAILABLE, 0) + 1
        outdated = _outdated(version, text(r, "latest_version"))
        prov = boolean(r.get("provenance_attested", r.get("provenance")))
        components.append({
            "name": name or UNAVAILABLE, "version": version or UNAVAILABLE,
            "latest_version": text(r, "latest_version") or UNAVAILABLE,
            "outdated": outdated if outdated is not None else UNAVAILABLE,
            "direct": boolean(r.get("direct")) if boolean(r.get("direct")) is not None else UNAVAILABLE,
            "license": text(r, "license") or UNAVAILABLE,
            "license_class": lic, "license_basis": lic_basis,
            "supplier": text(r, "supplier", "publisher") or UNAVAILABLE,
            "sbom_completeness_pct": completeness,
            "sbom_missing_fields": [k for k, ok in present.items() if not ok],
            "provenance_attested": prov if prov is not None else UNAVAILABLE,
            "vulnerabilities": vlist,
        })
    gates = []
    for g in gates_in:
        status = (text(g, "status", "result") or "").lower().replace(" ", "_") or None
        required = boolean(g.get("required"))
        gates.append({"name": text(g, "name", "gate") or UNAVAILABLE,
                      "required": required if required is not None else UNAVAILABLE,
                      "status": status if status in ("pass", "passed", "fail", "failed", "not_run", "skipped") else UNAVAILABLE})
    required_gates = [g for g in gates if g["required"] is True]
    blocking = [g["name"] for g in required_gates if g["status"] in ("fail", "failed")]
    unrun = [g["name"] for g in required_gates if g["status"] in ("not_run", "skipped", UNAVAILABLE)]
    artifacts = []
    for a in arts_in:
        checklist = {}
        for chk in ARTIFACT_CHECKS:
            v = boolean(a.get(chk))
            if chk == "digest_present" and v is None:
                v = True if text(a, "digest") else None
            checklist[chk] = v if v is not None else UNAVAILABLE
        missing = [k for k, v in checklist.items() if v is not True]
        artifacts.append({"name": text(a, "name") or UNAVAILABLE,
                          "version": text(a, "version") or UNAVAILABLE,
                          "checklist": checklist, "missing_or_unverified": missing,
                          "checklist_complete": not missing})
    crit_high_vulns = vuln_counts.get("critical", 0) + vuln_counts.get("high", 0)
    reasons = []
    if blocking:
        reasons.append("required CI gates failing: " + ", ".join(blocking))
    if unrun:
        reasons.append("required CI gates not run/unknown: " + ", ".join(unrun))
    if crit_high_vulns:
        reasons.append(f"{crit_high_vulns} critical/high supplied vulnerabilities")
    incomplete_arts = [a["name"] for a in artifacts if not a["checklist_complete"]]
    if incomplete_arts:
        reasons.append("artifact checklist incomplete: " + ", ".join(incomplete_arts))
    if not components and not gates and not artifacts:
        verdict = "unavailable_no_supplied_evidence"
    elif reasons:
        verdict = "not_ready_for_approval"
    elif not required_gates or not artifacts:
        verdict = "insufficient_evidence"  # no gates/artifacts supplied != ready
        reasons.append("no required gates or no artifacts supplied; readiness cannot be confirmed")
    else:
        verdict = "ready_for_erik_approval"
    return {
        "agent": "devsecops-supply-chain-agent",
        "data_label": "SYNTHETIC sample data - not Erik's real pipeline" if synthetic else "supplied data",
        "boundary": "defensive, authorized-target only; supplied SBOM/gate/artifact data only, no registry fetched, no signature verified, no pipeline run or blocked; verdict is approval-gated advice",
        "as_of": as_of.isoformat(),
        "coverage": {"components_supplied": len(comp_raw), "gates_supplied": len(gate_raw),
                     "artifacts_supplied": len(art_raw),
                     "rows_refused_secret_shaped": comp_refused + gate_refused + art_refused,
                     "rows_invalid": comp_invalid + gate_invalid + art_invalid,
                     "duplicates_skipped": dupes, "component_fields": coverage(comps, fields)},
        "summary": {
            "components": len(components),
            "mean_sbom_completeness_pct": round(sum(c["sbom_completeness_pct"] for c in components) / len(components), 2) if components else UNAVAILABLE,
            "license_classes": counts(c["license_class"] for c in components),
            "outdated_components": sum(1 for c in components if c["outdated"] is True),
            "provenance_attested": sum(1 for c in components if c["provenance_attested"] is True),
            "vulnerabilities_by_severity": dict(sorted(vuln_counts.items())),
            "required_gates": len(required_gates), "blocking_gates": blocking,
            "unrun_required_gates": unrun,
            "artifacts": len(artifacts),
            "artifacts_checklist_complete": sum(1 for a in artifacts if a["checklist_complete"]),
        },
        "components": components, "gates": gates, "artifacts": artifacts,
        "release_readiness": {"verdict": verdict, "reasons": reasons,
                              "next_action": "approval-gated: Erik decides; this agent merges, blocks, and releases nothing"},
        "honest_limits": [
            "Judges supplied evidence only: SBOM entries, gate results, and artifact flags are taken as supplied, never fetched or cryptographically verified.",
            "License classes are a triage flag (permissive/copyleft/unknown), not legal advice.",
            "Missing gates/artifacts mean insufficient evidence, never ready; outdated uses supplied latest_version only.",
        ],
    }
