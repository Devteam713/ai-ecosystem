"""Core: episode planner, show notes, JSON store (guests masked, publish gate)."""
from __future__ import annotations
import json, os, re, tempfile
from pathlib import Path

class PodcastError(ValueError):
    pass

def mask_email(v):
    if not v:
        return None
    s = str(v).strip()
    if "@" not in s:
        return "***"
    local, domain = s.split("@", 1)
    return (local[:1] + "***@" + domain) if local else "***@" + domain

def mask_phone(v):
    if not v:
        return None
    digits = re.sub(r"\D", "", str(v))
    return "***" + digits[-4:] if len(digits) >= 4 else "***"

def plan_episode(title, topic="", segments=None, target_minutes=30):
    if not str(title).strip():
        raise PodcastError("title required")
    if target_minutes <= 0:
        raise PodcastError("target_minutes must be positive")
    segments = [s.strip() for s in (segments or []) if str(s).strip()]
    if not segments:
        segments = ["intro", "main discussion", "closing"]
    # intro/closing get fixed slices when present; rest split evenly.
    weights = []
    for s in segments:
        low = s.lower()
        weights.append(0.5 if low.startswith(("intro", "closing", "outro")) else 1.0)
    total_w = sum(weights)
    rundown, cursor = [], 0.0
    for s, w in zip(segments, weights):
        mins = round(target_minutes * w / total_w, 1)
        rundown.append({"segment": s, "start_minute": round(cursor, 1),
                        "planned_minutes": mins})
        cursor += mins
    return {"title": title, "topic": topic or
            {"value": None, "available": False, "reason": "topic not supplied"},
            "target_minutes": target_minutes, "rundown": rundown,
            "note": "Planning allocation only (intro/closing half-weight); "
                    "actual timing is Erik's call in recording.",
            "published": False}

_TS = re.compile(r"\[?(\d{1,2}:\d{2}(?::\d{2})?)\]?")
_LINK = re.compile(r"https?://\S+")

# Secret-shaped strings must never be echoed into show notes (fleet battery
# 2027-01-02: outline content was emitted verbatim, secret included).
_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|secret|password|passwd|token|authorization)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\bAIza[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b(?:glpat|hf|npm|pypi)-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(https?://)[^/\s:@]+:[^/\s@]+@"),
]

def redact_secrets(text):
    """Replace secret-shaped substrings with [REDACTED]; return (text, count)."""
    out, total = str(text), 0
    for pat in _SECRET_PATTERNS:
        def _sub(m):
            # Keep a labelled key name / URL scheme, drop only the value.
            if m.lastindex and m.group(1) and m.group(0).lower().startswith(("http",)):
                return m.group(1) + "[REDACTED]@"
            if m.lastindex and m.group(1):
                return m.group(1) + "=[REDACTED]"
            return "[REDACTED]"
        out, n = pat.subn(_sub, out)
        total += n
    return out, total

def show_notes(title, text):
    """Extractive only: headings, timestamps, links, opening lines from the
    supplied outline/transcript. Nothing is summarized by invention."""
    if not str(title).strip():
        raise PodcastError("title required")
    if not str(text or "").strip():
        raise PodcastError("supplied outline/transcript text required (empty = unavailable)")
    # Redact before any extraction so headings/chapters/links/opening lines
    # can never echo a secret-shaped string from the supplied file.
    clean_title, n_title = redact_secrets(title)
    clean_text, n_text = redact_secrets(text)
    lines = [l.strip() for l in clean_text.splitlines() if l.strip()]
    headings = [re.sub(r"^#+\s*", "", l) for l in lines if l.startswith("#")]
    chapters = []
    for l in lines:
        m = _TS.search(l)
        if m and (":" in l[m.end():] or "-" in l[m.end():] or len(l) > len(m.group(0)) + 3):
            label = l[m.end():].strip(" :-") or l[:m.start()].strip(" :-")
            if label:
                chapters.append({"timestamp": m.group(1), "label": label})
    links = sorted(set(_LINK.findall(clean_text)))
    words = len(re.findall(r"\S+", clean_text))
    opening = [l for l in lines if not l.startswith("#")][:3]
    return {"title": clean_title, "headings": headings, "chapters": chapters,
            "links_found_in_supplied_text": links, "word_count": words,
            "est_spoken_minutes_at_130wpm": round(words / 130, 1),
            "opening_lines_verbatim": opening,
            "secret_redactions": n_title + n_text,
            "method": "extractive from supplied text only; secret-shaped "
                      "strings redacted before extraction; no invented "
                      "summary, guests, or claims",
            "published": False}

PUBLISH_CHECKLIST = ["audio_edited", "show_notes_ready", "title_final",
                     "artwork_ready", "explicit_content_flag_checked",
                     "guest_release_confirmed"]

class Store:
    """Guests (PII masked on every output) + episodes with publish gate:
    draft -> approved (named) -> ready_to_publish; published ALWAYS False."""
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                raise PodcastError(f"store {path} is unreadable/corrupt: {e}") from e
            if not isinstance(data, dict):
                raise PodcastError(f"store {path}: root must be a JSON object")
            for key in ("guests", "episodes"):
                data.setdefault(key, [])
                if not isinstance(data[key], list) or \
                        not all(isinstance(x, dict) for x in data[key]):
                    raise PodcastError(f"store {path}: {key} must be a list of objects")
            nxt = data.setdefault("next", {})
            if not isinstance(nxt, dict):
                raise PodcastError(f"store {path}: next must be an object")
            for kind in ("guest", "ep"):
                nxt.setdefault(kind, 1)
                if not isinstance(nxt[kind], int) or nxt[kind] < 1:
                    raise PodcastError(f"store {path}: next.{kind} must be a positive integer")
            self.data = data
        else:
            self.data = {"guests": [], "episodes": [], "next": {"guest": 1, "ep": 1}}
    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)
    def _id(self, kind, prefix):
        i = self.data["next"][kind]; self.data["next"][kind] += 1
        return f"{prefix}-{i:04d}"

    def guest_add(self, name, email=None, phone=None, topic=None, status="prospect"):
        if not str(name).strip():
            raise PodcastError("guest name required")
        if status not in ("prospect", "invited", "confirmed", "recorded", "declined"):
            raise PodcastError("status must be prospect|invited|confirmed|recorded|declined")
        g = {"id": self._id("guest", "guest"), "name": name.strip(),
             "email": email, "phone": phone, "topic": topic, "status": status}
        self.data["guests"].append(g); self._save()
        return self._guest_view(g)
    def _guest_view(self, g):
        return {"id": g["id"], "name": g["name"], "email_masked": mask_email(g.get("email")),
                "phone_masked": mask_phone(g.get("phone")), "topic": g.get("topic"),
                "status": g["status"], "pii_note": "email/phone masked in all outputs"}
    def guest_list(self, status=None):
        items = [self._guest_view(g) for g in self.data["guests"]
                 if not status or g["status"] == status]
        return {"guests": items, "count": len(items)}
    def guest_status(self, guest_id, status):
        if status not in ("prospect", "invited", "confirmed", "recorded", "declined"):
            raise PodcastError("invalid guest status")
        for g in self.data["guests"]:
            if g["id"] == guest_id:
                g["status"] = status; self._save(); return self._guest_view(g)
        raise PodcastError(f"no guest {guest_id}")

    def episode_add(self, title, guest_id=None, planned_for=None):
        if not str(title).strip():
            raise PodcastError("title required")
        if guest_id and not any(g["id"] == guest_id for g in self.data["guests"]):
            raise PodcastError(f"no guest {guest_id}")
        e = {"id": self._id("ep", "ep"), "title": title, "guest_id": guest_id,
             "planned_for": planned_for, "state": "draft", "approved_by": None,
             "checklist": {item: False for item in PUBLISH_CHECKLIST},
             "published": False}
        self.data["episodes"].append(e); self._save(); return e
    def _find_ep(self, ep_id):
        for e in self.data["episodes"]:
            if e["id"] == ep_id:
                return e
        raise PodcastError(f"no episode {ep_id}")
    def episode_check(self, ep_id, item, done=True):
        e = self._find_ep(ep_id)
        if item not in e["checklist"]:
            raise PodcastError(f"unknown checklist item {item}; items: {PUBLISH_CHECKLIST}")
        e["checklist"][item] = bool(done); self._save(); return e
    def episode_approve(self, ep_id, approved_by):
        if not str(approved_by or "").strip():
            raise PodcastError("approval requires a named approver (--by Erik)")
        e = self._find_ep(ep_id)
        if e["state"] != "draft":
            raise PodcastError(f"only draft can be approved (state={e['state']})")
        incomplete = [k for k, v in e["checklist"].items() if not v]
        if incomplete:
            raise PodcastError(f"publish checklist incomplete: {incomplete}")
        e["state"] = "approved"; e["approved_by"] = approved_by.strip()
        e["published"] = False; self._save(); return e
    def episode_ready(self, ep_id):
        e = self._find_ep(ep_id)
        if e["state"] != "approved":
            raise PodcastError("ready_to_publish requires approved state first")
        e["state"] = "ready_to_publish"; e["published"] = False
        self._save(); return e
    def episode_list(self, state=None):
        items = [e for e in self.data["episodes"] if not state or e["state"] == state]
        return {"episodes": items, "count": len(items), "published": False,
                "note": "Approval-gated only. Nothing is published/uploaded by "
                        "this agent; Erik publishes manually."}
