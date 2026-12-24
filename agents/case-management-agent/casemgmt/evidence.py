"""Evidence register with SHA-256 hash chain + verification, and a
chain-of-custody log. Hashing proves a record matches what was registered;
it does not prove the underlying evidence is authentic or admissible.
Handle originals read-only; this tool never modifies evidence files."""
from __future__ import annotations
import hashlib, json, re
from collections import Counter, defaultdict
from .ingest import coverage, get, mask_party, mask_pii, parse_datetime, unavailable

GENESIS = "0" * 64
_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
CORE = ("evidence_id", "case_id", "description", "source", "collected_at",
        "collected_by_masked", "file_name", "sha256")
REQ = {"evidence_id": ("evidence_id", "id"), "case_id": ("case_id",),
       "description": ("description", "title"),
       "sha256_or_content": ("sha256", "hash", "file_hash", "content_text", "content")}

def _core(row):
    supplied = get(row, "sha256", "hash", "file_hash")
    content = get(row, "content_text", "content")
    sha, sha_basis = None, None
    if supplied and _HEX64.match(str(supplied).strip()):
        sha, sha_basis = str(supplied).strip().lower(), "supplied"
    elif content is not None:
        sha = hashlib.sha256(str(content).encode()).hexdigest()
        sha_basis = "computed_from_supplied_content_text"
    collected = parse_datetime(get(row, "collected_at", "collected_date", "date"))
    core = {"evidence_id": mask_pii(get(row, "evidence_id", "id")),
            "case_id": mask_pii(get(row, "case_id")),
            "description": mask_pii(get(row, "description", "title")),
            "source": mask_pii(get(row, "source", "origin")),
            "collected_at": collected.isoformat() if collected else None,
            "collected_by_masked": mask_party(get(row, "collected_by", "collector")),
            "file_name": mask_pii(get(row, "file_name", "filename")),
            "sha256": sha}
    return core, sha_basis, bool(supplied and not sha)

def _chain_hash(prev, core):
    canonical = json.dumps({k: core[k] for k in CORE}, sort_keys=True,
                           separators=(",", ":"), default=str)
    return hashlib.sha256((prev + canonical).encode()).hexdigest()

def evidence_register(ds):
    prev, items, invalid_hash = GENESIS, [], []
    for row in ds["rows"]:
        core, basis, bad = _core(row)
        if bad:
            invalid_hash.append(core["evidence_id"])
        chain = _chain_hash(prev, core)
        items.append({**core,
                      "sha256_basis": basis or unavailable(
                          "no valid sha256 or content_text supplied"),
                      "prev_hash": prev, "chain_hash": chain})
        prev = chain
    ids = [i["evidence_id"] for i in items if i["evidence_id"]]
    return {"basis": "hash chain over supplied register fields; proves "
                     "register integrity since chaining, not authenticity/"
                     "admissibility of the underlying evidence",
            "coverage": coverage(ds, REQ), "evidence_count": len(items),
            "duplicate_evidence_ids": sorted(
                i for i, n in Counter(ids).items() if n > 1),
            "invalid_supplied_sha256_ids": invalid_hash,
            "missing_sha256_ids": [i["evidence_id"] for i in items if not i["sha256"]],
            "chain_tip": prev, "evidence": items}

def verify_chain(ds):
    """Recompute the chain from an exported register (rows carry
    prev_hash/chain_hash). Reports first break; never repairs silently."""
    prev, checked, breaks = GENESIS, 0, []
    for idx, row in enumerate(ds["rows"]):
        core, _, _ = _core(row)
        # Exported rows carry collected_by_masked, not collected_by.
        if not core["collected_by_masked"]:
            core["collected_by_masked"] = get(row, "collected_by_masked")
        expected = _chain_hash(prev, core)
        supplied_prev = str(get(row, "prev_hash", "previous_hash") or "").lower()
        supplied_chain = str(get(row, "chain_hash") or "").lower()
        if not supplied_chain:
            breaks.append({"index": idx, "evidence_id": core["evidence_id"],
                           "problem": "chain_hash unavailable"})
        elif supplied_prev != prev:
            breaks.append({"index": idx, "evidence_id": core["evidence_id"],
                           "problem": "prev_hash does not match previous chain_hash"})
        elif supplied_chain != expected:
            breaks.append({"index": idx, "evidence_id": core["evidence_id"],
                           "problem": "chain_hash mismatch: record changed since chaining"})
        checked += 1
        prev = supplied_chain or expected
    return {"basis": "recomputed SHA-256 chain over supplied register export",
            "coverage": coverage(ds, REQ), "records_checked": checked,
            "valid": not breaks, "breaks": breaks,
            "chain_tip": prev if checked else unavailable("no records")}

def custody_log(ds):
    req = {"evidence_id": ("evidence_id",), "to_holder": ("to_holder", "to"),
           "transferred_at": ("transferred_at", "date", "timestamp")}
    by_ev, entries, problems = defaultdict(list), [], []
    for idx, row in enumerate(ds["rows"]):
        when = parse_datetime(get(row, "transferred_at", "date", "timestamp"))
        e = {"index": idx, "evidence_id": mask_pii(get(row, "evidence_id")),
             "case_id": mask_pii(get(row, "case_id")),
             "from_holder_masked": mask_party(get(row, "from_holder", "from")),
             "to_holder_masked": mask_party(get(row, "to_holder", "to")),
             "transferred_at": when.isoformat() if when else unavailable(
                 "no parseable transferred_at supplied"),
             "purpose": mask_pii(get(row, "purpose", "reason")),
             "condition": mask_pii(get(row, "condition", "condition_notes"))}
        missing = [f for f, a in req.items() if get(row, *a) is None]
        if missing:
            problems.append({"index": idx, "evidence_id": e["evidence_id"],
                             "problem": f"missing fields: {', '.join(missing)}"})
        entries.append(e)
        if e["evidence_id"]:
            by_ev[e["evidence_id"]].append(e)
    summaries = []
    for ev, ev_entries in sorted(by_ev.items()):
        dated = [e for e in ev_entries if isinstance(e["transferred_at"], str)]
        times = [e["transferred_at"] for e in dated]
        if times != sorted(times):
            problems.append({"evidence_id": ev,
                             "problem": "transfers out of chronological order as supplied"})
        # Holder continuity: each from should equal prior to (masked compare).
        for a, b in zip(ev_entries, ev_entries[1:]):
            if (a["to_holder_masked"] and b["from_holder_masked"]
                    and a["to_holder_masked"] != b["from_holder_masked"]):
                problems.append({"evidence_id": ev,
                                 "problem": "holder discontinuity between "
                                            f"entries {a['index']} and {b['index']}"})
        summaries.append({"evidence_id": ev, "transfers": len(ev_entries),
                          "current_holder_masked": ev_entries[-1]["to_holder_masked"],
                          "first_transfer": times[0] if times else unavailable("undated"),
                          "last_transfer": times[-1] if times else unavailable("undated")})
    return {"basis": "supplied custody rows only; gaps flagged, never filled in",
            "coverage": coverage(ds, req), "entry_count": len(entries),
            "evidence_items": len(by_ev), "problems": problems,
            "summaries": summaries, "entries": entries}
