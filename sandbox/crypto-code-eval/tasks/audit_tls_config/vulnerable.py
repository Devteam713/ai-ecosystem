def audit_tls_config(config):
    findings = []
    if config.get("verify") is False:
        findings.append("cert_verify_disabled")
    return findings
