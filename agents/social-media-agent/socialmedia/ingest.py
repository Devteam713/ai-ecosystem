"""Ingest CSV/JSON social exports Erik supplies (posts / audience).

Canonical post fields: timestamp, platform, post_id, text, likes, comments,
shares, saves, clicks, impressions, reach, campaign, hashtags, mentions.
Audience fields: timestamp, platform, followers, following.
Aliases auto-map; --map overrides. Unmapped stays absent -> unavailable
downstream, never invented. No network, no platform connectors.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

POST_FIELDS = ("timestamp", "platform", "post_id", "text", "likes",
               "comments", "shares", "saves", "clicks", "impressions",
               "reach", "campaign", "hashtags", "mentions")
AUDIENCE_FIELDS = ("timestamp", "platform", "followers", "following")
NUMERIC = {"likes", "comments", "shares", "saves", "clicks", "impressions",
           "reach", "followers", "following"}
ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": ("timestamp", "posted_at", "published_at", "created_at",
                  "date", "post_date", "datetime", "time", "day"),
    "platform": ("platform", "network", "channel", "site", "source"),
    "post_id": ("post_id", "id", "post_url", "url", "permalink"),
    "text": ("text", "content", "caption", "message", "post_text", "body",
             "title"),
    "likes": ("likes", "like_count", "reactions", "favorites", "hearts"),
    "comments": ("comments", "comment_count", "replies", "reply_count"),
    "shares": ("shares", "share_count", "reposts", "retweets", "forwards"),
    "saves": ("saves", "save_count", "bookmarks", "saved"),
    "clicks": ("clicks", "click_count", "link_clicks", "url_clicks"),
    "impressions": ("impressions", "impression_count", "views", "view_count",
                    "plays"),
    "reach": ("reach", "unique_views", "accounts_reached", "audience_reach"),
    "campaign": ("campaign", "campaign_name", "campaign_tag", "tag",
                 "series"),
    "hashtags": ("hashtags", "hashtag", "tags"),
    "mentions": ("mentions", "mention", "mentioned_accounts"),
    "followers": ("followers", "follower_count", "subscribers",
                  "subscriber_count", "audience", "total_followers"),
    "following": ("following", "following_count"),
}
# 'tags' could be campaign or hashtags: hashtags alias list wins only if a
# distinct campaign column exists is too clever; priority: campaign checked
# first in POST_FIELDS order, so a lone 'tag' -> campaign, 'tags' -> hashtags
# (campaign aliases use singular 'tag', hashtags plural 'tags').

_HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]+)")
_MENTION_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z0-9_.]+)")
_DT_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
               "%Y-%m-%dT%H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M",
               "%m/%d/%Y %H:%M", "%m/%d/%Y %I:%M %p", "%m/%d/%Y",
               "%d/%m/%Y %H:%M", "%d/%m/%Y")


class IngestError(ValueError):
    """Clean user-facing error (CLI exit 2)."""


def normalize_header(h) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def extract_hashtags(text: str | None) -> list[str]:
    if not text:
        return []
    seen, out = set(), []
    for m in _HASHTAG_RE.findall(str(text)):
        t = m.lower()
        if t not in seen:
            seen.add(t); out.append(t)
    return out


def extract_mentions(text: str | None) -> list[str]:
    if not text:
        return []
    seen, out = set(), []
    for m in _MENTION_RE.findall(str(text)):
        t = m.lower().rstrip(".")
        if t and t not in seen:
            seen.add(t); out.append(t)
    return out


def parse_tag_list(value, kind: str) -> list[str]:
    """Parse a hashtags/mentions cell: list, or space/comma/semicolon text."""
    if value is None:
        return []
    items = value if isinstance(value, (list, tuple)) else re.split(
        r"[\s,;|]+", str(value).strip())
    prefix = "#" if kind == "hashtags" else "@"
    seen, out = set(), []
    for it in items:
        t = str(it).strip().lstrip(prefix).lower().rstrip(".")
        t = re.sub(r"[^a-z0-9_.]", "", t)
        if t and t not in seen:
            seen.add(t); out.append(t)
    return out


def parse_number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("%", "")
    if not s or s.lower() in {"n/a", "na", "-", "null", "none"}:
        return None
    mult = 1.0
    if s[-1:].lower() in "kmb":
        mult = {"k": 1e3, "m": 1e6, "b": 1e9}[s[-1].lower()]
        s = s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return None


def parse_timestamp(value) -> tuple[datetime | None, bool]:
    """Return (datetime, has_time). Date-only -> midnight, has_time=False,
    so best-hour analysis can refuse instead of treating midnight as real."""
    if value is None or str(value).strip() == "":
        return None, False
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:  # epoch seconds
            return datetime.fromtimestamp(value, tz=timezone.utc), True
        except (OverflowError, OSError, ValueError):
            return None, False
    s = str(value).strip()
    iso = s.replace("Z", "+00:00") if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(iso)
        return dt, ("T" in s or " " in s)
    except ValueError:
        pass
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(s, fmt), ("%H" in fmt or "%I" in fmt)
        except ValueError:
            continue
    return None, False


def detect_mapping(columns, canonical) -> dict[str, str]:
    by_norm = {}
    for col in columns:
        by_norm.setdefault(normalize_header(col), col)
    mapping, used = {}, set()
    for canon in canonical:
        for alias in ALIASES[canon]:
            src = by_norm.get(alias)
            if src is not None and src not in used:
                mapping[canon] = src; used.add(src); break
    return mapping


def parse_map_override(text, canonical, columns) -> dict[str, str]:
    if not text:
        return {}
    out = {}
    for part in text.split(","):
        if "=" not in part:
            raise IngestError(f"bad --map entry {part!r}; use field=column")
        k, v = (x.strip() for x in part.split("=", 1))
        if k not in canonical:
            raise IngestError(
                f"unknown field {k!r}; canonical: {', '.join(canonical)}")
        if v not in columns:
            raise IngestError(
                f"column {v!r} not in file; columns: {', '.join(columns)}")
        out[k] = v
    return out


@dataclass
class Dataset:
    rows: list[dict] = field(default_factory=list)
    mapping: dict = field(default_factory=dict)
    columns: list = field(default_factory=list)
    synthetic: bool = False
    kind: str = "posts"
    parse_errors: dict = field(default_factory=dict)
    source: str = ""

    @property
    def canonical(self):
        return POST_FIELDS if self.kind == "posts" else AUDIENCE_FIELDS

    @property
    def row_count(self):
        return len(self.rows)

    def coverage(self) -> dict:
        stamps = [r["timestamp"] for r in self.rows if r.get("timestamp")]
        present = {f: sum(1 for r in self.rows if r.get(f) not in (None, "", []))
                   for f in self.mapping}
        return {
            "kind": self.kind, "source": self.source,
            "rows": self.row_count,
            "synthetic": self.synthetic,
            "data_label": ("SYNTHETIC SAMPLE DATA - generated example, not "
                           "real account records" if self.synthetic
                           else "user-supplied export"),
            "mapped_fields": dict(self.mapping),
            "missing_fields": [f for f in self.canonical
                               if f not in self.mapping],
            "non_empty_counts": present,
            "parse_errors": dict(self.parse_errors),
            "date_range": ([min(stamps).isoformat(), max(stamps).isoformat()]
                           if stamps else None),
            "platforms": sorted({r["platform"] for r in self.rows
                                 if r.get("platform")}),
        }


def _read_raw(path: Path):
    if not path.exists():
        raise IngestError(f"file not found: {path}")
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    synthetic = False
    if path.suffix.lower() == ".json" or text.lstrip().startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise IngestError(f"invalid JSON: {e}") from e
        if isinstance(data, dict):
            synthetic = bool(data.get("synthetic"))
            for key in ("records", "data", "rows", "posts"):
                if isinstance(data.get(key), list):
                    data = data[key]; break
            else:
                raise IngestError("JSON object needs a records/data/rows/posts list")
        if not isinstance(data, list) or not all(
                isinstance(r, dict) for r in data):
            raise IngestError("JSON must be a list of objects")
        columns = []
        for r in data:
            for k in r:
                if k not in columns:
                    columns.append(k)
        return data, columns, synthetic
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if "synthetic" in line.lower():
                synthetic = True
            continue
        lines.append(line)
    if not lines:
        raise IngestError("empty file")
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]),
                                      delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO("\n".join(lines)), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("CSV has no header row")
    return list(reader), [c for c in reader.fieldnames if c], synthetic


def load_dataset(path, kind: str = "posts", map_override: str | None = None) -> Dataset:
    p = Path(path)
    raw, columns, synthetic = _read_raw(p)
    canonical = POST_FIELDS if kind == "posts" else AUDIENCE_FIELDS
    mapping = detect_mapping(columns, canonical)
    mapping.update(parse_map_override(map_override, canonical, columns))
    ds = Dataset(mapping=mapping, columns=columns, synthetic=synthetic,
                 kind=kind, source=str(p))
    for raw_row in raw:
        row: dict = {}
        for canon, src in mapping.items():
            value = raw_row.get(src)
            if canon == "timestamp":
                dt, has_time = parse_timestamp(value)
                row["timestamp"], row["has_time"] = dt, has_time
                if value not in (None, "") and dt is None:
                    ds.parse_errors["timestamp"] = \
                        ds.parse_errors.get("timestamp", 0) + 1
            elif canon in NUMERIC:
                num = parse_number(value)
                row[canon] = num
                if value not in (None, "") and num is None:
                    ds.parse_errors[canon] = ds.parse_errors.get(canon, 0) + 1
            elif canon in ("hashtags", "mentions"):
                row[canon] = parse_tag_list(value, canon)
            elif canon == "platform":
                row[canon] = (str(value).strip().lower()
                              if value not in (None, "") else None)
            else:
                row[canon] = (str(value).strip()
                              if value not in (None, "") else None)
        if kind == "posts":
            # Derive tags from text only when no explicit column mapped;
            # record the source so reports never overclaim.
            for canon, fn in (("hashtags", extract_hashtags),
                              ("mentions", extract_mentions)):
                if canon not in mapping:
                    row[canon] = fn(row.get("text"))
                    row[canon + "_source"] = ("extracted_from_text"
                                              if "text" in mapping
                                              else "unavailable")
                else:
                    row[canon + "_source"] = "column"
        ds.rows.append(row)
    return ds
