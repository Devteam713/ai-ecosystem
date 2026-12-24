"""Campaign tracking + channel/campaign efficiency metrics.

Definitions (all ratios of summed totals, never averages of row ratios):
  CTR  = clicks / impressions          CPC = spend / clicks
  CPM  = spend / impressions * 1000    CPA = spend / conversions
  CAC  = spend / new_customers         (only when that field exists;
                                        conversions are NOT assumed to be
                                        new customers)
  ROAS = revenue / spend               conversion_rate = conversions/clicks
  revenue_per_conversion = revenue / conversions

A metric whose inputs are missing or whose denominator is zero returns
{"value": null, "available": false, "reason": ...} -- never invented.
"""
from __future__ import annotations

from collections import defaultdict

from .ingest import Dataset

SUM_FIELDS = ("spend", "impressions", "clicks", "conversions",
              "revenue", "new_customers")


def _r(x, nd=2):
    return round(x, nd) if x is not None else None


def metric(value, reason=None, nd=2):
    if value is None:
        return {"value": None, "available": False,
                "reason": reason or "unavailable"}
    return {"value": _r(value, nd), "available": True}


def _ratio(num, den, num_name, den_name, scale=1.0, nd=2):
    if num is None:
        return metric(None, f"no {num_name} field in data")
    if den is None:
        return metric(None, f"no {den_name} field in data")
    if den == 0:
        return metric(None, f"{den_name} total is zero")
    return metric(num / den * scale, nd=nd)


def totals(rows: list[dict], ds: Dataset) -> dict:
    """Sum each numeric field present in the mapping; absent -> None."""
    out = {}
    for f in SUM_FIELDS:
        if f in ds.mapping:
            vals = [r[f] for r in rows if r.get(f) is not None]
            out[f] = _r(sum(vals)) if vals else None
        else:
            out[f] = None
    return out


def efficiency(t: dict) -> dict:
    """Efficiency metrics from a totals dict (None = field absent)."""
    return {
        "ctr_pct": _ratio(t.get("clicks"), t.get("impressions"),
                          "clicks", "impressions", scale=100, nd=4),
        "cpc": _ratio(t.get("spend"), t.get("clicks"), "spend", "clicks"),
        "cpm": _ratio(t.get("spend"), t.get("impressions"),
                      "spend", "impressions", scale=1000),
        "conversion_rate_pct": _ratio(
            t.get("conversions"), t.get("clicks"),
            "conversions", "clicks", scale=100, nd=4),
        "cpa": _ratio(t.get("spend"), t.get("conversions"),
                      "spend", "conversions"),
        "cac": _ratio(t.get("spend"), t.get("new_customers"),
                      "spend", "new_customers"),
        "roas": _ratio(t.get("revenue"), t.get("spend"),
                       "revenue", "spend", nd=4),
        "revenue_per_conversion": _ratio(
            t.get("revenue"), t.get("conversions"),
            "revenue", "conversions"),
    }


def _group(ds: Dataset, key: str) -> dict:
    if not ds.has(key):
        return {"available": False,
                "reason": f"no {key} field in data"}
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in ds.rows:
        if r.get(key) is not None:
            groups[str(r[key])].append(r)
    grand_spend = None
    if "spend" in ds.mapping:
        vals = ds.values("spend")
        grand_spend = sum(vals) if vals else None
    out = {}
    for name in sorted(groups):
        t = totals(groups[name], ds)
        entry = {"rows": len(groups[name]), "totals": t,
                 "metrics": efficiency(t)}
        if grand_spend and t.get("spend") is not None:
            entry["spend_share_pct"] = _r(t["spend"] / grand_spend * 100)
        else:
            entry["spend_share_pct"] = None
        out[name] = entry
    return {"available": True, "groups": out}


def _monthly(ds: Dataset) -> dict:
    if not (ds.has("date") and ds.has("spend")):
        missing = [f for f in ("date", "spend") if not ds.has(f)]
        return {"available": False,
                "reason": "monthly trend needs " + " and ".join(missing)}
    by_month: dict[str, list[dict]] = defaultdict(list)
    for r in ds.rows:
        if r.get("date") is not None:
            by_month[r["date"].strftime("%Y-%m")].append(r)
    months = {}
    for m in sorted(by_month):
        t = totals(by_month[m], ds)
        months[m] = {"totals": t, "metrics": efficiency(t)}
    result = {"available": True, "months": months}
    keys = sorted(months)
    if len(keys) >= 2:
        cur, prev = months[keys[-1]]["totals"], months[keys[-2]]["totals"]
        change = {}
        for f in SUM_FIELDS:
            if cur.get(f) is not None and prev.get(f):
                change[f + "_pct"] = _r((cur[f] - prev[f]) / prev[f] * 100)
            else:
                change[f + "_pct"] = None
        result["latest_vs_previous"] = {
            "latest_month": keys[-1], "previous_month": keys[-2],
            "note": "previous observed month, not necessarily adjacent",
            "change": change}
    return result


def _data_quality(ds: Dataset) -> list[str]:
    """Sanity warnings on supplied numbers; warnings, not corrections."""
    warnings = []
    for i, r in enumerate(ds.rows):
        imp, clk = r.get("impressions"), r.get("clicks")
        conv, spend = r.get("conversions"), r.get("spend")
        if imp is not None and clk is not None and clk > imp:
            warnings.append(f"row {i + 1}: clicks ({clk:g}) exceed "
                            f"impressions ({imp:g})")
        if clk is not None and conv is not None and conv > clk:
            warnings.append(f"row {i + 1}: conversions ({conv:g}) exceed "
                            f"clicks ({clk:g}) -- possible with view-through "
                            "attribution, otherwise check the export")
        if spend is not None and spend < 0:
            warnings.append(f"row {i + 1}: negative spend ({spend:g})")
        if len(warnings) >= 20:
            warnings.append("... further warnings truncated at 20")
            break
    return warnings


def campaign_summary(ds: Dataset) -> dict:
    """Totals, overall efficiency, by-channel, by-campaign, monthly trend."""
    t = totals(ds.rows, ds)
    return {
        "coverage": ds.coverage(),
        "totals": t,
        "overall_metrics": efficiency(t),
        "by_channel": _group(ds, "channel"),
        "by_campaign": _group(ds, "campaign"),
        "monthly": _monthly(ds),
        "data_quality_warnings": _data_quality(ds),
        "definitions": {
            "ctr_pct": "clicks / impressions * 100",
            "cpc": "spend / clicks",
            "cpm": "spend / impressions * 1000",
            "conversion_rate_pct": "conversions / clicks * 100",
            "cpa": "spend / conversions",
            "cac": "spend / new_customers (unavailable without that field; "
                   "conversions are not assumed to be new customers)",
            "roas": "revenue / spend",
            "revenue_per_conversion": "revenue / conversions",
        },
    }
