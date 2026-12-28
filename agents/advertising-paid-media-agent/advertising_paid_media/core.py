"""Paid-media campaign analysis over supplied metrics.

Distinct from marketing (allocation model) and traffic (organic):
per-campaign CTR/CPC/CPA/ROAS and waste flags. Spends nothing,
posts nothing, touches no ad account."""
from __future__ import annotations
from datetime import date
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     rows_from, text)
AGENT = "advertising-paid-media-agent"
NEXT_ACTION = ("approval-gated: Erik decides any budget shift, pause, "
               "or launch in his own ad account, outside this agent")

def _finish(synthetic, as_of, raw, rows, refused, invalid, dupes, fields,
            summary, items_key, items, queue, boundary, limits):
    return {
        "agent": AGENT,
        "data_label": ("SYNTHETIC sample data - not Erik's real data"
                       if synthetic else "supplied data"),
        "boundary": boundary,
        "approval_required": True,
        "executed": False,
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused,
                     "rows_invalid": invalid, "duplicates_skipped": dupes,
                     "fields": coverage(rows, fields)},
        "summary": summary,
        items_key: items,
        "priority_queue": queue,
        "honest_limits": limits,
    }

def _dedupe(rows, *id_names):
    seen, kept, dupes = set(), [], 0
    for r in rows:
        key = (text(r, *id_names) or "").lower()
        if key and key in seen:
            dupes += 1
            continue
        if key:
            seen.add(key)
        kept.append(r)
    return kept, dupes

def _queue(items, key="id"):
    return [{"id": i.get(key, UNAVAILABLE),
             "priority_score": i["priority_score"],
             "flags": i.get("flags", []),
             "next_action": NEXT_ACTION}
            for i in sorted((i for i in items if i["priority_score"] > 0),
                            key=lambda i: -i["priority_score"])]

def _ratio(a, b, scale=1.0):
    return round(scale * a / b, 2) if a is not None and b else None

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("campaigns", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "campaign_id")
    fields = {"id": ("id",), "channel": ("channel",), "spend": ("spend",),
              "impressions": ("impressions",), "clicks": ("clicks",),
              "conversions": ("conversions",), "revenue": ("revenue",)}
    items = []
    for r in rows:
        spend, impressions = num(r.get("spend")), num(r.get("impressions"))
        clicks, conversions = num(r.get("clicks")), num(r.get("conversions"))
        revenue = num(r.get("revenue"))
        ctr = _ratio(clicks, impressions, 100)
        cpc = _ratio(spend, clicks)
        cpa = _ratio(spend, conversions)
        cvr = _ratio(conversions, clicks, 100)
        roas = _ratio(revenue, spend)
        status = (text(r, "status") or "").lower() or None
        flags = []
        if spend is not None and spend >= 100 and conversions == 0:
            flags.append("spend_with_zero_conversions")
        if ctr is not None and ctr < 0.5 and (impressions or 0) >= 10000:
            flags.append("ctr_below_0_5pct")
        if roas is not None and roas < 1.0:
            flags.append("roas_below_1")
        if revenue is None:
            flags.append("revenue_unavailable_roas_unavailable")
        waste = [f for f in flags if f != "revenue_unavailable_roas_unavailable"]
        priority = 0 if status == "paused" or not waste else round(
            (spend or 0) / 10 + 20 * len(waste), 2)
        items.append({
            "id": text(r, "id", "campaign_id") or UNAVAILABLE,
            "name": text(r, "name") or UNAVAILABLE,
            "channel": text(r, "channel") or UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "spend": spend if spend is not None else UNAVAILABLE,
            "ctr_pct": ctr if ctr is not None else UNAVAILABLE,
            "cpc": cpc if cpc is not None else UNAVAILABLE,
            "cpa": cpa if cpa is not None else UNAVAILABLE,
            "conversion_rate_pct": cvr if cvr is not None else UNAVAILABLE,
            "roas": roas if roas is not None else UNAVAILABLE,
            "metrics_basis": "CTR clicks/impressions; CPC spend/clicks; CPA spend/conversions; ROAS supplied revenue/spend",
            "flags": flags, "priority_score": priority})
    channels = {}
    for i in items:
        c = channels.setdefault(i["channel"], {"campaigns": 0, "spend": 0.0})
        c["campaigns"] += 1
        if isinstance(i["spend"], (int, float)):
            c["spend"] = round(c["spend"] + i["spend"], 2)
    summary = {
        "campaigns": len(items),
        "statuses": counts(i["status"] for i in items),
        "total_spend_supplied": round(sum(
            i["spend"] for i in items
            if isinstance(i["spend"], (int, float))), 2),
        "waste_flagged": sum(1 for i in items if i["priority_score"] > 0),
        "by_channel": channels,
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "campaigns", items, _queue(items),
                   "supplied metrics only; nothing spent, posted, "
                   "launched, or edited by this agent",
                   ["Arithmetic on supplied metrics only; cannot verify "
                    "platform reporting or attribution.",
                    "ROAS uses supplied revenue as-is; not profit, not "
                    "a performance guarantee."])
