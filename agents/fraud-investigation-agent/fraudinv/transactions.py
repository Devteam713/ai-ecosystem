"""Anomaly flags, pattern analysis and loss quantification over
transactions Erik supplies about his own accounts/assets. Every flag is a
labeled heuristic for human review -- never a finding that fraud occurred,
never a legal conclusion. No third-party data aggregation or doxxing."""
from __future__ import annotations
import statistics
from collections import Counter, defaultdict
from datetime import timedelta
from .ingest import (coverage, get, mask_party, mask_pii, parse_datetime,
                     parse_number, unavailable)

REQ = {"txn_id": ("txn_id", "id", "transaction_id"),
       "date": ("date", "timestamp", "datetime", "posted_date"),
       "amount": ("amount", "value"),
       "counterparty": ("counterparty", "merchant", "payee", "account", "party")}

def _txn(row, idx):
    when = parse_datetime(get(row, "date", "timestamp", "datetime", "posted_date"))
    amount = parse_number(get(row, "amount", "value"))
    return {"_idx": idx, "_when": when, "_party_raw": str(
                get(row, "counterparty", "merchant", "payee", "account", "party") or ""),
            "txn_id": mask_pii(get(row, "txn_id", "id", "transaction_id")) or f"row-{idx+1}",
            "date": when.isoformat() if when else unavailable("no parseable date supplied"),
            "amount": amount,
            "counterparty_masked": mask_party(
                get(row, "counterparty", "merchant", "payee", "account", "party")),
            "channel": mask_pii(get(row, "channel", "method", "type")),
            "description": mask_pii(get(row, "description", "memo", "note")),
            "loss_amount": parse_number(get(row, "loss_amount", "loss")),
            "recovered_amount": parse_number(get(row, "recovered_amount", "recovered"))}

def _load(ds):
    return [_txn(r, i) for i, r in enumerate(ds["rows"])]

def _public(t):
    return {k: v for k, v in t.items() if not k.startswith("_")}

def analyze(ds, threshold=10000.0, velocity_count=5, velocity_hours=24.0):
    txns = _load(ds)
    flags = defaultdict(list)  # txn_id -> [{flag, detail}]

    def flag(t, name, detail):
        flags[t["txn_id"]].append({"flag": name, "heuristic": True,
                                   "detail": detail})

    usable = [t for t in txns if t["amount"] is not None]
    # Round amounts: whole hundreds at/above 100 (heuristic only).
    for t in usable:
        a = abs(t["amount"])
        if a >= 100 and a == round(a) and int(a) % 100 == 0:
            flag(t, "round_amount", f"amount {t['amount']} is a round hundred")
    # Exact duplicates: same party + amount + calendar date.
    groups = defaultdict(list)
    for t in usable:
        if t["_when"] and t["_party_raw"]:
            groups[(t["_party_raw"].lower(), t["amount"],
                    t["_when"].date().isoformat())].append(t)
    for key, g in groups.items():
        if len(g) > 1:
            for t in g:
                flag(t, "possible_duplicate",
                     f"{len(g)} supplied rows share party+amount+date")
    # Velocity: >=velocity_count same-party rows inside velocity_hours.
    by_party = defaultdict(list)
    for t in txns:
        if t["_when"] and t["_party_raw"]:
            by_party[t["_party_raw"].lower()].append(t)
    for party, g in by_party.items():
        g.sort(key=lambda t: t["_when"])
        window = timedelta(hours=velocity_hours)
        hot = set()
        for i, t in enumerate(g):
            n = sum(1 for u in g if t["_when"] <= u["_when"] <= t["_when"] + window)
            if n >= velocity_count:
                hot.update(u["txn_id"] for u in g
                           if t["_when"] <= u["_when"] <= t["_when"] + window)
        for t in g:
            if t["txn_id"] in hot:
                flag(t, "velocity",
                     f">={velocity_count} same-party rows within "
                     f"{velocity_hours:g}h window")
    # Structuring pattern heuristic: >=3 amounts in [90%,100%) of threshold,
    # same party, within 7 days. Pattern label only; intent is NOT inferred.
    lo = 0.9 * threshold
    for party, g in by_party.items():
        cand = sorted([t for t in g if t["amount"] is not None
                       and lo <= abs(t["amount"]) < threshold],
                      key=lambda t: t["_when"])
        hot = set()
        for t in cand:
            near = [u for u in cand
                    if t["_when"] <= u["_when"] <= t["_when"] + timedelta(days=7)]
            if len(near) >= 3:
                hot.update(u["txn_id"] for u in near)
        for t in cand:
            if t["txn_id"] in hot:
                flag(t, "below_threshold_pattern",
                     f">=3 amounts in [{lo:g},{threshold:g}) same party "
                     "within 7 days (heuristic; no intent inferred)")
    flagged = []
    for t in txns:
        if flags.get(t["txn_id"]):
            flagged.append({**_public(t), "flags": flags[t["txn_id"]]})
    counts = Counter(f["flag"] for fs in flags.values() for f in fs)
    return {"basis": "heuristics over supplied transactions only; a flag "
                     "means 'review', not that fraud occurred",
            "coverage": coverage(ds, REQ),
            "parameters": {"threshold": threshold,
                           "velocity_count": velocity_count,
                           "velocity_hours": velocity_hours},
            "transaction_count": len(txns),
            "unusable_amount_rows": len(txns) - len(usable),
            "flag_counts": dict(counts),
            "flagged_count": len(flagged), "flagged": flagged,
            "_flagged_ids": [t["txn_id"] for t in flagged]}

def _strip(result):
    return {k: v for k, v in result.items() if not k.startswith("_")}

def anomaly_report(ds, **kw):
    return _strip(analyze(ds, **kw))

def pattern_analysis(ds, **kw):
    txns = _load(ds)
    result = analyze(ds, **kw)
    flagged_ids = set(result["_flagged_ids"])
    amounts = [abs(t["amount"]) for t in txns if t["amount"] is not None]
    by_party, by_channel, by_month = defaultdict(list), defaultdict(list), Counter()
    for t in txns:
        if t["_party_raw"]:
            by_party[t["_party_raw"]].append(t)
        by_channel[t["channel"] or "unavailable"].append(t)
        if t["_when"]:
            by_month[t["_when"].strftime("%Y-%m")] += 1
    parties = []
    for i, (raw, g) in enumerate(sorted(
            by_party.items(), key=lambda kv: -len(kv[1])), 1):
        parties.append({
            "counterparty_masked": f"{mask_party(raw)} (#{i})",
            "transactions": len(g),
            "gross_amount": round(sum(abs(t["amount"]) for t in g
                                      if t["amount"] is not None), 2),
            "flagged": sum(1 for t in g if t["txn_id"] in flagged_ids)})
    channels = [{"channel": ch, "transactions": len(g),
                 "gross_amount": round(sum(abs(t["amount"]) for t in g
                                           if t["amount"] is not None), 2),
                 "flagged": sum(1 for t in g if t["txn_id"] in flagged_ids)}
                for ch, g in sorted(by_channel.items())]
    repeated = Counter(abs(t["amount"]) for t in txns if t["amount"] is not None)
    return {"basis": "patterns in supplied transactions only; counterparties "
                     "masked, no third-party data added",
            "coverage": coverage(ds, REQ), "transaction_count": len(txns),
            "amount_stats": ({"count": len(amounts), "gross_total": round(sum(amounts), 2),
                              "mean": round(statistics.mean(amounts), 2),
                              "median": round(statistics.median(amounts), 2),
                              "max": max(amounts)} if amounts else
                             unavailable("no usable amounts supplied")),
            "flag_counts": result["flag_counts"],
            "flagged_count": result["flagged_count"],
            "by_counterparty_masked": parties, "by_channel": channels,
            "by_month": dict(sorted(by_month.items())),
            "repeated_amounts": [{"amount": a, "count": n}
                                 for a, n in repeated.most_common()
                                 if n > 1][:10]}

def loss_quantification(ds, **kw):
    txns = _load(ds)
    result = analyze(ds, **kw)
    flagged_ids = set(result["_flagged_ids"])
    flagged = [t for t in txns if t["txn_id"] in flagged_ids]
    supplied_loss = [t for t in txns if t["loss_amount"] is not None]
    supplied_rec = [t for t in txns if t["recovered_amount"] is not None]
    gross_flagged = round(sum(abs(t["amount"]) for t in flagged
                              if t["amount"] is not None), 2)
    if supplied_loss:
        total_loss = round(sum(abs(t["loss_amount"]) for t in supplied_loss), 2)
        recovered = (round(sum(abs(t["recovered_amount"]) for t in supplied_rec), 2)
                     if supplied_rec else None)
        net = (round(total_loss - recovered, 2) if recovered is not None
               else unavailable("no recovered_amount supplied; net unavailable"))
        loss_block = {"supplied_loss_total": total_loss,
                      "rows_with_loss_amount": len(supplied_loss),
                      "supplied_recovered_total": recovered if recovered is not None
                      else unavailable("no recovered_amount supplied"),
                      "net_loss": net}
    else:
        loss_block = {"supplied_loss_total": unavailable(
                          "no loss_amount supplied; flagged gross is NOT "
                          "assumed to be loss"),
                      "rows_with_loss_amount": 0,
                      "supplied_recovered_total": unavailable("no loss basis supplied"),
                      "net_loss": unavailable("no loss_amount supplied")}
    return {"basis": "arithmetic on supplied amounts only; flagged gross "
                     "exposure is not proven loss",
            "coverage": coverage(ds, REQ), "transaction_count": len(txns),
            "flagged_count": len(flagged),
            "flagged_gross_amount": gross_flagged,
            **loss_block,
            "flagged_txn_ids": sorted(flagged_ids)}

def referral_packet(ds, **kw):
    """DRAFT packet for Erik's review. Never sent by this tool."""
    patterns = pattern_analysis(ds, **kw)
    loss = loss_quantification(ds, **kw)
    report = anomaly_report(ds, **kw)
    return {"status": "DRAFT_NOT_SENT",
            "basis": "draft assembled from supplied transactions for Erik's "
                     "review; this tool sends nothing and draws no legal "
                     "conclusion",
            "recipient": unavailable("recipient not supplied; Erik chooses "
                                     "whether/where to send after review"),
            "summary": {"transactions_reviewed": patterns["transaction_count"],
                        "flagged_for_review": patterns["flagged_count"],
                        "flag_counts_heuristic": patterns["flag_counts"],
                        "flagged_gross_amount": loss["flagged_gross_amount"],
                        "loss": {k: loss[k] for k in
                                 ("supplied_loss_total", "supplied_recovered_total",
                                  "net_loss")}},
            "flagged_transactions_masked": report["flagged"],
            "evidence_checklist": [
                "Original statements/exports preserved read-only with hashes "
                "(see case-management-agent evidence register)",
                "Chain-of-custody log for every file handed over",
                "Erik's own account identifiers added by Erik at send time "
                "(never stored in this draft)",
                "Timeline written by Erik; heuristics labeled as heuristics"],
            "review_notes": ["Verify each flag against source records before "
                             "any referral; duplicates/round amounts have "
                             "innocent explanations.",
                             "Do not add third-party personal data beyond what "
                             "the receiving body lawfully requires."]}
