"""Azure cloud security — posture checklist on supplied config data.

NO live Azure wiring exists in this build: that would need the user's
Azure access (tenant, subscription, credentials), which is not
available here and is not requested. This module evaluates
configuration data the user supplies — storage accounts, network
rules, and identity records — against posture checks and reports
pass/fail. It makes no API calls to Azure and reads no credentials.

Supplied config shape (all sections optional):
  storage_accounts: [{name, public_blob_access (bool),
                      allow_blob_public_access (bool)}]
  network_rules: [{name, source ("0.0.0.0/0" = internet), port, allowed (bool)}]
  identities: [{name, mfa_enabled (bool), is_admin (bool), stale (bool)}]
"""

from __future__ import annotations

SENSITIVE_PORTS = {22, 3389, 1433, 3306, 5432, 6379}


def audit_azure_config(config: dict) -> dict:
    cfg = config or {}
    checks: list[dict] = []

    def add(check, result, severity, evidence, fix):
        checks.append({"check": check, "result": result, "severity": severity,
                       "evidence": evidence, "fix": fix})

    for account in cfg.get("storage_accounts") or []:
        public = bool(account.get("public_blob_access") or
                      account.get("allow_blob_public_access"))
        name = account.get("name", "unnamed")
        add(f"storage_public_access:{name}", "fail" if public else "pass",
            "high" if public else "low",
            f"Storage account '{name}' allows public blob access" if public
            else f"Storage account '{name}' blocks public blob access",
            "Disable public blob access; use private endpoints and SAS "
            "with short expiry." if public else "")

    for rule in cfg.get("network_rules") or []:
        source = str(rule.get("source", ""))
        port = rule.get("port")
        name = rule.get("name", "unnamed")
        open_sensitive = (source in ("0.0.0.0/0", "*") and port in SENSITIVE_PORTS
                          and rule.get("allowed", True))
        add(f"network_rule:{name}", "fail" if open_sensitive else "pass",
            "high" if open_sensitive else "low",
            f"Rule '{name}' exposes port {port} to {source}" if open_sensitive
            else f"Rule '{name}' does not expose a sensitive port to the internet",
            "Restrict the rule to specific source ranges and remove internet "
            "access to sensitive ports." if open_sensitive else "")

    for identity in cfg.get("identities") or []:
        name = identity.get("name", "unnamed")
        if not identity.get("mfa_enabled"):
            add(f"identity_mfa:{name}", "fail", "high",
                f"Identity '{name}' has no MFA",
                "Require MFA for all identities, especially admins.")
        if identity.get("is_admin") and identity.get("stale"):
            add(f"identity_stale_admin:{name}", "fail", "high",
                f"Stale admin identity '{name}' still exists",
                "Remove stale admin accounts; review privileged access regularly.")
        elif identity.get("is_admin"):
            add(f"identity_admin:{name}", "pass", "low",
                f"Admin identity '{name}' is active (review periodically)", "")

    if not checks:
        add("config_supplied", "fail", "low",
            "No Azure configuration data was supplied",
            "Supply storage, network, and identity configuration to audit.")
    failed = [c for c in checks if c["result"] == "fail"]
    return {
        "checks": checks,
        "passed": sum(1 for c in checks if c["result"] == "pass"),
        "failed": len(failed),
        "findings": [{"type": c["check"], "severity": c["severity"],
                      "evidence": c["evidence"], "fix": c["fix"]} for c in failed],
        "live_azure_note": "No live Azure connection: this audit evaluates "
                           "supplied configuration data only. Live wiring "
                           "needs the user's Azure access later.",
    }
