"""Post calendar / scheduler queue with a hard approval gate.

States: draft -> approved -> scheduled -> posted, plus cancelled.
There is NO auto-posting and no platform integration here: 'posted' is
only ever recorded manually via confirm_posted(), which requires who
confirmed it and an external reference (URL or platform post id) from
the real post Erik made/confirmed himself. A scheduled post whose time
passes becomes 'due' in listings -- it does not change state on its own.
Posting integrations are a gate: Erik's accounts/tokens, added later
only with his explicit approval, never faked.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .ingest import extract_hashtags, extract_mentions, parse_timestamp

STATES = ("draft", "approved", "scheduled", "posted", "cancelled")
# action -> (allowed_from, to_state)
TRANSITIONS = {
    "approve": (("draft",), "approved"),
    "revoke_approval": (("approved", "scheduled"), "draft"),
    "schedule": (("approved",), "scheduled"),
    "unschedule": (("scheduled",), "approved"),
    "confirm_posted": (("scheduled",), "posted"),
    "cancel": (("draft", "approved", "scheduled"), "cancelled"),
}


class QueueError(ValueError):
    """Clean user-facing error (CLI exit 2)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat() if dt.tzinfo else dt.isoformat()


def parse_when(value, field="scheduled_for") -> datetime:
    dt, has_time = parse_timestamp(value)
    if dt is None:
        raise QueueError(f"{field} {value!r} is not a parseable date/time "
                         "(use ISO, e.g. 2026-12-25T09:00)")
    if not has_time:
        raise QueueError(f"{field} needs a time, not just a date: {value!r}")
    return dt


class PostQueue:
    """JSON-file-backed queue. Atomic writes (temp file + replace)."""

    def __init__(self, path):
        self.path = Path(path)
        self.posts: list[dict] = []
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as e:
                raise QueueError(f"cannot read queue {self.path}: {e}") from e
            if not isinstance(data, dict) or not isinstance(
                    data.get("posts"), list):
                raise QueueError(f"queue {self.path} is not a "
                                 "{'posts': [...]} JSON file")
            self.posts = data["posts"]

    # -- persistence -----------------------------------------------------
    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"version": 1, "posts": self.posts}, indent=2)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent),
                                   prefix=".queue-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # -- helpers ---------------------------------------------------------
    def _find(self, post_id: str) -> dict:
        for p in self.posts:
            if p.get("id") == post_id:
                return p
        raise QueueError(f"no post with id {post_id!r} in {self.path}")

    def _next_id(self) -> str:
        n = len(self.posts) + 1
        existing = {p.get("id") for p in self.posts}
        while f"post-{n:04d}" in existing:
            n += 1
        return f"post-{n:04d}"

    @staticmethod
    def _record(post, action, from_state, to_state, actor, note=""):
        post["state"] = to_state
        post["updated_at"] = _iso(_now())
        post.setdefault("history", []).append({
            "action": action, "from": from_state, "to": to_state,
            "at": post["updated_at"], "actor": actor, "note": note})

    def _transition(self, post_id, action, actor, note=""):
        post = self._find(post_id)
        allowed, to_state = TRANSITIONS[action]
        if post["state"] not in allowed:
            raise QueueError(
                f"cannot {action} post {post_id}: state is "
                f"{post['state']!r}, needs {'/'.join(allowed)} "
                "(draft -> approved -> scheduled -> posted; no skipping, "
                "no auto-posting)")
        self._record(post, action, post["state"], to_state, actor, note)
        return post

    # -- CRUD ------------------------------------------------------------
    def add(self, platform: str, text: str, campaign: str | None = None,
            hashtags=None, mentions=None, proposed_for: str | None = None,
            actor: str = "Erik") -> dict:
        platform = (platform or "").strip().lower()
        text = (text or "").strip()
        if not platform:
            raise QueueError("platform is required")
        if not text:
            raise QueueError("text is required")
        tags = sorted(set([str(t).lstrip("#").lower() for t in (hashtags or [])]
                          + extract_hashtags(text)))
        ments = sorted(set([str(m).lstrip("@").lower()
                            for m in (mentions or [])]
                           + extract_mentions(text)))
        post = {
            "id": self._next_id(), "platform": platform, "text": text,
            "text_length": len(text), "campaign": campaign or None,
            "hashtags": tags, "mentions": ments,
            "state": "draft",  # always starts draft; approval is separate
            "proposed_for": (_iso(parse_when(proposed_for, "proposed_for"))
                             if proposed_for else None),
            "scheduled_for": None, "approved_by": None, "approved_at": None,
            "posted_at": None, "external_url": None, "external_id": None,
            "confirmed_by": None,
            "created_at": _iso(_now()), "updated_at": _iso(_now()),
            "history": [],
        }
        self._record(post, "create", None, "draft", actor)
        self.posts.append(post)
        self.save()
        return post

    def edit(self, post_id, text=None, platform=None, campaign=None,
             actor="Erik") -> dict:
        post = self._find(post_id)
        if post["state"] != "draft":
            raise QueueError(f"only drafts can be edited; {post_id} is "
                             f"{post['state']!r} (revoke approval first)")
        if text is not None:
            if not text.strip():
                raise QueueError("text cannot be empty")
            post["text"] = text.strip()
            post["text_length"] = len(post["text"])
            post["hashtags"] = sorted(set(post["hashtags"]
                                          + extract_hashtags(text)))
            post["mentions"] = sorted(set(post["mentions"]
                                          + extract_mentions(text)))
        if platform is not None:
            post["platform"] = platform.strip().lower()
        if campaign is not None:
            post["campaign"] = campaign or None
        self._record(post, "edit", "draft", "draft", actor)
        self.save()
        return post

    def set_campaign(self, post_id, campaign, actor="Erik") -> dict:
        post = self._find(post_id)
        if post["state"] in ("posted", "cancelled"):
            raise QueueError(f"cannot retag a {post['state']} post")
        post["campaign"] = campaign or None
        self._record(post, "set_campaign", post["state"], post["state"],
                     actor, note=f"campaign={campaign!r}")
        self.save()
        return post

    # -- gated transitions ------------------------------------------------
    def approve(self, post_id, approved_by: str, note="") -> dict:
        """THE approval gate: a named human approves. No default approver."""
        if not (approved_by or "").strip():
            raise QueueError("approval requires --by <name>: Erik approves "
                             "explicitly, nothing auto-approves")
        post = self._transition(post_id, "approve", approved_by.strip(), note)
        post["approved_by"] = approved_by.strip()
        post["approved_at"] = post["updated_at"]
        self.save()
        return post

    def revoke_approval(self, post_id, actor="Erik", note="") -> dict:
        post = self._transition(post_id, "revoke_approval", actor, note)
        post["approved_by"] = post["approved_at"] = None
        post["scheduled_for"] = None
        self.save()
        return post

    def schedule(self, post_id, at: str | None = None, actor="Erik") -> dict:
        post = self._find(post_id)
        when = at or post.get("proposed_for")
        if not when:
            raise QueueError("schedule requires --at <ISO datetime> "
                             "(or a proposed_for set at add time)")
        dt = parse_when(when)
        post = self._transition(post_id, "schedule", actor,
                                note=f"scheduled_for={_iso(dt)}")
        post["scheduled_for"] = _iso(dt)
        self.save()
        return post

    def unschedule(self, post_id, actor="Erik") -> dict:
        post = self._transition(post_id, "unschedule", actor)
        post["scheduled_for"] = None
        self.save()
        return post

    def confirm_posted(self, post_id, confirmed_by: str,
                       external_url: str | None = None,
                       external_id: str | None = None, note="") -> dict:
        """Record a post Erik actually made/confirmed. Never posts anything."""
        if not (confirmed_by or "").strip():
            raise QueueError("confirm-posted requires --confirmed-by <name>")
        if not external_url and not external_id:
            raise QueueError(
                "confirm-posted requires --external-url or --external-id "
                "from the real post; 'posted' is never recorded on faith "
                "and this tool does not post for you")
        post = self._transition(post_id, "confirm_posted",
                                confirmed_by.strip(), note)
        post["posted_at"] = post["updated_at"]
        post["confirmed_by"] = confirmed_by.strip()
        post["external_url"] = external_url
        post["external_id"] = external_id
        self.save()
        return post

    def cancel(self, post_id, actor="Erik", note="") -> dict:
        post = self._transition(post_id, "cancel", actor, note)
        self.save()
        return post

    # -- views -------------------------------------------------------------
    def show(self, post_id) -> dict:
        return dict(self._find(post_id))

    def list(self, state=None, platform=None, campaign=None) -> dict:
        posts = [p for p in self.posts
                 if (state is None or p["state"] == state)
                 and (platform is None or p["platform"] == platform.lower())
                 and (campaign is None or p.get("campaign") == campaign)]
        counts = {s: sum(1 for p in self.posts if p["state"] == s)
                  for s in STATES}
        return {"queue_file": str(self.path), "total": len(self.posts),
                "counts_by_state": counts, "shown": len(posts),
                "posts": posts,
                "note": "scheduled posts are NOT posted automatically; "
                        "posting is manual/confirmed only"}

    def calendar(self, date_from=None, date_to=None, platform=None) -> dict:
        days: dict[str, list] = {}
        unscheduled = []
        for p in self.posts:
            if platform and p["platform"] != platform.lower():
                continue
            when = p.get("scheduled_for") or p.get("proposed_for")
            if not when:
                unscheduled.append(p["id"])
                continue
            day = when[:10]
            if date_from and day < date_from:
                continue
            if date_to and day > date_to:
                continue
            days.setdefault(day, []).append({
                "id": p["id"], "platform": p["platform"],
                "state": p["state"], "campaign": p.get("campaign"),
                "when": when,
                "when_kind": "scheduled" if p.get("scheduled_for")
                             else "proposed (not approved/scheduled)",
                "text_preview": p["text"][:80]})
        for items in days.values():
            items.sort(key=lambda x: x["when"])
        return {"calendar": dict(sorted(days.items())),
                "unscheduled_post_ids": unscheduled,
                "note": "proposed times are not scheduled until approved "
                        "and scheduled explicitly"}

    def due(self, now: str | None = None) -> dict:
        """Scheduled posts at/past their time. Listing only -- state is
        left untouched; Erik posts manually, then confirm-posted."""
        ref = parse_when(now, "now") if now else _now()
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=timezone.utc)
        due = []
        for p in self.posts:
            if p["state"] != "scheduled" or not p.get("scheduled_for"):
                continue
            dt, _ = parse_timestamp(p["scheduled_for"])
            if dt is not None and dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if dt is not None and dt <= ref:
                due.append(p)
        return {"as_of": _iso(ref), "due_count": len(due), "due": due,
                "action_required": "post these manually (or via an "
                "integration Erik later approves with his own tokens), "
                "then record each with confirm-posted + external URL/id. "
                "Nothing has been posted by this tool."}
