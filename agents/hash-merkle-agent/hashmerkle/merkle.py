"""Merkle tree root / inclusion proof / verification (SHA-256).

Convention (labeled in every output): leaves are SHA-256 of the supplied
leaf strings (or supplied 32-byte leaf hashes verbatim); an odd node at
any level is DUPLICATED to form its pair (Bitcoin-style). Other systems
promote the odd node instead -- roots differ, so the convention is part
of the answer, never assumed silently.
"""
from __future__ import annotations

import hashlib

from .guard import InputError, parse_hex, reject_secret_shaped

CONVENTION = ("sha256 leaves; odd node duplicated to pair (Bitcoin-style); "
              "parent = sha256(left || right)")


def _leaf_hashes(leaves=None, leaf_hashes=None):
    if (leaves is None) == (leaf_hashes is None):
        raise InputError("supply exactly one of leaves or leaf_hashes")
    if leaves is not None:
        if not isinstance(leaves, list) or not leaves:
            raise InputError("leaves must be a non-empty list of strings")
        out = []
        for leaf in leaves:
            if not isinstance(leaf, str):
                raise InputError("each leaf must be a string")
            reject_secret_shaped(leaf, "leaf")
            out.append(hashlib.sha256(leaf.encode()).digest())
        return out
    if not isinstance(leaf_hashes, list) or not leaf_hashes:
        raise InputError("leaf_hashes must be a non-empty list of hex hashes")
    return [parse_hex(h, "leaf_hash", 32) for h in leaf_hashes]


def _levels(hashes):
    levels = [hashes]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        if len(cur) % 2:
            cur = cur + [cur[-1]]  # odd node duplicated (labeled convention)
        levels.append([hashlib.sha256(cur[i] + cur[i + 1]).digest()
                       for i in range(0, len(cur), 2)])
    return levels


def merkle_root(leaves=None, leaf_hashes=None):
    hashes = _leaf_hashes(leaves, leaf_hashes)
    levels = _levels(hashes)
    return {"root_hex": levels[-1][0].hex(), "leaf_count": len(hashes),
            "depth": len(levels) - 1, "convention": CONVENTION,
            "leaf_hashes_hex": [h.hex() for h in hashes]}


def merkle_proof(index, leaves=None, leaf_hashes=None):
    hashes = _leaf_hashes(leaves, leaf_hashes)
    if not isinstance(index, int) or not 0 <= index < len(hashes):
        raise InputError(f"index must be in [0, {len(hashes)})")
    levels = _levels(hashes)
    proof, idx = [], index
    for level in levels[:-1]:
        padded = level + [level[-1]] if len(level) % 2 else level
        sib = idx ^ 1
        proof.append({"sibling_hex": padded[sib].hex(),
                      "sibling_side": "right" if sib > idx else "left",
                      "sibling_is_duplicate_of_self": sib >= len(level)})
        idx //= 2
    return {"index": index, "leaf_hash_hex": hashes[index].hex(),
            "root_hex": levels[-1][0].hex(), "proof": proof,
            "convention": CONVENTION}


def merkle_verify(leaf=None, leaf_hash=None, proof=None, root_hex=None):
    if (leaf is None) == (leaf_hash is None):
        raise InputError("supply exactly one of leaf or leaf_hash")
    if leaf is not None:
        reject_secret_shaped(leaf, "leaf")
        cur = hashlib.sha256(leaf.encode()).digest()
    else:
        cur = parse_hex(leaf_hash, "leaf_hash", 32)
    if not isinstance(proof, list):
        raise InputError("proof must be a list of {sibling_hex, sibling_side}")
    root = parse_hex(root_hex, "root", 32)
    for step in proof:
        if not isinstance(step, dict):
            raise InputError("each proof step must be an object")
        sib = parse_hex(step.get("sibling_hex"), "sibling_hex", 32)
        side = step.get("sibling_side")
        if side == "right":
            cur = hashlib.sha256(cur + sib).digest()
        elif side == "left":
            cur = hashlib.sha256(sib + cur).digest()
        else:
            raise InputError("sibling_side must be 'left' or 'right'")
    return {"valid": cur == root, "computed_root_hex": cur.hex(),
            "expected_root_hex": root.hex(), "convention": CONVENTION}
