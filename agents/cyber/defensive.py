"""Defensive analysis only: phishing indicators and malware indicators.

This module NEVER creates phishing campaigns, pretexts, or malware.
It analyzes material the user supplies:

- ``analyze_message``: a suspicious message / URL, checked for
  mismatched sender vs link domains, lookalike / punycode domains,
  IP-literal URLs, URL shorteners, urgent-language flags, and risky
  attachment types. The verdict is phrased as indicators present,
  never as a confirmed verdict about the sender's intent.
- ``analyze_file_bytes``: a supplied file's bytes, hashed with
  hashlib (MD5 / SHA-1 / SHA-256), typed by magic bytes, scanned for
  printable strings, and matched against a small in-repo indicator
  list. Matching a string is an indicator, not proof of malware.

Local-only: no network access, no authorization entry needed.
"""

from __future__ import annotations

import hashlib
import re
import urllib.parse

URGENT_WORDS = (
    "urgent", "immediately", "act now", "verify now", "account suspended",
    "suspended", "locked out", "expire", "expires today", "final warning",
    "confirm your password", "click here to verify",
)
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly"}
RISKY_ATTACHMENTS = {".exe", ".scr", ".bat", ".cmd", ".js", ".vbs", ".ps1",
                     ".jar", ".msi", ".com", ".pif", ".hta"}
_URL_RE = re.compile(r"https?://[^\s<>'\"]+")
_IP_RE = re.compile(r"^https?://\d+\.\d+\.\d+\.\d+")

# Small in-repo indicator list — not a malware database.
MALWARE_INDICATORS = (
    "CreateRemoteThread", "VirtualAllocEx", "WriteProcessMemory",
    "mimikatz", "keylogger", "powershell -enc", "powershell -e ",
    "Invoke-Mimikatz", "sekurlsa", "credential dumping",
    "reverse shell", "nc -e ", "/bin/sh", "cmd.exe /c",
)
_MAGIC = [
    (b"MZ", "PE executable (Windows)"),
    (b"\x7fELF", "ELF executable (Linux)"),
    (b"PK\x03\x04", "ZIP archive (may contain other formats)"),
    (b"%PDF", "PDF document"),
    (b"\xff\xd8\xff", "JPEG image"),
    (b"\x89PNG", "PNG image"),
    (b"#!/", "script (shebang)"),
]
_PRINTABLE_RE = re.compile(rb"[\x20-\x7e]{4,}")


def _domain(url: str) -> str:
    try:
        return (urllib.parse.urlparse(url).hostname or "").lower()
    except Exception:
        return ""


def _lookalike(domain: str, sender_domain: str) -> bool:
    """Crude lookalike signal: punycode, or same-ish name, different TLD."""
    if domain.startswith("xn--"):
        return True
    if not sender_domain or not domain:
        return False
    base = lambda d: d.rsplit(".", 1)[0] if "." in d else d  # noqa: E731
    return base(domain) == base(sender_domain) and domain != sender_domain


def analyze_message(text: str = "", sender: str = "", links=None,
                    attachments=None) -> dict:
    """Analyze a supplied suspicious message for phishing indicators."""
    body = text or ""
    urls = list(links or []) + _URL_RE.findall(body)
    sender_domain = ""
    if sender and "@" in sender:
        sender_domain = sender.rsplit("@", 1)[1].strip().lower().strip(">")
    indicators: list[dict] = []
    lowered = body.lower()
    for word in URGENT_WORDS:
        if word in lowered:
            indicators.append({"indicator": "urgent_language", "severity": "medium",
                               "evidence": f"Urgent-language phrase: '{word}'",
                               "fix": "Treat urgency as a warning sign; verify via a "
                                      "separate, trusted channel."})
            break
    for url in urls:
        domain = _domain(url)
        if not domain:
            continue
        if _IP_RE.match(url):
            indicators.append({"indicator": "ip_literal_url", "severity": "high",
                               "evidence": f"Link uses an IP literal: {url[:120]}",
                               "fix": "Do not open IP-literal links from messages."})
        if domain in SHORTENERS:
            indicators.append({"indicator": "url_shortener", "severity": "medium",
                               "evidence": f"Shortened link hides the destination: {domain}",
                               "fix": "Expand the link with a trusted expander before "
                                      "deciding anything."})
        if sender_domain and domain != sender_domain:
            indicators.append({"indicator": "sender_link_mismatch", "severity": "high",
                               "evidence": f"Sender domain '{sender_domain}' does not "
                                          f"match link domain '{domain}'",
                               "fix": "Do not trust links from a sender whose domain "
                                      "differs from the link destination."})
        if _lookalike(domain, sender_domain):
            indicators.append({"indicator": "lookalike_domain", "severity": "high",
                               "evidence": f"Link domain '{domain}' resembles sender "
                                          f"domain '{sender_domain}' (punycode or "
                                          "different TLD)",
                               "fix": "Type the real site's address yourself; do not "
                                      "click the link."})
    for attachment in attachments or []:
        name = str(attachment).lower()
        if any(name.endswith(ext) for ext in RISKY_ATTACHMENTS):
            indicators.append({"indicator": "risky_attachment", "severity": "high",
                               "evidence": f"Risky attachment type: {attachment}",
                               "fix": "Do not open executable attachments from "
                                      "untrusted senders; scan first."})
    high = sum(1 for i in indicators if i["severity"] == "high")
    if high >= 1:
        risk = "high"
    elif indicators:
        risk = "medium"
    else:
        risk = "low"
    return {
        "sender": sender,
        "sender_domain": sender_domain,
        "urls_found": urls,
        "indicators": indicators,
        "risk": risk,
        "verdict": "phishing indicators present" if indicators else "no indicators found",
    }


def analyze_file_bytes(data: bytes, filename: str = "") -> dict:
    """Hash, type, and indicator-scan supplied file bytes (no execution)."""
    file_type = "unknown"
    for magic, label in _MAGIC:
        if data.startswith(magic):
            file_type = label
            break
    strings = [m.decode("ascii") for m in _PRINTABLE_RE.findall(data)][:200]
    joined = "\n".join(strings).lower()
    matched = [ind for ind in MALWARE_INDICATORS if ind.lower() in joined]
    indicators = [{
        "indicator": "malware_indicator_string", "severity": "medium",
        "evidence": f"Indicator string present: '{ind}' (indicator only, "
                    "not proof of malware)",
        "fix": "Quarantine the file and have it reviewed by a trusted "
               "antivirus / sandbox before opening.",
    } for ind in matched]
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if f".{ext}" in RISKY_ATTACHMENTS:
        indicators.append({"indicator": "risky_file_type", "severity": "medium",
                           "evidence": f"Executable file type: .{ext}",
                           "fix": "Do not run untrusted executables."})
    return {
        "filename": filename,
        "size_bytes": len(data),
        "file_type": file_type,
        "hashes": {
            "md5": hashlib.md5(data).hexdigest(),
            "sha1": hashlib.sha1(data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest(),
        },
        "strings_sample": strings[:50],
        "indicators": indicators,
        "indicator_database_note": "Small in-repo indicator list only; not a "
                                   "malware database. A match is an indicator, "
                                   "not a detection.",
    }
