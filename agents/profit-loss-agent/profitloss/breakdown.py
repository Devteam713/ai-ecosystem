"""Per-product / per-channel P&L breakdown.

Allocation honesty: revenue and COGS usually carry a product/channel tag;
opex often does not.  Untagged rows go to an explicit ``unallocated``
bucket instead of being spread by an invented allocation rule, so segment
totals reconcile exactly to the statement totals.  A segment's
``profit_after_tagged_opex`` therefore only subtracts opex/other rows that
were actually tagged with that segment -- it is a contribution figure, not
a fully-loaded net profit, unless unallocated opex is 0 (stated in
``fully_allocated``).
"""
from __future__ import annotations

from collections import defaultdict

from .ingest import Dataset
from .statement import (GROUPS, _r, _signed_amount, build_statement,
                        classify, select_rows)

UNALLOCATED = "unallocated (no tag)"


def breakdown(ds: Dataset, by: str = "product", period: str | None = None,
              basis: str = "all",
              category_overrides: dict[str, str] | None = None,
              expenses_negative: bool = False) -> dict:
    if by not in ("product", "channel"):
        return {"coverage": ds.coverage(), "available": False,
                "reason": f"breakdown dimension must be product or "
                          f"channel, not {by!r}"}
    stmt = build_statement(ds, period=period, basis=basis,
                           category_overrides=category_overrides,
                           expenses_negative=expenses_negative)
    if not stmt["available"]:
        return {"coverage": ds.coverage(), "available": False,
                "reason": stmt["reason"]}
    if not ds.has(by):
        return {"coverage": ds.coverage(), "available": False,
                "reason": f"no {by} column mapped, so a per-{by} P&L "
                          "cannot be built (not invented; use "
                          f"--map {by}=<column>)"}
    rows, meta = select_rows(ds, period=period, basis=basis)

    seg: dict[str, dict] = defaultdict(
        lambda: {g: 0.0 for g in GROUPS} | {"transactions": 0,
                                            "quantity": 0.0})
    unclassified_total = 0.0
    for r in rows:
        if r.get("amount") is None:
            continue
        group = classify(r.get("category"), category_overrides)
        if group is None:
            unclassified_total += r["amount"]
            continue
        name = r.get(by) or UNALLOCATED
        s = seg[str(name)]
        s[group] += _signed_amount(r, group, expenses_negative)
        s["transactions"] += 1
        if group == "revenue" and r.get("quantity") is not None:
            s["quantity"] += r["quantity"]

    total_revenue = stmt["statement"]["revenue"]["total"]
    segments = []
    for name, s in seg.items():
        gross = s["revenue"] - s["cogs"]
        after_tagged = (gross - s["opex"] + s["other_income"]
                        - s["other_expense"])
        segments.append({
            "segment": name,
            "revenue": _r(s["revenue"]),
            "revenue_share_pct": (_r(s["revenue"] / total_revenue * 100)
                                  if total_revenue else None),
            "cogs": _r(s["cogs"]),
            "gross_profit": _r(gross),
            "gross_margin_pct": (_r(gross / s["revenue"] * 100)
                                 if s["revenue"] else None),
            "tagged_opex": _r(s["opex"]),
            "tagged_other_income": _r(s["other_income"]),
            "tagged_other_expense": _r(s["other_expense"]),
            "profit_after_tagged_opex": _r(after_tagged),
            "quantity": _r(s["quantity"]) if s["quantity"] else None,
            "transactions": s["transactions"],
        })
    segments.sort(key=lambda x: (x["segment"] == UNALLOCATED,
                                 -abs(x["revenue"])))

    reconciliation = {}
    for group in GROUPS:
        seg_sum = _r(sum(s[group] for s in seg.values()))
        stmt_total = stmt["statement"][group]["total"]
        reconciliation[group] = {
            "segments_sum": seg_sum, "statement_total": stmt_total,
            "matches": abs(seg_sum - stmt_total) < 0.01}
    unalloc = seg.get(UNALLOCATED, {g: 0.0 for g in GROUPS})
    fully = all(abs(unalloc[g]) < 0.005 for g in
                ("opex", "other_income", "other_expense"))

    return {
        "coverage": ds.coverage(),
        "synthetic_sample": ds.synthetic,
        "available": True,
        "by": by,
        "selection": meta,
        "segments": segments,
        "fully_allocated": fully,
        "allocation_note": (
            "All opex/other rows carry a segment tag, so "
            "profit_after_tagged_opex is a fully-loaded segment profit."
            if fully else
            "Some opex/other rows have no segment tag and sit in "
            f"'{UNALLOCATED}'; profit_after_tagged_opex is a contribution "
            "after tagged costs only, not fully-loaded net profit. No "
            "allocation rule was invented."),
        "reconciliation": reconciliation,
        "unclassified_total_excluded": _r(unclassified_total),
        "warnings": stmt["warnings"],
    }
