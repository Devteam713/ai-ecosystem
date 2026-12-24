"""Evidence register with a SHA-256 hash chain (tamper-evident).

Each entry stores the SHA-256 of the evidence content (the content itself
is NOT stored) plus metadata, the previous entry's hash, and its own
entry hash over a canonical JSON encoding of those fields:

    entry_hash = sha256(canonical_json({seq, id, case_id, description,
        source, collected_by, collected_at, content_sha256, prev_hash}))

`verify_chain` recomputes every link. Editing, deleting, reordering, or
inserting an entry breaks verification at that point.

Honest limit: tamper-EVIDENT, not tamper-proof. There is no signing key
and no external anchor, so someone who can rewrite the whole file can
recompute a self-consistent chain. Anchor the head hash somewhere the
case file cannot reach (ticket, email, another system) for real
assurance. This is a register, not a forensic imaging/chain-of-custody
system and not legal advice.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .io_utils import InputError, norm_ts, reject_secrets

GENESIS = "0" * 64
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_CHAIN_FIELDS = ("seq", "id", "case_id", "description", "source",
                 "collected_by", "collected_at", "content_sha256",
                 "prev_hash")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
    except OSError as e:
        raise InputError(f"cannot read evidence file {path}: {e}") from None
    return h.hexdigest()


def _entry_hash(entry: dict) -> str:
    payload = {k: entry.get(k) for k in _CHAIN_FIELDS}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def add_evidence(case: dict, description, source="", collected_by="",
                 collected_at=None, content=None, file_path=None,
                 content_sha256=None, evidence_id=None) -> dict:
    """Append one evidence entry to case['evidence']; returns the entry.

    Exactly one of content (str/bytes, hashed, not stored), file_path
    (hashed from disk, not copied), or content_sha256 (precomputed hex)
    must be given.
    """
    reject_secrets(description, source)
    if not str(description).strip():
        raise InputError("evidence needs a description")
    supplied = [x is not None for x in (content, file_path, content_sha256)]
    if sum(supplied) != 1:
        raise InputError("give exactly one of --content, --file, --sha256")
    if content is not None:
        digest = sha256_bytes(content.encode("utf-8")
                              if isinstance(content, str) else content)
        origin = "content hashed in memory; content not stored"
    elif file_path is not None:
        digest = sha256_file(file_path)
        origin = f"file hashed in place ({Path(file_path).name}); not copied"
    else:
        digest = str(content_sha256).strip().lower()
        if not _HEX64.match(digest):
            raise InputError("--sha256 must be 64 lowercase hex characters")
        origin = "precomputed hash supplied by operator"
    chain = case.setdefault("evidence", [])
    seq = len(chain) + 1
    entry = {
        "seq": seq,
        "id": evidence_id or f"EV-{seq}",
        "case_id": case.get("id"),
        "description": str(description),
        "source": str(source),
        "collected_by": str(collected_by),
        "collected_at": norm_ts(collected_at),
        "content_sha256": digest,
        "hash_origin": origin,
        "prev_hash": chain[-1]["entry_hash"] if chain else GENESIS,
    }
    if any(e.get("id") == entry["id"] for e in chain):
        raise InputError(f"duplicate evidence id {entry['id']!r} in case")
    entry["entry_hash"] = _entry_hash(entry)
    chain.append(entry)
    return entry


def verify_chain(case: dict) -> dict:
    """Recompute the chain. Returns valid/head/count + first break, if any."""
    chain = case.get("evidence") or []
    problems = []
    prev = GENESIS
    for i, entry in enumerate(chain, start=1):
        if entry.get("seq") != i:
            problems.append({"seq": entry.get("seq"),
                             "problem": f"expected seq {i} "
                                        "(entry deleted/reordered?)"})
        if entry.get("prev_hash") != prev:
            problems.append({"seq": entry.get("seq"),
                             "problem": "prev_hash does not match previous "
                                        "entry_hash (chain broken)"})
        if not _HEX64.match(str(entry.get("content_sha256", ""))):
            problems.append({"seq": entry.get("seq"),
                             "problem": "content_sha256 is not 64 hex chars"})
        if entry.get("entry_hash") != _entry_hash(entry):
            problems.append({"seq": entry.get("seq"),
                             "problem": "entry_hash mismatch "
                                        "(entry contents were modified)"})
        prev = entry.get("entry_hash", prev)
    return {
        "case_id": case.get("id"),
        "entries": len(chain),
        "valid": not problems,
        "head_hash": chain[-1]["entry_hash"] if chain else None,
        "problems": problems,
        "note": "tamper-evident only: no signing key/external anchor; "
                "anchor head_hash outside this file for assurance",
    }
