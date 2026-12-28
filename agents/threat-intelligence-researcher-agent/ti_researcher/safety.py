"""Secret-shape refusal. Values are never echoed; only a category."""
from __future__ import annotations
import re
_PATTERNS=[
 ("private_key_block",re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
 ("aws_access_key",re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
 ("github_token",re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
 ("api_key_prefix",re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}\b")),
 ("slack_token",re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
 ("jwt",re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
 ("bearer_token",re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}")),
 ("credential_assignment",re.compile(r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|private[_-]?key|client[_-]?secret)\s*[:=]\s*\S+")),
]
_FIELD=re.compile(r"(?i)(password|passwd|secret|api[_-]?key|access[_-]?token|private[_-]?key|credential|seed[_-]?phrase|mnemonic)")
def secret_shape(value):
    if not isinstance(value,str) or not value: return None
    for name,pat in _PATTERNS:
        if pat.search(value): return name
    return None
def scan(obj):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if _FIELD.search(str(k)) and v not in (None,""): return "secret_named_field"
            c=scan(v)
            if c: return c
    elif isinstance(obj,list):
        for v in obj:
            c=scan(v)
            if c: return c
    else:
        return secret_shape(obj if isinstance(obj,str) else None)
    return None
def clean_records(records):
    kept=[]; refused=[]
    for r in records:
        c=scan(r)
        if c: refused.append(c)
        else: kept.append(r)
    return kept,refused
