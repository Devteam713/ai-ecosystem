"""Artifact register: artifact, source host, SHA-256 (supplied, or
computed from a local file path the operator gives), collector,
timestamp. Supplied artifacts only -- no disk imaging, no memory
acquisition, no collection from live systems. This is artifact
*analysis* bookkeeping, distinct from the IR agent's evidence register
(case evidence) and from any forensic imaging tool.
"""
from __future__ import annotations
from datetime import datetime, timezone
from .hashing import sha256_file, validate_sha256
from .safety import refuse_secret, sanitize_obj


class ArtifactRegister:
    def __init__(self, items=None):
        self.items = list(items or [])

    def add(self, name, source_host=None, sha256=None, file_path=None,
            collector=None, collected_at=None, description=None,
            artifact_id=None):
        if not str(name or "").strip():
            raise ValueError("artifact name is required")
        refuse_secret(name, "artifact name")
        refuse_secret(description, "description")
        if bool(sha256) == bool(file_path):
            raise ValueError(
                "supply exactly one of sha256 (precomputed) or file_path "
                "(local file to hash in place)")
        size_bytes = None
        if file_path:
            hashed = sha256_file(file_path)
            digest, size_bytes = hashed["sha256"], hashed["size_bytes"]
            origin = "computed from local file given by operator; file " \
                     "read in place, not copied"
        else:
            digest = validate_sha256(sha256)
            origin = "supplied by operator (not recomputed at registration)"
        aid = artifact_id or f"ART-{len(self.items) + 1}"
        if any(a["id"] == aid for a in self.items):
            raise ValueError(f"duplicate artifact id {aid!r}")
        same_hash = [a["id"] for a in self.items if a["sha256"] == digest]
        rec = {
            "id": aid,
            "name": str(name).strip(),
            "source_host": source_host,       # None = unavailable
            "sha256": digest,
            "hash_origin": origin,
            "size_bytes": size_bytes,          # None = unavailable
            "collector": collector,            # None = unavailable
            "collected_at": collected_at,      # None = unavailable
            "description": (str(description).strip()
                            if description else None),
            "registered_at": datetime.now(timezone.utc).isoformat(),
            "duplicate_hash_of": same_hash,
        }
        self.items.append(rec)
        return sanitize_obj(rec)

    def get(self, artifact_id):
        for a in self.items:
            if a["id"] == artifact_id:
                return a
        raise ValueError(f"unknown artifact id {artifact_id!r}")

    def list(self):
        return sanitize_obj(self.items)

    def summary(self):
        return {
            "total": len(self.items),
            "missing_source_host": sum(1 for a in self.items
                                       if not a.get("source_host")),
            "missing_collector": sum(1 for a in self.items
                                     if not a.get("collector")),
            "missing_collected_at": sum(1 for a in self.items
                                        if not a.get("collected_at")),
            "duplicate_hashes": sum(1 for a in self.items
                                    if a.get("duplicate_hash_of")),
        }
