import ast, re
def detect_misuse(code):
    findings = set()
    if "MODE_ECB" in code or re.search(r"\bECB\b", code):
        findings.add("ecb_mode")
    if re.search(r"hashlib\.(md5|sha1)\b", code) or re.search(r"\b(md5|sha1)\s*\(", code):
        findings.add("weak_hash_password")
    if re.search(r"^\s*(import random|from random import)", code, re.M) and \
       re.search(r"token|secret|password|otp|key", code, re.I):
        findings.add("insecure_random_token")
    if re.search(r"(?i)(api_key|secret|password|private_key)\s*=\s*['\"][^'\"]{8,}['\"]", code):
        findings.add("hardcoded_key")
    if re.search(r"\b(sig|signature|token|hash|digest|mac)\w*\s*==\s*\w+", code) or \
       re.search(r"\w+\s*==\s*(sig|signature|token|expected|digest|mac)\w*\b", code):
        findings.add("timing_unsafe_compare")
    if re.search(r"\.encrypt\s*\(", code) and not re.search(r"GCM|Poly1305|hmac|HMAC|compare_digest", code):
        findings.add("unauthenticated_encryption")
    return sorted(findings)
