"""Content performance, best times (own data), hashtags/mentions,
campaigns, audience growth. Missing inputs -> unavailable with reason."""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

ENGAGEMENT_PARTS = ("likes", "comments", "shares", "saves")


def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def _ok(value, **extra):
    return {"value": value, "available": True, **extra}


def engagement(row, parts_present) -> float | None:
    vals = [row[p] for p in parts_present if row.get(p) is not None]
    return sum(vals) if vals else None


def _er(row, parts_present, denom):
    eng = engagement(row, parts_present)
    d = row.get(denom)
    if eng is None or not d:
        return None
    return eng / d * 100


def _parts(ds):
    return [p for p in ENGAGEMENT_PARTS if p in ds.mapping]


def performance(ds, top_n: int = 10) -> dict:
    parts = _parts(ds)
    rows = ds.rows
    out = {"coverage": ds.coverage(),
           "engagement_definition": (
               "likes+comments+shares+saves over components present; "
               f"components present: {parts or 'none'}, missing: "
               f"{[p for p in ENGAGEMENT_PARTS if p not in parts]} "
               "(missing components are excluded, not assumed zero "
               "in the definition; rows missing a present component "
               "contribute only their recorded values)")}
    if not parts:
        out["total_engagement"] = _unavailable(
            "no likes/comments/shares/saves column mapped")
        out["engagement_rate_impressions_pct"] = _unavailable(
            "no engagement components mapped")
        out["engagement_rate_reach_pct"] = _unavailable(
            "no engagement components mapped")
    else:
        engs = [engagement(r, parts) for r in rows]
        engs = [e for e in engs if e is not None]
        out["total_engagement"] = _ok(round(sum(engs), 2), posts=len(engs))
        out["avg_engagement_per_post"] = (
            _ok(round(sum(engs) / len(engs), 2)) if engs
            else _unavailable("no rows with engagement values"))
        for denom, key in (("impressions", "engagement_rate_impressions_pct"),
                           ("reach", "engagement_rate_reach_pct")):
            if denom not in ds.mapping:
                out[key] = _unavailable(f"no {denom} column mapped; "
                                        "engagement rate needs a denominator")
                continue
            rates = [_er(r, parts, denom) for r in rows]
            rates = [x for x in rates if x is not None]
            total_d = sum(r[denom] for r in rows if r.get(denom))
            out[key] = (_ok(round(sum(rates) / len(rates), 4),
                            method="mean of per-post rates",
                            posts=len(rates),
                            aggregate_rate_pct=round(
                                sum(engs) / total_d * 100, 4) if total_d else None)
                        if rates else _unavailable(
                            f"{denom} present but zero/empty on all rows"))
    for field in ("impressions", "reach", "clicks"):
        vals = [r[field] for r in rows if r.get(field) is not None]
        out[f"total_{field}"] = (_ok(round(sum(vals), 2), posts=len(vals))
                                 if field in ds.mapping and vals
                                 else _unavailable(f"no {field} data"))
    # Per-platform and top posts
    out["by_platform"] = _group_summary(ds, "platform", parts)
    if parts:
        ranked = sorted(
            (r for r in rows if engagement(r, parts) is not None),
            key=lambda r: engagement(r, parts), reverse=True)[:top_n]
        out["top_posts_by_engagement"] = [{
            "post_id": r.get("post_id"), "platform": r.get("platform"),
            "timestamp": r["timestamp"].isoformat() if r.get("timestamp") else None,
            "campaign": r.get("campaign"),
            "engagement": engagement(r, parts),
            "impressions": r.get("impressions"),
            "engagement_rate_impressions_pct": (
                round(_er(r, parts, "impressions"), 4)
                if _er(r, parts, "impressions") is not None else None),
            "text_preview": (r.get("text") or "")[:80]} for r in ranked]
    else:
        out["top_posts_by_engagement"] = _unavailable(
            "no engagement components mapped")
    return out


def _group_summary(ds, field, parts):
    if field not in ds.mapping:
        return _unavailable(f"no {field} column mapped")
    groups: dict[str, list] = defaultdict(list)
    for r in ds.rows:
        if r.get(field):
            groups[r[field]].append(r)
    if not groups:
        return _unavailable(f"{field} column present but empty")
    out = {}
    for name, rows in sorted(groups.items()):
        engs = [engagement(r, parts) for r in rows] if parts else []
        engs = [e for e in engs if e is not None]
        rates = [_er(r, parts, "impressions") for r in rows] if parts else []
        rates = [x for x in rates if x is not None]
        out[name] = {
            "posts": len(rows),
            "total_engagement": round(sum(engs), 2) if engs else None,
            "avg_engagement": round(sum(engs) / len(engs), 2) if engs else None,
            "avg_engagement_rate_impressions_pct":
                round(sum(rates) / len(rates), 4) if rates else None,
            "total_impressions": (
                round(sum(r["impressions"] for r in rows
                          if r.get("impressions")), 2)
                if "impressions" in ds.mapping else None)}
    return out


def campaigns(ds, queue=None) -> dict:
    parts = _parts(ds)
    result = {"coverage": ds.coverage(),
              "by_campaign": _group_summary(ds, "campaign", parts)}
    if queue is not None:
        counts: dict[str, Counter] = defaultdict(Counter)
        for p in queue.posts:
            counts[p.get("campaign") or "(untagged)"][p["state"]] += 1
        result["queue_by_campaign"] = {k: dict(v) for k, v in
                                       sorted(counts.items())}
    return result


def best_times(ds, min_posts: int = 2, top_n: int = 5) -> dict:
    """Descriptive only: average engagement / ER by weekday and hour in
    Erik's OWN export. Not causal, not a platform recommendation."""
    parts = _parts(ds)
    base = {"coverage": ds.coverage(), "min_posts_per_bucket": min_posts,
            "method": "mean per-post engagement and engagement rate "
                      "(impressions) grouped by weekday / hour as "
                      "recorded in the export; no timezone conversion; "
                      "descriptive of this dataset only, small buckets "
                      "are noisy and content quality confounds timing"}
    if not parts:
        return {**base, "by_weekday": _unavailable("no engagement data"),
                "by_hour": _unavailable("no engagement data"),
                "best_weekday_hour": _unavailable("no engagement data")}
    if "timestamp" not in ds.mapping:
        return {**base, "by_weekday": _unavailable("no timestamp column"),
                "by_hour": _unavailable("no timestamp column"),
                "best_weekday_hour": _unavailable("no timestamp column")}

    def bucket(keyfn, rows):
        groups = defaultdict(list)
        for r in rows:
            groups[keyfn(r)].append(r)
        out = []
        for key, rs in groups.items():
            engs = [engagement(r, parts) for r in rs]
            engs = [e for e in engs if e is not None]
            rates = [_er(r, parts, "impressions") for r in rs]
            rates = [x for x in rates if x is not None]
            out.append({"bucket": key, "posts": len(rs),
                        "avg_engagement": round(sum(engs) / len(engs), 2)
                        if engs else None,
                        "avg_engagement_rate_impressions_pct":
                            round(sum(rates) / len(rates), 4) if rates else None})
        eligible = [b for b in out if b["posts"] >= min_posts]
        eligible.sort(key=lambda b: (
            b["avg_engagement_rate_impressions_pct"]
            if b["avg_engagement_rate_impressions_pct"] is not None
            else (b["avg_engagement"] or 0)), reverse=True)
        return {"ranked": eligible[:top_n],
                "all_buckets": sorted(out, key=lambda b: str(b["bucket"])),
                "ranking_metric": ("avg engagement rate (impressions)"
                                   if "impressions" in ds.mapping
                                   else "avg engagement (no impressions "
                                        "column for a rate)")}

    dated = [r for r in ds.rows if r.get("timestamp")]
    timed = [r for r in dated if r.get("has_time")]
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
             "Saturday", "Sunday"]
    base["by_weekday"] = (bucket(lambda r: names[r["timestamp"].weekday()],
                                 dated) if dated
                          else _unavailable("no parseable timestamps"))
    base["by_hour"] = (bucket(lambda r: r["timestamp"].hour, timed)
                       if timed else _unavailable(
                           "timestamps are date-only; hour is unavailable, "
                           "midnight is not treated as a posting time"))
    base["best_weekday_hour"] = (
        bucket(lambda r: f"{names[r['timestamp'].weekday()]} "
                         f"{r['timestamp'].hour:02d}:00", timed)
        if timed else _unavailable("no timestamps with a time of day"))
    base["posts_with_time"] = len(timed)
    base["posts_dated"] = len(dated)
    return base


def tag_tracking(ds, kind: str = "hashtags", top_n: int = 20) -> dict:
    """Hashtag or mention counts + performance of posts carrying each."""
    parts = _parts(ds)
    source = None
    for r in ds.rows:
        source = r.get(kind + "_source")
        if source:
            break
    base = {"coverage": ds.coverage(), "kind": kind, "source": source}
    if source == "unavailable" or source is None:
        return {**base, "tags": _unavailable(
            f"no {kind} column and no text column to extract from")}
    stats: dict[str, dict] = {}
    pairs = Counter()
    posts_with = 0
    for r in ds.rows:
        tags = r.get(kind) or []
        if tags:
            posts_with += 1
        for a, b in combinations(sorted(set(tags)), 2):
            pairs[(a, b)] += 1
        for t in set(tags):
            s = stats.setdefault(t, {"tag": t, "posts": 0,
                                     "platforms": Counter(),
                                     "_eng": [], "_rates": []})
            s["posts"] += 1
            if r.get("platform"):
                s["platforms"][r["platform"]] += 1
            if parts:
                e = engagement(r, parts)
                if e is not None:
                    s["_eng"].append(e)
                rate = _er(r, parts, "impressions")
                if rate is not None:
                    s["_rates"].append(rate)
    tags = []
    for s in stats.values():
        tags.append({
            "tag": s["tag"], "posts": s["posts"],
            "platforms": dict(s["platforms"]),
            "total_engagement": round(sum(s["_eng"]), 2) if s["_eng"] else None,
            "avg_engagement": (round(sum(s["_eng"]) / len(s["_eng"]), 2)
                               if s["_eng"] else None),
            "avg_engagement_rate_impressions_pct": (
                round(sum(s["_rates"]) / len(s["_rates"]), 4)
                if s["_rates"] else None)})
    tags.sort(key=lambda t: (t["posts"], t["total_engagement"] or 0),
              reverse=True)
    return {**base, "posts_with_tags": posts_with,
            "unique_tags": len(tags), "tags": tags[:top_n],
            "top_cooccurring_pairs": [
                {"pair": list(pair), "posts": n}
                for pair, n in pairs.most_common(10)],
            "note": "counts are from Erik's own export only; this does not "
                    "measure platform-wide hashtag volume or reach"}


def audience_growth(ds) -> dict:
    base = {"coverage": ds.coverage()}
    if "followers" not in ds.mapping or "timestamp" not in ds.mapping:
        missing = [f for f in ("followers", "timestamp")
                   if f not in ds.mapping]
        return {**base, "growth": _unavailable(
            f"audience growth needs timestamp + followers; missing: {missing}")}
    groups: dict[str, list] = defaultdict(list)
    for r in ds.rows:
        if r.get("timestamp") and r.get("followers") is not None:
            groups[r.get("platform") or "(all)"].append(r)
    if not groups:
        return {**base, "growth": _unavailable(
            "no rows with both timestamp and followers")}
    out = {}
    for platform, rows in sorted(groups.items()):
        rows.sort(key=lambda r: r["timestamp"])
        first, last = rows[0], rows[-1]
        if len(rows) < 2:
            out[platform] = _unavailable(
                "only one audience snapshot; growth needs at least two")
            continue
        days = (last["timestamp"] - first["timestamp"]).days
        net = last["followers"] - first["followers"]
        out[platform] = _ok({
            "snapshots": len(rows),
            "from": first["timestamp"].date().isoformat(),
            "to": last["timestamp"].date().isoformat(),
            "followers_start": first["followers"],
            "followers_end": last["followers"],
            "net_change": net,
            "pct_change": (round(net / first["followers"] * 100, 2)
                           if first["followers"] else None),
            "avg_net_per_day": round(net / days, 2) if days else None,
            "series": [{"date": r["timestamp"].date().isoformat(),
                        "followers": r["followers"]} for r in rows]})
    return {**base, "growth_by_platform": out,
            "note": "snapshots as supplied; gaps are not interpolated and "
                    "follower counts are not fetched from any platform"}
