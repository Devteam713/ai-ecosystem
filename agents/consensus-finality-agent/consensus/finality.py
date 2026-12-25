"""BFT finality quorum + fork-choice (heaviest chain) arithmetic."""
from __future__ import annotations

from .guard import InputError, reject_secret_shaped


def quorum(total_weight, attested_weight=None):
    """2/3 supermajority finality: quorum = floor(2W/3) + 1 (integer
    weights) so two conflicting quorums must overlap in > W/3 honest
    weight -- the safety argument, stated in output."""
    if not isinstance(total_weight, int) or total_weight < 1:
        raise InputError("total_weight must be a positive integer")
    needed = (2 * total_weight) // 3 + 1
    out = {"total_weight": total_weight, "quorum_needed": needed,
           "max_faulty_weight_tolerated": total_weight - needed,
           "formula": "quorum = floor(2W/3) + 1; conflicting quorums "
                      "overlap in >= 2*quorum - W weight",
           "quorum_overlap_weight": 2 * needed - total_weight,
           "note": ("Finality is safe if faulty weight stays below "
                    "W/3; beyond that, conflicting finality is "
                    "possible and slashing/social recovery is the "
                    "backstop.")}
    if attested_weight is not None:
        if not isinstance(attested_weight, int) or attested_weight < 0:
            raise InputError("attested_weight must be a non-negative int")
        out["attested_weight"] = attested_weight
        out["finalized"] = attested_weight >= needed
        out["weight_short_of_quorum"] = max(0, needed - attested_weight)
    return out


def fork_choice(chains):
    """Heaviest-chain rule over supplied chain summaries.

    Each chain: {id, blocks: [{weight}] } or {id, total_weight,
    length}. Weight (accumulated difficulty / attestation weight),
    not length alone, decides -- stated in output."""
    if not isinstance(chains, list) or not chains:
        raise InputError("chains must be a non-empty list")
    scored = []
    for c in chains:
        if not isinstance(c, dict) or "id" not in c:
            raise InputError("each chain needs an id")
        cid = str(c["id"])
        reject_secret_shaped(cid, "chain id")
        if "blocks" in c:
            blocks = c["blocks"]
            if not isinstance(blocks, list) or not blocks:
                raise InputError("blocks must be a non-empty list")
            weights = []
            for b in blocks:
                w = b.get("weight") if isinstance(b, dict) else b
                try:
                    w = float(w)
                except (TypeError, ValueError):
                    raise InputError("block weight must be a number")
                if w < 0:
                    raise InputError("block weight must be >= 0")
                weights.append(w)
            total, length = sum(weights), len(weights)
        elif "total_weight" in c:
            try:
                total = float(c["total_weight"])
            except (TypeError, ValueError):
                raise InputError("total_weight must be a number")
            if total < 0:
                raise InputError("total_weight must be >= 0")
            length = c.get("length")
        else:
            raise InputError("each chain needs blocks or total_weight")
        scored.append({"id": cid, "total_weight": total,
                       "length": length})
    best = max(scored, key=lambda s: s["total_weight"])
    tied = [s["id"] for s in scored
            if s["total_weight"] == best["total_weight"]]
    return {"rule": "heaviest chain (max accumulated weight, not "
                    "length alone)",
            "chains": scored, "winner": best["id"] if len(tied) == 1
            else None,
            "tie": tied if len(tied) > 1 else None,
            "note": ("Ties are reported as ties -- real clients break "
                     "them by first-seen / local policy, which this "
                     "agent does not invent.")}
