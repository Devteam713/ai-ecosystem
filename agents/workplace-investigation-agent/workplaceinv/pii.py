
"""PII masking for all output. Pattern-based safeguard, not a guarantee.
Names -> initials; emails, phone numbers and ID-like digit runs redacted."""
from __future__ import annotations
import re

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}")
_IDLIKE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{9,}\b")

def mask_name(v):
    if v is None or str(v).strip() == "":
        return None
    parts = str(v).strip().split()
    return " ".join(p[0].upper() + "***" for p in parts if p)

def mask_text(v):
    if v is None:
        return None
    s = str(v)
    s = _EMAIL.sub("[email masked]", s)
    s = _IDLIKE.sub("[id masked]", s)
    s = _PHONE.sub("[phone masked]", s)
    return s
