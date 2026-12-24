"""Core: issue builder, CSV subscriber analytics, hygiene, send gate store."""
from __future__ import annotations
import csv, json, os, re, tempfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

class NewsletterError(ValueError):
    pass

def mask_email(v):
    s = str(v or "").strip()
    if "@" not in s:
        return "***" if s else None
    local, domain = s.split("@", 1)
    return (local[:1] + "***@" + domain) if local else "***@" + domain

def build_issue(subject, sections, preheader=""):
    """sections: list of {heading, body} supplied by Erik. No invented copy."""
    if not str(subject).strip():
        raise NewsletterError("subject required (supplied, never invented)")
    secs = []
    for s in sections or []:
        if isinstance(s, str):
            head, _, body = s.partition(":")
            s = {"heading": head.strip(), "body": body.strip()}
        body = str(s.get("body") or "").strip()
        head = str(s.get("heading") or "").strip()
        if not body and not head:
            continue
        secs.append({"heading": head or None, "body": body,
                     "words": len(re.findall(r"\S+", body)),
                     "links": sorted(set(re.findall(r"https?://\S+", body)))})
    if not secs:
        raise NewsletterError("supply at least one section with body text")
    total_words = sum(s["words"] for s in secs)
    first_body = next((s["body"] for s in secs if s["body"]), "")
    return {"subject": subject.strip(),
            "preheader": preheader.strip() or first_body[:140],
            "preheader_source": "supplied" if preheader.strip() else "first 140 chars of first section",
            "sections": secs, "section_count": len(secs),
            "total_words": total_words,
            "est_reading_minutes_at_200wpm": round(total_words / 200, 1),
            "sent": False,
            "note": "Draft issue only. This agent never sends."}

def _parse_date(v):
    if v is None or str(v).strip() == "":
        return None
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%m/%d/%Y"):
        try:
            return datetime.strptime(s[:19] if "T" in s else s, fmt).date()
        except ValueError:
            continue
    raise NewsletterError(f"unparseable date: {v!r}")

def load_csv(path):
    p = Path(path)
    if not p.exists():
        raise NewsletterError(f"file not found: {path}")
    text = p.read_text(encoding="utf-8-sig")
    synthetic = "SYNTHETIC" in text[:500].upper()
    lines = [l for l in text.splitlines() if not l.lstrip().startswith("#")]
    if not lines:
        raise NewsletterError("empty CSV")
    rows = [{(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
             for k, v in r.items()} for r in csv.DictReader(lines)]
    return {"rows": rows, "synthetic": synthetic,
            "fields": sorted({k for r in rows for k in r}),
            "data_label": "SYNTHETIC SAMPLE DATA" if synthetic else "user-supplied data"}

def _num(row, *names):
    for n in names:
        v = row.get(n)
        if v is not None and str(v).strip() != "":
            try:
                return float(str(v).replace(",", "").rstrip("%"))
            except ValueError:
                raise NewsletterError(f"non-numeric {n}: {v!r}")
    return None

def _unavail(reason):
    return {"value": None, "available": False, "reason": reason}

def subscriber_analytics(dataset):
    """Snapshot CSV: date, subscribers[, sent, opens, clicks, unsubscribes].
    Rates only when the fields exist; otherwise unavailable."""
    rows = []
    for r in dataset["rows"]:
        d = _parse_date(r.get("date") or r.get("timestamp"))
        subs = _num(r, "subscribers", "subscriber_count", "list_size")
        if d is None or subs is None:
            continue
        rows.append({"date": d, "subscribers": subs,
                     "sent": _num(r, "sent", "delivered"),
                     "opens": _num(r, "opens", "unique_opens"),
                     "clicks": _num(r, "clicks", "unique_clicks"),
                     "unsubscribes": _num(r, "unsubscribes", "unsubs")})
    if not rows:
        return {"data_label": dataset["data_label"], "available": False,
                "reason": "no rows with both date and subscribers; growth unavailable",
                "coverage": {"rows": len(dataset["rows"]), "fields": dataset["fields"]}}
    rows.sort(key=lambda x: x["date"])
    first, last = rows[0], rows[-1]
    days = (last["date"] - first["date"]).days
    def rate(num_key):
        pairs = [(r[num_key], r["sent"]) for r in rows
                 if r[num_key] is not None and r["sent"]]
        if not pairs:
            return _unavail(f"no rows with both {num_key} and sent/delivered")
        agg = 100 * sum(a for a, _ in pairs) / sum(b for _, b in pairs)
        return {"value_pct": round(agg, 2), "available": True,
                "basis": f"aggregate {num_key}/sent over {len(pairs)} snapshot(s)"}
    unsubs = [r["unsubscribes"] for r in rows if r["unsubscribes"] is not None]
    return {"data_label": dataset["data_label"], "synthetic": dataset["synthetic"],
            "available": True, "snapshots": len(rows),
            "first": {"date": first["date"].isoformat(), "subscribers": first["subscribers"]},
            "last": {"date": last["date"].isoformat(), "subscribers": last["subscribers"]},
            "net_growth": last["subscribers"] - first["subscribers"],
            "growth_pct": (round(100 * (last["subscribers"] - first["subscribers"])
                                 / first["subscribers"], 2)
                           if first["subscribers"] else _unavail("first snapshot is 0")),
            "avg_net_per_day": (round((last["subscribers"] - first["subscribers"]) / days, 3)
                                if days else _unavail("snapshots span 0 days")),
            "open_rate": rate("opens"), "click_rate": rate("clicks"),
            "click_to_open_rate": (
                {"value_pct": round(100 * sum(r["clicks"] for r in rows
                                              if r["clicks"] is not None and r["opens"])
                                    / sum(r["opens"] for r in rows
                                          if r["clicks"] is not None and r["opens"]), 2),
                 "available": True}
                if any(r["clicks"] is not None and r["opens"] for r in rows)
                else _unavail("no rows with both clicks and opens")),
            "total_unsubscribes": (sum(unsubs) if unsubs else
                                   _unavail("no unsubscribes field supplied")),
            "coverage": {"rows": len(dataset["rows"]), "fields": dataset["fields"]},
            "note": "Descriptive of supplied CSV only; nothing fetched."}

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ROLE = {"admin", "info", "support", "sales", "noreply", "no-reply", "postmaster"}

def list_hygiene(dataset, as_of=None, inactive_days=180):
    """Subscriber-list CSV: email[, status, subscribed_date, last_activity].
    Emails masked in output; flags are review prompts, nothing is removed."""
    ref = _parse_date(as_of) if as_of else date.today()
    seen, flags = Counter(), []
    counts = Counter()
    for r in dataset["rows"]:
        email = str(r.get("email") or "").strip().lower()
        if not email:
            counts["missing_email"] += 1
            continue
        seen[email] += 1
        reasons = []
        if not _EMAIL.match(email):
            reasons.append("invalid_format")
        if seen[email] > 1:
            reasons.append("duplicate")
        if email.split("@")[0] in _ROLE:
            reasons.append("role_account")
        status = str(r.get("status") or "").strip().lower()
        if status in ("unsubscribed", "bounced", "complained", "suppressed"):
            reasons.append(f"status_{status}")
        last = _parse_date(r.get("last_activity") or r.get("last_open"))
        if last is not None and (ref - last).days > inactive_days:
            reasons.append(f"inactive_over_{inactive_days}d")
        elif last is None and not any(k in dataset["fields"]
                                      for k in ("last_activity", "last_open")):
            pass  # inactivity unavailable dataset-wide; noted below
        if reasons:
            for x in reasons:
                counts[x] += 1
            flags.append({"email_masked": mask_email(email), "flags": reasons})
    return {"data_label": dataset["data_label"], "synthetic": dataset["synthetic"],
            "as_of": ref.isoformat(), "rows": len(dataset["rows"]),
            "unique_emails": len(seen), "flagged_count": len(flags),
            "flag_counts": dict(counts), "flagged": flags,
            "inactivity_check": ("available" if any(k in dataset["fields"] for k in
                                 ("last_activity", "last_open"))
                                 else _unavail("no last_activity/last_open field")),
            "note": "Flags are for Erik's review in his provider; this agent "
                    "removes nobody and sends nothing.",
            "coverage": {"fields": dataset["fields"]}}

class Store:
    """Issue send queue: draft -> approved (named) -> ready_to_send.
    sent ALWAYS False; there is no send operation."""
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.data = {"issues": [], "next_id": 1}
    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)
    def issue_add(self, subject, sections, preheader=""):
        built = build_issue(subject, sections, preheader)
        issue = {"id": f"issue-{self.data['next_id']:04d}", **built,
                 "state": "draft", "approved_by": None, "sent": False}
        self.data["next_id"] += 1
        self.data["issues"].append(issue); self._save(); return issue
    def _find(self, issue_id):
        for i in self.data["issues"]:
            if i["id"] == issue_id:
                return i
        raise NewsletterError(f"no issue {issue_id}")
    def issue_approve(self, issue_id, approved_by):
        if not str(approved_by or "").strip():
            raise NewsletterError("approval requires a named approver (--by Erik)")
        i = self._find(issue_id)
        if i["state"] != "draft":
            raise NewsletterError(f"only draft can be approved (state={i['state']})")
        i["state"] = "approved"; i["approved_by"] = approved_by.strip()
        i["sent"] = False; self._save(); return i
    def issue_ready(self, issue_id):
        i = self._find(issue_id)
        if i["state"] != "approved":
            raise NewsletterError("ready_to_send requires approved state first "
                                  "(send gate cannot be skipped)")
        i["state"] = "ready_to_send"; i["sent"] = False; self._save(); return i
    def issue_list(self, state=None):
        items = [i for i in self.data["issues"] if not state or i["state"] == state]
        return {"issues": items, "count": len(items), "sent": False,
                "note": "Approval-gated queue only. Nothing is sent by this "
                        "agent; Erik sends in his provider manually."}
