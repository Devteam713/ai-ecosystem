"""Core logic: topic scoring, inventory freshness, calendar, repurposing."""
from __future__ import annotations
import csv, json, os, tempfile
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

class ContentError(ValueError):
    pass

def _parse_date(v):
    if v is None or str(v).strip() == "":
        return None
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%m/%d/%Y"):
        try:
            return datetime.strptime(s[:19] if "T" in s else s, fmt).date()
        except ValueError:
            continue
    raise ContentError(f"unparseable date: {v!r} (use YYYY-MM-DD)")

def load_rows(path):
    """CSV (with optional '# SYNTHETIC' comment) or JSON list/{rows:[...]}."""
    p = Path(path)
    if not p.exists():
        raise ContentError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "SYNTHETIC" in text[:500].upper()
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            rows = data.get("rows") or data.get("records") or data.get("data") or []
        else:
            rows = data
        if not isinstance(rows, list):
            raise ContentError("JSON must be a list or {rows: [...]}")
        rows = [{str(k).strip().lower(): v for k, v in r.items()} for r in rows]
    else:
        lines = [l for l in text.splitlines() if not l.lstrip().startswith("#")]
        if not lines:
            raise ContentError("empty CSV")
        rows = [{(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
                 for k, v in r.items()} for r in csv.DictReader(lines)]
    fields = sorted({k for r in rows for k in r})
    return {"rows": rows, "synthetic": synthetic, "fields": fields,
            "row_count": len(rows),
            "data_label": ("SYNTHETIC SAMPLE DATA" if synthetic else "user-supplied data")}

def _num(row, *names):
    for n in names:
        v = row.get(n)
        if v is not None and str(v).strip() != "":
            try:
                return float(str(v).replace(",", ""))
            except ValueError:
                raise ContentError(f"non-numeric {n}: {v!r}")
    return None

def score_topics(dataset):
    """Score = 0.4*audience_fit + 0.4*impact + 0.2*(6-effort), each 1..5.
    Missing any input -> score unavailable for that topic, never invented."""
    scored, unavailable = [], []
    for r in dataset["rows"]:
        title = str(r.get("title") or r.get("topic") or "").strip()
        if not title:
            unavailable.append({"title": None, "available": False,
                                "reason": "missing title/topic"})
            continue
        fit = _num(r, "audience_fit", "fit")
        effort = _num(r, "effort")
        impact = _num(r, "impact")
        missing = [n for n, v in (("audience_fit", fit), ("effort", effort),
                                  ("impact", impact)) if v is None]
        if missing:
            unavailable.append({"title": title, "available": False,
                                "reason": f"missing {', '.join(missing)}"})
            continue
        for n, v in (("audience_fit", fit), ("effort", effort), ("impact", impact)):
            if not 1 <= v <= 5:
                raise ContentError(f"{title}: {n}={v} outside 1..5")
        score = round(0.4 * fit + 0.4 * impact + 0.2 * (6 - effort), 3)
        tier = "do_first" if score >= 4 else "schedule" if score >= 3 else "backlog"
        scored.append({"title": title, "audience_fit": fit, "effort": effort,
                       "impact": impact, "score": score, "tier": tier,
                       "format": r.get("format") or None,
                       "channel": r.get("channel") or None, "available": True})
    scored.sort(key=lambda x: (-x["score"], x["title"].lower()))
    for i, s in enumerate(scored, 1):
        s["rank"] = i
    return {"data_label": dataset["data_label"], "synthetic": dataset["synthetic"],
            "formula": "0.4*audience_fit + 0.4*impact + 0.2*(6-effort); inputs 1..5 supplied by Erik",
            "topics": scored, "unavailable": unavailable,
            "coverage": {"rows": dataset["row_count"], "scored": len(scored),
                         "unavailable": len(unavailable), "fields": dataset["fields"]}}

def inventory(dataset, as_of=None, fresh_days=90, stale_days=180):
    if fresh_days < 0 or stale_days < fresh_days:
        raise ContentError("need 0 <= fresh_days <= stale_days")
    ref = _parse_date(as_of) if as_of else date.today()
    items, counts = [], Counter()
    for r in dataset["rows"]:
        title = str(r.get("title") or "").strip() or None
        d = _parse_date(r.get("updated_date") or r.get("published_date") or r.get("date"))
        if d is None:
            status, age = "unavailable", None
        else:
            age = (ref - d).days
            status = "fresh" if age <= fresh_days else "aging" if age <= stale_days else "stale"
        counts[status] += 1
        views = _num(r, "views", "traffic")
        items.append({"title": title, "format": r.get("format") or None,
                      "channel": r.get("channel") or None,
                      "topic": r.get("topic") or None,
                      "date": d.isoformat() if d else None, "age_days": age,
                      "freshness": status,
                      "views": ({"value": views, "available": True} if views is not None
                                else {"value": None, "available": False,
                                      "reason": "no views/traffic field supplied"})})
    items.sort(key=lambda x: (x["age_days"] is None, -(x["age_days"] or 0)))
    return {"data_label": dataset["data_label"], "synthetic": dataset["synthetic"],
            "as_of": ref.isoformat(), "thresholds": {"fresh_days": fresh_days, "stale_days": stale_days},
            "counts_by_freshness": dict(counts),
            "by_format": dict(Counter(i["format"] or "unknown" for i in items)),
            "by_channel": dict(Counter(i["channel"] or "unknown" for i in items)),
            "items": items,
            "stale_titles": [i["title"] for i in items if i["freshness"] == "stale"],
            "coverage": {"rows": dataset["row_count"], "fields": dataset["fields"]}}

REPURPOSE = [
    ("short_video", "Cut 30-60s hook clip; captions; link to source"),
    ("social_thread", "5-8 post thread of key points; approval-gated posting"),
    ("newsletter_section", "150-250 word summary + link; approval-gated send"),
    ("podcast_segment", "Talking-points outline from headings"),
    ("infographic_brief", "Brief: headline, 3 stats actually in source, source credit"),
    ("faq_entry", "Q&A pairs drawn only from source text"),
    ("slide_deck_outline", "One slide per heading; speaker notes"),
    ("quote_cards", "Verbatim quotes only; attribute source"),
]

def repurpose_plan(title, source_format="article", exclude=None):
    if not str(title).strip():
        raise ContentError("title required")
    exclude = {e.strip().lower() for e in (exclude or [])}
    checklist = [{"format": f, "task": t, "status": "pending",
                  "approval_required": f in ("social_thread", "newsletter_section")}
                 for f, t in REPURPOSE if f not in exclude and f != source_format.lower()]
    return {"title": title, "source_format": source_format,
            "checklist": checklist, "formats_planned": len(checklist),
            "note": "Plan only. Nothing is created, posted, or sent; posting/sending stays approval-gated in the owning agent.",
            "published": False}

class Calendar:
    """Editorial calendar JSON store. Entries are plans, never published."""
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.data = {"entries": [], "next_id": 1}
    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)
    def add(self, title, planned_date, format_="article", channel=None, owner=None):
        if not str(title).strip():
            raise ContentError("title required")
        d = _parse_date(planned_date)
        if d is None:
            raise ContentError("planned_date required (YYYY-MM-DD)")
        e = {"id": f"cal-{self.data['next_id']:04d}", "title": title,
             "planned_date": d.isoformat(), "format": format_,
             "channel": channel, "owner": owner, "status": "planned",
             "published": False}
        self.data["next_id"] += 1
        self.data["entries"].append(e)
        self._save()
        return e
    def list(self, date_from=None, date_to=None, status=None):
        lo, hi = _parse_date(date_from), _parse_date(date_to)
        out = [e for e in self.data["entries"]
               if (not lo or _parse_date(e["planned_date"]) >= lo)
               and (not hi or _parse_date(e["planned_date"]) <= hi)
               and (not status or e["status"] == status)]
        out.sort(key=lambda e: e["planned_date"])
        by_day = defaultdict(list)
        for e in out:
            by_day[e["planned_date"]].append(e["id"])
        # gap detection between first and last planned dates
        gaps = []
        if len(out) >= 2:
            days = sorted({_parse_date(e["planned_date"]) for e in out})
            for a, b in zip(days, days[1:]):
                if (b - a).days > 14:
                    gaps.append({"after": a.isoformat(), "before": b.isoformat(),
                                 "gap_days": (b - a).days})
        return {"entries": out, "count": len(out), "by_day": dict(by_day),
                "gaps_over_14_days": gaps, "published": False,
                "note": "Planned only; this agent never publishes."}
    def set_status(self, entry_id, status):
        if status not in ("planned", "in_progress", "ready", "cancelled"):
            raise ContentError("status must be planned|in_progress|ready|cancelled "
                               "('published' is not a state here; publishing is manual/gated elsewhere)")
        for e in self.data["entries"]:
            if e["id"] == entry_id:
                e["status"] = status
                self._save()
                return e
        raise ContentError(f"no entry {entry_id}")
