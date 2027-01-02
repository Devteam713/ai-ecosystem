def detect_misuse(code):
    findings = []
    if "MODE_ECB" in code:
        findings.append("ecb_mode")
    return findings
