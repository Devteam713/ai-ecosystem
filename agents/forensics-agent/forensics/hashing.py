"""SHA-256 hashing of local files the operator names, and verification
against a supplied/registered hash. Files are read in place, never
copied, modified, imaged, or uploaded."""
from __future__ import annotations
import hashlib
import re
from pathlib import Path

SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def validate_sha256(value: str) -> str:
    v = str(value).strip().lower()
    if not SHA256_RE.match(v):
        raise ValueError("sha256 must be 64 hex characters")
    return v


def sha256_file(path: str) -> dict:
    """Hash a local file in place. Returns digest + size."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"local file not found: {path}")
    h = hashlib.sha256()
    size = 0
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
            size += len(chunk)
    return {"sha256": h.hexdigest(), "size_bytes": size,
            "file_name": p.name}


def verify_hash(path: str, expected_sha256: str) -> dict:
    """Recompute a local file's hash and compare. A missing file is
    reported unavailable in-band, never as a match or a mismatch."""
    expected = validate_sha256(expected_sha256)
    try:
        actual = sha256_file(path)
    except FileNotFoundError:
        return {"available": False, "match": None,
                "expected_sha256": expected,
                "reason": "local file not found; hash verification "
                          "unavailable (not a match, not a mismatch)"}
    match = actual["sha256"] == expected
    return {"available": True, "match": match,
            "expected_sha256": expected,
            "actual_sha256": actual["sha256"],
            "size_bytes": actual["size_bytes"],
            "file_name": actual["file_name"],
            "verdict": ("match: file content is identical to the "
                        "registered hash" if match else
                        "MISMATCH: file content differs from the "
                        "registered hash; treat as a different artifact "
                        "until explained")}
