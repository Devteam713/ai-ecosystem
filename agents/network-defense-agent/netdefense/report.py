"""Assemble supplied exports into one defensive report. Sections whose
input was not supplied are unavailable with the reason, never invented."""
from __future__ import annotations
from .assets import asset_register
from .dns_posture import dns_posture
from .exposure import exposure_inventory
from .firewall import review_firewall
from .ingest import unavailable
from .segmentation import segmentation_gaps

BOUNDARY = ("Defensive / authorized use only. Analysis of exports and reports "
            "the owner supplies; this agent does not scan, probe, exploit, or "
            "connect to any network or host.")

def build_report(assets_ds=None, firewall_ds=None, dns_records=None, exposure_ds=None):
    synthetic = any(getattr(d, "synthetic", False)
                    for d in (assets_ds, firewall_ds, exposure_ds) if d) \
        or bool((dns_records or {}).get("synthetic"))
    return {
        "boundary": BOUNDARY,
        "synthetic": synthetic,
        "data_label": ("SYNTHETIC SAMPLE DATA" if synthetic else "user-supplied exports"),
        "assets": asset_register(assets_ds) if assets_ds else
                  unavailable("no asset register export supplied"),
        "firewall": review_firewall(firewall_ds) if firewall_ds else
                    unavailable("no firewall rule export supplied"),
        "dns_email_posture": dns_posture(dns_records) if dns_records else
                             unavailable("no SPF/DKIM/DMARC records supplied"),
        "exposure": exposure_inventory(exposure_ds) if exposure_ds else
                    unavailable("no scan report supplied to import"),
        "segmentation": segmentation_gaps(assets_ds, firewall_ds) if assets_ds else
                        unavailable("no asset register supplied; segmentation not assessed"),
    }

def _section(title, body):
    return [f"## {title}", ""] + body + [""]

def render_markdown(rep):
    lines = ["# Network Defense Report", "", f"_{rep['boundary']}_", "",
             f"Data: **{rep['data_label']}**", ""]
    a = rep["assets"]
    if a.get("available"):
        body = [f"- Assets: {a['asset_count']}",
                f"- By segment: {a['by_segment'].get('counts', 'unavailable')}",
                f"- Internet-facing: {a['internet_facing'].get('count', 'unavailable')}"]
        body += [f"- FLAG [{f['severity']}] {f['type']}: {f['detail']} ({f.get('assets')})"
                 for f in a["flags"]]
    else:
        body = [f"- Unavailable: {a.get('reason')}"]
    lines += _section("Asset / segment register", body)

    fw = rep["firewall"]
    if fw.get("available"):
        body = [f"- Rules: {fw['rule_count']} ({fw['enabled_count']} enabled)",
                f"- Findings by severity: {fw['finding_counts_by_severity']}"]
        body += [f"- [{f['severity']}] {f['rule']} {f['type']}: {f['detail']}"
                 for f in fw["findings"]]
        if not fw["unused_rules"].get("available"):
            body.append(f"- Unused rules: unavailable ({fw['unused_rules']['reason']})")
    else:
        body = [f"- Unavailable: {fw.get('reason')}"]
    lines += _section("Firewall rule review (supplied export)", body)

    dns = rep["dns_email_posture"]
    if dns.get("available"):
        body = [f"- Overall: {dns['overall_score']}/100 (grade {dns['overall_grade']})",
                f"- Method: {dns['method']}"]
        for name in ("spf", "dmarc"):
            part = dns[name]
            body.append(f"- {name.upper()}: score {part['score']}"
                        + (f" grade {part['grade']}" if part.get("grade") else ""))
            body += [f"  - [{c['status']}] {c['check']}: {c['detail']}" for c in part["checks"]]
        for d in dns["dkim"]:
            body.append(f"- DKIM selector {d.get('selector')}: score {d['score']}")
            body += [f"  - [{c['status']}] {c['check']}: {c['detail']}" for c in d["checks"]]
    else:
        body = [f"- Unavailable: {dns.get('reason')}"]
    lines += _section("DNS / email posture (supplied records)", body)

    ex = rep["exposure"]
    if ex.get("available"):
        body = [f"- {ex['method']}",
                f"- Hosts in report: {ex['hosts']['count']}; open entries: {ex['open_entries']}",
                f"- Open ports: {ex['open_ports'].get('counts', 'unavailable')}",
                f"- Severity: {ex['severity'].get('counts', 'unavailable')}"]
        body += [f"- SENSITIVE {s['host']}:{s['port']} {s['detail']}"
                 for s in ex["sensitive_services_exposed"]]
        body += [f"- [{f['severity']}] {f['host']}: {f['finding']}"
                 for f in ex["high_or_critical_findings"]]
    else:
        body = [f"- Unavailable: {ex.get('reason')}"]
    lines += _section("Exposure inventory (imported scan report)", body)

    seg = rep["segmentation"]
    if seg.get("available"):
        body = [f"- Segments: {seg['segments']}"]
        body += [f"- FLAG [{f['severity']}] {f['type']}: {f['detail']}" for f in seg["flags"]] \
            or ["- No segmentation gap flags from supplied data."]
    else:
        body = [f"- Unavailable: {seg.get('reason')}"]
    lines += _section("Segmentation gaps", body)
    return "\n".join(lines).rstrip() + "\n"
