"""IOC register for user-supplied indicators. Values are only stored and
reported (always defanged); nothing here resolves, fetches, or contacts
an indicator."""
from __future__ import annotations
import ipaddress, re

HASH_LENGTHS = {32: "md5", 40: "sha1", 64: "sha256", 128: "sha512"}
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9-]+\.)+[a-z]{2,}$", re.I)

def defang(value: str) -> str:
    v = str(value)
    v = re.sub(r"^https://", "hxxps://", v, flags=re.I)
    v = re.sub(r"^http://", "hxxp://", v, flags=re.I)
    v = v.replace("@", "[@]")
    # Defang dots in host/IP portion (before any path).
    head, sep, tail = v.partition("/")
    return head.replace(".", "[.]") + (sep + tail.replace(".", "[.]") if sep else "")

def classify(value: str) -> str:
    v = str(value).strip()
    if re.fullmatch(r"[0-9a-fA-F]+", v) and len(v) in HASH_LENGTHS:
        return f"hash_{HASH_LENGTHS[len(v)]}"
    try:
        ipaddress.ip_address(v); return "ip"
    except ValueError:
        pass
    if re.match(r"https?://", v, re.I):
        return "url"
    if "@" in v and DOMAIN_RE.match(v.split("@")[-1]):
        return "email"
    if DOMAIN_RE.match(v):
        return "domain"
    raise ValueError(f"unrecognized IOC format: {defang(v)!r} "
                     "(expected hash, IP, domain, URL, or email)")

class IOCRegister:
    def __init__(self, iocs=None):
        self.iocs = list(iocs or [])
    def add(self, value, source=None, note=None, confidence=None):
        kind = classify(value)
        v = str(value).strip()
        for existing in self.iocs:
            if existing["value"].lower() == v.lower():
                return {"added": False, "reason": "duplicate", "ioc": self._present(existing)}
        rec = {"value": v, "type": kind, "source": source, "note": note,
               "confidence": confidence}
        self.iocs.append(rec)
        return {"added": True, "ioc": self._present(rec)}
    @staticmethod
    def _present(rec):
        # Hashes are safe to show as-is; everything network-shaped is defanged.
        shown = rec["value"] if rec["type"].startswith("hash_") else defang(rec["value"])
        return {**{k: v for k, v in rec.items() if k != "value"}, "value_defanged": shown}
    def list(self):
        return [self._present(r) for r in self.iocs]
    def counts(self):
        out = {}
        for r in self.iocs:
            out[r["type"]] = out.get(r["type"], 0) + 1
        return out
