"""Supplied transaction-graph parsing + structural analysis.

Input schema (supplied JSON only -- no live chain fetching anywhere):
{"transactions": [{"id": "tx1",
                   "inputs":  [{"address": "A", "amount": 1.0}],
                   "outputs": [{"address": "B", "amount": 0.9}]}]}
Amounts are in whatever unit the supplier used (labeled as supplied).
All findings are heuristics over this graph, not proof about people.
"""
from __future__ import annotations

from collections import deque

from .guard import InputError, reject_secret_shaped

CAVEAT = ("Heuristic over the supplied graph only -- not proof of "
          "common ownership, identity, or wrongdoing. CoinJoins, "
          "exchanges, payment processors, and shared custody break "
          "these heuristics routinely.")


def parse_graph(data):
    if isinstance(data, dict):
        txs = data.get("transactions")
    else:
        txs = data
    if not isinstance(txs, list) or not txs:
        raise InputError("graph must be {transactions: [...]} with at "
                         "least one transaction")
    out, seen = [], set()
    for tx in txs:
        if not isinstance(tx, dict) or "id" not in tx:
            raise InputError("each transaction needs an id")
        tid = str(tx["id"])
        reject_secret_shaped(tid, "transaction id")
        if tid in seen:
            raise InputError("duplicate transaction id")
        seen.add(tid)
        parsed = {"id": tid}
        for side in ("inputs", "outputs"):
            entries = tx.get(side)
            if not isinstance(entries, list) or not entries:
                raise InputError(f"transaction needs non-empty {side}")
            clean = []
            for e in entries:
                if not isinstance(e, dict) or "address" not in e:
                    raise InputError(f"each {side} entry needs an address")
                addr = str(e["address"])
                reject_secret_shaped(addr, "address")
                amount = e.get("amount")
                if amount is not None:
                    try:
                        amount = float(amount)
                    except (TypeError, ValueError):
                        raise InputError("amount must be a number")
                    if amount < 0:
                        raise InputError("amount must be >= 0")
                clean.append({"address": addr, "amount": amount})
            parsed[side] = clean
        out.append(parsed)
    return out


def fan_analysis(txs):
    """Fan-in / fan-out counts and totals per transaction + address."""
    per_tx, addr_in, addr_out = [], {}, {}
    for tx in txs:
        total_in = sum(e["amount"] or 0 for e in tx["inputs"])
        total_out = sum(e["amount"] or 0 for e in tx["outputs"])
        per_tx.append({
            "id": tx["id"], "fan_in": len(tx["inputs"]),
            "fan_out": len(tx["outputs"]),
            "total_in_supplied_units": total_in,
            "total_out_supplied_units": total_out,
            "implied_fee_supplied_units": total_in - total_out,
            "shape": ("consolidation (many-in, few-out)"
                      if len(tx["inputs"]) >= 3
                      and len(tx["outputs"]) <= 2 else
                      "distribution (few-in, many-out)"
                      if len(tx["outputs"]) >= 3
                      and len(tx["inputs"]) <= 2 else "ordinary")})
        for e in tx["inputs"]:
            a = addr_in.setdefault(e["address"], {"count": 0,
                                                  "amount": 0.0})
            a["count"] += 1
            a["amount"] += e["amount"] or 0
        for e in tx["outputs"]:
            a = addr_out.setdefault(e["address"], {"count": 0,
                                                   "amount": 0.0})
            a["count"] += 1
            a["amount"] += e["amount"] or 0
    addresses = sorted(set(addr_in) | set(addr_out))
    return {"transactions": per_tx,
            "addresses": [{"address": a,
                           "times_as_input": addr_in.get(a, {})
                           .get("count", 0),
                           "times_as_output": addr_out.get(a, {})
                           .get("count", 0),
                           "sent_supplied_units": addr_in.get(a, {})
                           .get("amount", 0.0),
                           "received_supplied_units": addr_out.get(a, {})
                           .get("amount", 0.0)} for a in addresses],
            "caveat": CAVEAT}


def trace_flow(txs, start_address, max_depth=10, direction="forward"):
    """BFS flow trace over the supplied graph (address -> address via
    transactions). Forward follows outputs of txs spending from an
    address; backward follows inputs of txs paying an address."""
    reject_secret_shaped(start_address, "address")
    if direction not in ("forward", "backward"):
        raise InputError("direction must be 'forward' or 'backward'")
    if not isinstance(max_depth, int) or not 1 <= max_depth <= 100:
        raise InputError("max_depth must be an integer in [1, 100]")
    known = set()
    for tx in txs:
        for side in ("inputs", "outputs"):
            known.update(e["address"] for e in tx[side])
    if start_address not in known:
        return {"start": start_address, "direction": direction,
                "found_in_graph": False, "reached": [],
                "note": "Address not in supplied graph: unavailable, "
                        "not 'clean' -- the graph is only what was "
                        "supplied.", "caveat": CAVEAT}
    adjacency = {}
    for tx in txs:
        src = [e["address"] for e in tx["inputs"]]
        dst = [e["address"] for e in tx["outputs"]]
        pairs = [(s, d) for s in src for d in dst]
        if direction == "backward":
            pairs = [(d, s) for s, d in pairs]
        for s, d in pairs:
            adjacency.setdefault(s, []).append(
                {"to": d, "via_tx": tx["id"]})
    depth = {start_address: 0}
    via = {}
    queue = deque([start_address])
    while queue:
        cur = queue.popleft()
        if depth[cur] >= max_depth:
            continue
        for edge in adjacency.get(cur, []):
            if edge["to"] not in depth:
                depth[edge["to"]] = depth[cur] + 1
                via[edge["to"]] = edge["via_tx"]
                queue.append(edge["to"])
    reached = [{"address": a, "depth": d, "via_tx": via.get(a)}
               for a, d in sorted(depth.items(), key=lambda kv: kv[1])
               if a != start_address]
    return {"start": start_address, "direction": direction,
            "found_in_graph": True, "max_depth": max_depth,
            "reached_count": len(reached), "reached": reached,
            "note": ("Reachability in the supplied graph. Every "
                     "input->output pairing inside a transaction is "
                     "an assumption (UTXO txs do not label which "
                     "input funded which output)."),
            "caveat": CAVEAT}
