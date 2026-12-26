"""Defensive heuristics over a supplied tx graph. Every finding is
labeled heuristic-not-proof with its caveats. No deanonymization
claims, no identity attribution, no live chain data."""
from __future__ import annotations

from .graph import CAVEAT


def common_input_clusters(txs):
    """Common-input-ownership heuristic: addresses co-spent as inputs
    of one transaction are clustered (union-find). Breaks for
    CoinJoin / collaborative transactions -- flagged when a tx has
    many inputs AND many equal-ish outputs (CoinJoin-shaped)."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    coinjoin_shaped = []
    for tx in txs:
        ins = [e["address"] for e in tx["inputs"]]
        outs = tx["outputs"]
        amounts = [e["amount"] for e in outs if e["amount"] is not None]
        equal_outs = (len(amounts) >= 3 and
                      max(amounts) - min(amounts) <=
                      0.01 * max(amounts)) if amounts else False
        if len(ins) >= 3 and len(outs) >= 3 and equal_outs:
            coinjoin_shaped.append(tx["id"])
            continue  # do not cluster across a CoinJoin-shaped tx
        for other in ins[1:]:
            union(ins[0], other)
        for a in ins:
            find(a)
    clusters = {}
    for addr in list(parent):
        clusters.setdefault(find(addr), []).append(addr)
    multi = [sorted(v) for v in clusters.values() if len(v) > 1]
    return {"heuristic": "common-input-ownership (co-spent inputs "
                         "clustered)",
            "clusters": multi, "cluster_count": len(multi),
            "coinjoin_shaped_txs_excluded": coinjoin_shaped,
            "caveat": CAVEAT + " CoinJoin-shaped transactions were "
                      "excluded from clustering; collaborative spends "
                      "that do not look like CoinJoins still break "
                      "this heuristic."}


def peel_chains(txs, min_length=3, payment_fraction_max=0.5):
    """Peel-chain heuristic: a sequence where each tx has 1 input and
    2 outputs -- a smaller 'payment' and a larger 'change' that is
    spent by the next tx in the chain."""
    by_input = {}
    for tx in txs:
        if len(tx["inputs"]) == 1:
            by_input.setdefault(tx["inputs"][0]["address"], []).append(tx)
    chains = []
    spent_as_change = set()
    # First pass: find chain links change-address -> next tx.
    links = {}
    for tx in txs:
        if len(tx["inputs"]) == 1 and len(tx["outputs"]) == 2:
            outs = sorted(tx["outputs"],
                          key=lambda e: e["amount"] or 0)
            small, large = outs
            total = (small["amount"] or 0) + (large["amount"] or 0)
            if total > 0 and (small["amount"] or 0) / total <= \
                    payment_fraction_max:
                links[tx["id"]] = {"payment_address": small["address"],
                                   "change_address": large["address"],
                                   "payment_amount": small["amount"]}
                spent_as_change.add(large["address"])
    starts = [tx for tx in txs if tx["id"] in links
              and tx["inputs"][0]["address"] not in spent_as_change]
    for start in starts:
        chain, cur, seen = [], start, set()
        while cur is not None and cur["id"] in links \
                and cur["id"] not in seen:
            seen.add(cur["id"])
            chain.append({"tx": cur["id"], **links[cur["id"]]})
            nxt = by_input.get(links[cur["id"]]["change_address"], [])
            cur = nxt[0] if nxt else None
        if len(chain) >= min_length:
            chains.append(chain)
    return {"heuristic": "peel chain (1-in/2-out, small payment + "
                         "large change continuing)",
            "min_length": min_length,
            "chains_found": len(chains), "chains": chains,
            "caveat": CAVEAT + " Ordinary wallet change behavior "
                      "produces peel-shaped chains; shape alone "
                      "implies nothing about intent."}


def risk_flags(txs):
    """Coarse structural flags, each labeled heuristic-not-proof."""
    flags = []
    for tx in txs:
        ins, outs = tx["inputs"], tx["outputs"]
        total_in = sum(e["amount"] or 0 for e in ins)
        total_out = sum(e["amount"] or 0 for e in outs)
        if total_in and total_out > total_in:
            flags.append({"tx": tx["id"], "flag": "outputs exceed inputs",
                          "detail": "Supplied amounts are inconsistent "
                                    "(or amounts are in mixed units / "
                                    "partial data). Data-quality flag, "
                                    "not a risk finding."})
        if len(ins) >= 10 and len(outs) <= 2:
            flags.append({"tx": tx["id"], "flag": "large consolidation",
                          "detail": "Many inputs swept to few outputs; "
                                    "common for exchanges/wallet "
                                    "maintenance as well as fund "
                                    "movement. Heuristic only."})
        if len(outs) >= 10 and len(ins) <= 2:
            flags.append({"tx": tx["id"], "flag": "large distribution",
                          "detail": "Few inputs paid to many outputs; "
                                    "common for payouts/airdrops as "
                                    "well as dispersal. Heuristic "
                                    "only."})
        amounts = [e["amount"] for e in outs if e["amount"] is not None]
        if len(ins) >= 3 and len(amounts) >= 3 and amounts and \
                max(amounts) - min(amounts) <= 0.01 * max(amounts):
            flags.append({"tx": tx["id"],
                          "flag": "coinjoin-shaped (equal outputs)",
                          "detail": "Equal-value outputs with multiple "
                                    "inputs: privacy-protocol shape. "
                                    "Using privacy tools is not "
                                    "evidence of wrongdoing."})
    return {"flags": flags, "flag_count": len(flags),
            "heuristic_not_proof": True, "caveat": CAVEAT}
