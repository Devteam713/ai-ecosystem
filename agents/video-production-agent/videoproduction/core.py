"""Core: script/shot-list builder + JSON store (checklists, publish queue, assets)."""
from __future__ import annotations
import json, os, re, tempfile
from pathlib import Path

class VideoError(ValueError):
    pass

WORDS_PER_MIN = 130  # spoken-word planning assumption, stated in output

def build_script(title, hook="", sections=None, call_to_action=""):
    if not str(title).strip():
        raise VideoError("title required")
    sections = [s.strip() for s in (sections or []) if str(s).strip()]
    segments = []
    def add(kind, text, shot):
        words = len(re.findall(r"\S+", text))
        segments.append({"index": len(segments) + 1, "kind": kind, "text": text,
                         "words": words,
                         "est_seconds": round(words / WORDS_PER_MIN * 60, 1),
                         "shot": shot})
    if hook.strip():
        add("hook", hook.strip(), "talking_head_closeup")
    for s in sections:
        # heading: body split on first colon if present
        if ":" in s:
            head, body = s.split(":", 1)
            add("section", body.strip() or head.strip(), "talking_head_plus_broll")
            segments[-1]["heading"] = head.strip()
        else:
            add("section", s, "talking_head_plus_broll")
    if call_to_action.strip():
        add("call_to_action", call_to_action.strip(), "talking_head_closeup")
    if not segments:
        raise VideoError("supply a hook, sections, or call to action")
    total_words = sum(s["words"] for s in segments)
    return {"title": title, "segments": segments,
            "shot_list": [{"segment": s["index"], "shot": s["shot"],
                           "heading": s.get("heading", s["kind"]),
                           "est_seconds": s["est_seconds"]} for s in segments],
            "total_words": total_words,
            "est_duration_seconds": round(total_words / WORDS_PER_MIN * 60, 1),
            "assumption": f"{WORDS_PER_MIN} spoken words/minute; estimate only, actual pace varies",
            "published": False}

CHECKLIST_TEMPLATE = {
    "pre_production": ["script_locked", "shot_list_ready", "location_booked",
                       "talent_confirmed", "gear_checked"],
    "production": ["audio_levels_checked", "lighting_checked", "broll_captured",
                   "backup_recorded"],
    "post_production": ["rough_cut", "captions_added", "thumbnail_made",
                        "title_description_drafted", "export_rendered"],
}

class Store:
    """Single-writer JSON store. Publish queue: draft -> approved ->
    ready_to_publish, published ALWAYS False (no uploading here)."""
    def __init__(self, path):
        self.path = Path(path)
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                raise VideoError(f"store {path} is unreadable/corrupt: {e}") from e
            # Schema guard (fleet battery 2027-01-02: a {} store crashed
            # queue-list with KeyError publish_queue). Missing keys default
            # to empty; wrong types fail closed with a clean error.
            if not isinstance(data, dict):
                raise VideoError(f"store {path}: root must be a JSON object")
            for key in ("checklist_runs", "publish_queue", "assets"):
                data.setdefault(key, [])
                if not isinstance(data[key], list) or \
                        not all(isinstance(x, dict) for x in data[key]):
                    raise VideoError(f"store {path}: {key} must be a list of objects")
            nxt = data.setdefault("next", {})
            if not isinstance(nxt, dict):
                raise VideoError(f"store {path}: next must be an object")
            for kind in ("run", "vid", "asset"):
                nxt.setdefault(kind, 1)
                if not isinstance(nxt[kind], int) or nxt[kind] < 1:
                    raise VideoError(f"store {path}: next.{kind} must be a positive integer")
            self.data = data
        else:
            self.data = {"checklist_runs": [], "publish_queue": [], "assets": [],
                         "next": {"run": 1, "vid": 1, "asset": 1}}
    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)
    def _id(self, kind, prefix):
        i = self.data["next"][kind]; self.data["next"][kind] += 1
        return f"{prefix}-{i:04d}"

    # checklist runs
    def checklist_create(self, title):
        if not str(title).strip():
            raise VideoError("title required")
        run = {"id": self._id("run", "run"), "title": title,
               "stages": {stage: {item: False for item in items}
                          for stage, items in CHECKLIST_TEMPLATE.items()}}
        self.data["checklist_runs"].append(run); self._save()
        return self._run_view(run)
    def _find_run(self, run_id):
        for r in self.data["checklist_runs"]:
            if r["id"] == run_id:
                return r
        raise VideoError(f"no checklist run {run_id}")
    def _run_view(self, run):
        total = sum(len(v) for v in run["stages"].values())
        done = sum(1 for v in run["stages"].values() for x in v.values() if x)
        return {**run, "progress": {"done": done, "total": total,
                "pct": round(100 * done / total, 1) if total else None},
                "complete": done == total, "published": False}
    def checklist_check(self, run_id, stage, item, done=True):
        run = self._find_run(run_id)
        if stage not in run["stages"] or item not in run["stages"][stage]:
            raise VideoError(f"unknown checklist item {stage}/{item}; "
                             f"stages: {list(run['stages'])}")
        run["stages"][stage][item] = bool(done); self._save()
        return self._run_view(run)
    def checklist_list(self):
        return {"runs": [self._run_view(r) for r in self.data["checklist_runs"]]}

    # publish queue (approval-gated; never uploads)
    def queue_add(self, title, platform=None, planned_for=None):
        if not str(title).strip():
            raise VideoError("title required")
        v = {"id": self._id("vid", "vid"), "title": title, "platform": platform,
             "planned_for": planned_for, "state": "draft", "approved_by": None,
             "published": False}
        self.data["publish_queue"].append(v); self._save(); return v
    def _find_vid(self, vid_id):
        for v in self.data["publish_queue"]:
            if v["id"] == vid_id:
                return v
        raise VideoError(f"no queue item {vid_id}")
    def queue_approve(self, vid_id, approved_by):
        if not str(approved_by or "").strip():
            raise VideoError("approval requires a named approver (--by Erik)")
        v = self._find_vid(vid_id)
        if v["state"] != "draft":
            raise VideoError(f"only draft can be approved (state={v['state']})")
        v["state"] = "approved"; v["approved_by"] = approved_by.strip()
        v["published"] = False; self._save(); return v
    def queue_ready(self, vid_id):
        v = self._find_vid(vid_id)
        if v["state"] != "approved":
            raise VideoError("ready_to_publish requires approved state first "
                             "(approval gate cannot be skipped)")
        v["state"] = "ready_to_publish"; v["published"] = False
        self._save(); return v
    def queue_list(self, state=None):
        items = [v for v in self.data["publish_queue"]
                 if not state or v["state"] == state]
        return {"queue": items, "count": len(items), "published": False,
                "note": "Approval-gated queue only. Nothing is uploaded or "
                        "published by this agent; Erik uploads manually."}

    # asset register
    def asset_add(self, name, asset_type, location=None, checksum=None, rights=None):
        if not str(name).strip() or not str(asset_type).strip():
            raise VideoError("asset name and type required")
        exists = None
        if location and not re.match(r"https?://", location):
            exists = Path(location).expanduser().exists()
        a = {"id": self._id("asset", "asset"), "name": name, "type": asset_type,
             "location": location,
             "local_file_exists": ({"value": exists, "available": True}
                                   if exists is not None else
                                   {"value": None, "available": False,
                                    "reason": "no local path supplied (URL/none); not fetched"}),
             "checksum_supplied": bool(checksum), "rights": rights or
             {"value": None, "available": False, "reason": "rights not supplied; verify before use"}}
        self.data["assets"].append(a); self._save(); return a
    def asset_list(self, asset_type=None):
        items = [a for a in self.data["assets"]
                 if not asset_type or a["type"] == asset_type]
        return {"assets": items, "count": len(items)}
