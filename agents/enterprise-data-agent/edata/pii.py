"""PII *shape* detection. Flags patterns, never exports raw values.

Detection is shape-based (regex + Luhn for cards): a match means "looks
like", not "is verified personal data". Reports carry counts and masked
samples only.
"""
from __future__ import annotations

import re

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
# Phone requires separators / country code / parens, so plain numeric ids
# do not flag.
PHONE = re.compile(
    r"(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}\b")
CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")

PATTERNS = {"email": EMAIL, "ssn": SSN, "phone": PHONE}  # card handled w/ Luhn


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def _cards(text: str) -> list[str]:
    out = []
    for m in CARD_CANDIDATE.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19 and _luhn(digits):
            out.append(m.group())
    return out


def find_pii(value) -> dict[str, list[str]]:
    """{type: [raw matches]} — internal only; callers must mask before output."""
    if value is None:
        return {}
    text = str(value)
    found = {}
    for kind, pat in PATTERNS.items():
        hits = pat.findall(text)
        # SSN shape is also a phone-ish 3-2-4; PHONE needs 3-3-4 so no overlap.
        if hits:
            found[kind] = hits
    cards = _cards(text)
    if cards:
        found["card"] = cards
    return found


def mask_value(kind: str, raw: str) -> str:
    raw = str(raw)
    if kind == "email" and "@" in raw:
        local, domain = raw.split("@", 1)
        return f"{local[:1]}***@{domain}"
    digits = re.sub(r"\D", "", raw)
    if kind == "ssn":
        return f"***-**-{digits[-4:]}" if len(digits) >= 4 else "***"
    if kind == "card":
        return f"**** **** **** {digits[-4:]}" if len(digits) >= 4 else "****"
    if kind == "phone":
        return f"***-***-{digits[-4:]}" if len(digits) >= 4 else "***"
    return "***"


def mask_text(value) -> str:
    """Replace every PII-shaped substring with its masked form."""
    if value is None:
        return ""
    text = str(value)
    for raw in _cards(text):
        text = text.replace(raw, mask_value("card", raw))
    for kind, pat in PATTERNS.items():
        text = pat.sub(lambda m, k=kind: mask_value(k, m.group()), text)
    return text


def scan_column(values) -> dict:
    """Per-column PII summary: counts + up to 3 masked samples per type."""
    counts: dict[str, int] = {}
    samples: dict[str, list[str]] = {}
    rows_flagged = 0
    for v in values:
        found = find_pii(v)
        if found:
            rows_flagged += 1
        for kind, hits in found.items():
            counts[kind] = counts.get(kind, 0) + len(hits)
            bucket = samples.setdefault(kind, [])
            for hit in hits:
                masked = mask_value(kind, hit)
                if masked not in bucket and len(bucket) < 3:
                    bucket.append(masked)
    return {"flagged": bool(counts), "counts": counts,
            "rows_flagged": rows_flagged, "masked_samples": samples}
