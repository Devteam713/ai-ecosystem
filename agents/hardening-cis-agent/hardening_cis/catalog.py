"""Built-in hardening benchmark checklist catalog.

Original, paraphrased generic controls in the spirit of CIS-style
benchmarks -- NOT verbatim CIS Benchmark text, and not affiliated with
or endorsed by CIS. Control IDs are this agent's own (HC-*). Each
control: id, title, category, severity, check description (what a
supplied config-check result is asserting), and defensive remediation
guidance for the owner to apply in their own change process. This
agent applies no changes and runs no checks itself.
"""
from __future__ import annotations

# (id, title, category, severity, check, remediation)
_ROWS = [
    ("HC-1.1", "Unused local accounts disabled or removed", "account_policy", "high",
     "Supplied account inventory shows no enabled local accounts that have no owner or recent legitimate use.",
     "Disable or remove unowned accounts through the owner's change process; document service accounts."),
    ("HC-1.2", "Default vendor accounts renamed or disabled", "account_policy", "critical",
     "No enabled account still uses a vendor-default name with default or unchanged credentials.",
     "Disable/rename default accounts and rotate any default credential on Erik's own systems."),
    ("HC-1.3", "Administrative membership is minimal and reviewed", "account_policy", "high",
     "Members of administrative groups are named individuals with a current business need.",
     "Remove stale administrators; review membership on a schedule."),
    ("HC-2.1", "Minimum password length enforced", "authentication", "high",
     "Password policy requires a length of at least 14 characters where passwords are used.",
     "Raise the minimum length in the owner's identity policy; prefer passphrases/MFA."),
    ("HC-2.2", "Multi-factor authentication for remote and admin access", "authentication", "critical",
     "Remote access and administrative sign-in require a second factor.",
     "Enable MFA for remote/admin paths on Erik's own systems before relying on them."),
    ("HC-2.3", "Account lockout or throttling on repeated failures", "authentication", "medium",
     "Repeated failed sign-ins trigger lockout, delay, or alerting.",
     "Configure throttling/lockout and alerting in the owner's identity settings."),
    ("HC-3.1", "Security audit logging enabled", "audit_logging", "high",
     "Authentication, privilege-use, and policy-change events are logged.",
     "Enable the relevant audit categories on the owner's systems."),
    ("HC-3.2", "Logs forwarded off-host or protected from local tampering", "audit_logging", "high",
     "Security logs are copied to a separate store or otherwise protected from local deletion.",
     "Forward logs to Erik's own log store; restrict who can purge them."),
    ("HC-3.3", "Log retention period defined and met", "audit_logging", "medium",
     "Retained security logs cover the owner's stated retention window.",
     "Set retention/rotation so the stated window is actually covered."),
    ("HC-4.1", "Unused network services disabled", "network_services", "high",
     "Listening services match an approved list for the host's role; nothing unexplained is listening.",
     "Disable unneeded services on the owner's host; re-check with Erik's own tooling."),
    ("HC-4.2", "Host firewall enabled with default-deny inbound", "network_services", "critical",
     "Host firewall is on and unsolicited inbound traffic is denied by default.",
     "Enable the host firewall and allow only documented ports for the host's role."),
    ("HC-4.3", "Legacy cleartext management protocols disabled", "network_services", "high",
     "Cleartext management/file protocols (e.g. Telnet, FTP, SMBv1-class) are not offered.",
     "Disable legacy cleartext protocols; use the encrypted equivalents the owner supports."),
    ("HC-5.1", "Sensitive system files restricted to administrators", "filesystem_permissions", "high",
     "Credential stores and security configuration files are readable only by privileged accounts.",
     "Tighten file permissions on the owner's host; verify no world-readable secrets."),
    ("HC-5.2", "World-writable directories reviewed and justified", "filesystem_permissions", "medium",
     "Directories writable by everyone are limited to documented, monitored locations.",
     "Remove unjustified world-writable permissions; monitor the exceptions."),
    ("HC-5.3", "Executable locations not writable by standard users", "filesystem_permissions", "high",
     "Standard users cannot write to directories from which privileged code runs.",
     "Fix ownership/permissions on program and startup locations."),
    ("HC-6.1", "Operating system within vendor support", "patching_updates", "critical",
     "The OS release still receives vendor security updates.",
     "Plan upgrade/replacement of end-of-support systems; isolate until then."),
    ("HC-6.2", "Security updates applied within owner SLA", "patching_updates", "high",
     "Available security updates are no older than the owner's stated patch window.",
     "Apply pending security updates in the owner's maintenance window."),
    ("HC-6.3", "Automatic update checking enabled or scheduled", "patching_updates", "medium",
     "The host checks for updates automatically or on a documented schedule.",
     "Enable update checks so new fixes are not missed."),
    ("HC-7.1", "Disk encryption enabled on endpoints and servers with sensitive data", "cryptography", "high",
     "Volumes holding sensitive data are encrypted at rest with managed keys.",
     "Enable full-disk/volume encryption with keys escrowed by the owner."),
    ("HC-7.2", "Weak TLS versions and ciphers disabled on services", "cryptography", "high",
     "TLS services refuse protocol versions below TLS 1.2 and known-weak ciphers.",
     "Restrict TLS configuration on Erik's own services to modern versions/ciphers."),
    ("HC-7.3", "Certificates valid, in date, and from expected issuers", "cryptography", "medium",
     "Service certificates are unexpired and issued by an authority the owner expects.",
     "Renew/replace expired or unexpected certificates on the owner's services."),
    ("HC-8.1", "Remote desktop / shell access restricted to named sources", "remote_access", "critical",
     "Remote administration is reachable only from documented management sources, not the whole internet.",
     "Restrict remote-admin reachability to Erik's management sources/VPN."),
    ("HC-8.2", "Remote access sessions time out when idle", "remote_access", "medium",
     "Idle remote sessions disconnect or lock after a defined period.",
     "Set idle-session timeout/lock in the owner's remote-access settings."),
    ("HC-8.3", "Screen lock enforced on interactive sessions", "remote_access", "medium",
     "Interactive sessions lock automatically after a short idle period.",
     "Enforce automatic screen lock via the owner's policy."),
    ("HC-9.1", "Endpoint anti-malware present and reporting healthy", "malware_defense", "high",
     "Anti-malware/EDR agent is installed, enabled, and reporting to its console.",
     "Repair or reinstall the owner's endpoint protection; confirm it reports."),
    ("HC-9.2", "Anti-malware definitions/signatures current", "malware_defense", "medium",
     "Protection content is within the owner's freshness window.",
     "Restore definition updates; investigate hosts that stop updating."),
    ("HC-9.3", "Removable-media autorun disabled", "malware_defense", "low",
     "Inserting removable media does not automatically execute code.",
     "Disable autorun/autoplay execution in the owner's policy."),
]

CATALOG = [
    {"control_id": r[0], "title": r[1], "category": r[2], "severity": r[3],
     "check": r[4], "remediation": r[5]}
    for r in _ROWS
]
BY_ID = {c["control_id"]: c for c in CATALOG}
CATEGORIES = sorted({c["category"] for c in CATALOG})
SEVERITIES = ("critical", "high", "medium", "low")
SEVERITY_WEIGHT = {"critical": 4, "high": 3, "medium": 2, "low": 1}


def catalog(category: str | None = None,
            severity: str | None = None) -> dict:
    rows = [c for c in CATALOG
            if (not category or c["category"] == category)
            and (not severity or c["severity"] == severity)]
    return {
        "catalog": "hardening-cis built-in checklist (paraphrased generic "
                   "controls, HC-* ids; not verbatim CIS text)",
        "control_count": len(rows),
        "categories": CATEGORIES,
        "controls": rows,
    }
