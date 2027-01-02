WEAK = ("RC4", "DES", "3DES", "NULL", "EXPORT", "MD5", "ANULL", "ADH")
OLD = {"SSLV3", "TLSV1", "TLSV1.0", "TLSV1.1", "TLS1.0", "TLS1.1"}
def audit_tls_config(config):
    findings = []
    version = str(config.get("min_tls_version", "")).upper().replace(" ", "")
    if version in OLD:
        findings.append("tls_version_too_old")
    if config.get("verify") is False:
        findings.append("cert_verify_disabled")
    if config.get("check_hostname") is False:
        findings.append("hostname_check_disabled")
    for cipher in config.get("ciphers", []) or []:
        upper = str(cipher).upper()
        # AES256-GCM etc. contain none of the weak markers as whole tokens;
        # DES check must not fire on ECDHE... use token split.
        tokens = upper.replace("-", " ").replace("_", " ").split()
        if any(w in tokens or (w in ("RC4", "EXPORT", "NULL") and w in upper) for w in WEAK):
            findings.append("weak_cipher")
            break
    return findings
