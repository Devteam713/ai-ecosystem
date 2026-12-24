
"""PII masking for all output. Pattern-based safeguard, not a guarantee.
Emails, phone numbers and ID-like digit runs redacted from supplied text."""
from __future__ import annotations
import re

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}")
_IDLIKE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{9,}\b")

def mask_text(v):
    if v is None:
        return None
    s = str(v)
    s = _EMAIL.sub("[email masked]", s)
    s = _IDLIKE.sub("[id masked]", s)
    s = _PHONE.sub("[phone masked]", s)
    return s
