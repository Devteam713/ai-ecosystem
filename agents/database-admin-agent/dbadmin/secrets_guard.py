"""Secret-shape refusal guard. References only; secret-shaped input is
refused and never echoed."""
import re
class SecretRefused(ValueError): pass
_PATTERNS=[
 ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
 ("aws access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
 ("bearer token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{12,}")),
 ("credential assignment", re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|private[_-]?key)\s*[:=]\s*\S+")),
 ("known token prefix", re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})\b")),
]
def _long_token(s):
    for tok in re.split(r"\s+", s):
        if len(tok)>=32 and re.search(r"[A-Z]",tok) and re.search(r"[a-z]",tok) and re.search(r"[0-9]",tok) and re.fullmatch(r"[A-Za-z0-9._\-+/=]+",tok):
            return True
    return False
def scan_value(value, where="input"):
    if not isinstance(value,str): return value
    for kind,pat in _PATTERNS:
        if pat.search(value):
            raise SecretRefused(f"refused: secret-shaped value ({kind}) in {where}; references only, never secret values (value not shown)")
    if _long_token(value):
        raise SecretRefused(f"refused: secret-shaped value (long mixed-class token) in {where}; references only (value not shown)")
    return value
def scan_record(obj, where="record"):
    if isinstance(obj,str): scan_value(obj,where)
    elif isinstance(obj,dict):
        for k,v in obj.items():
            if str(k).lower() in {"password","secret","api_key","apikey","token","private_key","client_secret","access_token"} and v:
                raise SecretRefused(f"refused: secret field '{k}' in {where}; references only (value not shown)")
            scan_record(v,where)
    elif isinstance(obj,(list,tuple)):
        for v in obj: scan_record(v,where)
    return obj
