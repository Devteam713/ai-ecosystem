"""Tooling knowledge — maps finding types to standard tools.

Documentation only. This module executes NO third-party hacking tool:
the cyber agent implements its own checks in-repo (standard library
only) and, when it reports a finding, names the standard tool a human
analyst would typically use next, with its purpose and when to use
it. Tool names here are knowledge, not invocations.
"""

from __future__ import annotations

TOOL_MAP: dict[str, list[dict]] = {
    "possible_sql_injection": [
        {"name": "sqlmap", "purpose": "Automated SQL injection testing",
         "when_to_use": "After a possible injection signature, to confirm "
                        "and scope it against an authorized target."},
        {"name": "Burp Suite", "purpose": "Intercepting proxy / manual web testing",
         "when_to_use": "To inspect and replay requests manually."},
    ],
    "possible_reflected_xss": [
        {"name": "OWASP ZAP", "purpose": "Web application scanner with XSS checks",
         "when_to_use": "For a broader automated XSS sweep of an authorized app."},
        {"name": "Burp Suite", "purpose": "Intercepting proxy / manual web testing",
         "when_to_use": "To test reflection contexts manually."},
    ],
    "possible_csrf_gap": [
        {"name": "OWASP ZAP", "purpose": "Web application scanner",
         "when_to_use": "To scan forms for missing anti-CSRF tokens."},
    ],
    "open_port": [
        {"name": "Nmap", "purpose": "Port and service discovery",
         "when_to_use": "To map open ports and services on an authorized host."},
    ],
    "service_vulnerability": [
        {"name": "Nessus", "purpose": "Vulnerability scanner",
         "when_to_use": "For authenticated vulnerability scanning of authorized hosts."},
        {"name": "OpenVAS", "purpose": "Open-source vulnerability scanner",
         "when_to_use": "As an open alternative to commercial scanners."},
    ],
    "security_header": [
        {"name": "OWASP ZAP", "purpose": "Web application scanner",
         "when_to_use": "To verify header configuration across an app."},
        {"name": "securityheaders.com", "purpose": "Header checking service",
         "when_to_use": "For a quick public header report on an owned site."},
    ],
    "secret_in_code": [
        {"name": "gitleaks", "purpose": "Secret scanning in git history",
         "when_to_use": "To find committed secrets across a repository."},
        {"name": "truffleHog", "purpose": "Secret scanning",
         "when_to_use": "To verify no secrets remain in history."},
    ],
    "unsafe_code": [
        {"name": "Bandit", "purpose": "Python static security analysis",
         "when_to_use": "For a full static pass over a Python codebase."},
        {"name": "Semgrep", "purpose": "Static analysis with security rules",
         "when_to_use": "For pattern-based code security review."},
    ],
    "open_directory_listing": [
        {"name": "Nmap (http-enum)", "purpose": "Web enumeration scripts",
         "when_to_use": "To enumerate exposed paths on an authorized server."},
    ],
    "phishing_indicator": [
        {"name": "PhishTank / URLScan", "purpose": "URL reputation lookup",
         "when_to_use": "To check a suspicious URL against community reports."},
    ],
    "malware_indicator": [
        {"name": "VirusTotal", "purpose": "Multi-engine file hash lookup",
         "when_to_use": "To check a file hash against known samples (hash "
                        "only; do not upload sensitive files)."},
    ],
    "wireless_weakness": [
        {"name": "Aircrack-ng (audit use)", "purpose": "Wireless auditing suite",
         "when_to_use": "Only by an authorized auditor with proper hardware, "
                        "against their own network — never run by this agent."},
    ],
    "azure_posture": [
        {"name": "Microsoft Defender for Cloud", "purpose": "Cloud posture management",
         "when_to_use": "For continuous Azure posture recommendations."},
        {"name": "Prowler", "purpose": "Cloud security assessment",
         "when_to_use": "For point-in-time Azure/AWS posture checks."},
    ],
}


def tools_for_finding(finding_type: str) -> list[dict]:
    """Return the standard tool(s) for a finding type (knowledge only)."""
    tools = list(TOOL_MAP.get(finding_type, []))
    for tool in tools:
        tool["executed_by_agent"] = False
    return tools


def enrich_findings(findings) -> list[dict]:
    """Attach a ``suggested_tools`` list to each finding dict."""
    enriched = []
    for finding in findings or []:
        item = dict(finding)
        item["suggested_tools"] = tools_for_finding(
            str(finding.get("type") or finding.get("finding") or ""))
        enriched.append(item)
    return enriched
