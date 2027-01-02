"""Agent Memory System — one store, shared scopes, visible retrieval gaps.

Extends Project Memory (pmemory datapack) rather than replacing it:
import a datapack once, then every agent/tool reads/writes the same
single SQLite file (stdlib sqlite3 + FTS5). No vector DB, no RAG
pipeline, no conversation store, no network, no third-party packages.

Three problems, three mechanisms:
1. Retrieval quality paradox -> every search returns score breakdown,
   term coverage, uncovered terms, an abstention flag when evidence is
   weak, and a budget advisor (relevance mass captured vs tokens).
   Every search is logged; the gap ledger aggregates what agents asked
   that memory could not answer.
2. Context silos -> scopes: global / project:<name> / agent:<id>
   (private). An agent sees global + its project + its own private
   records, never another agent's private records. Promotion out of a
   private scope requires explicit approval. Handoff packets and a
   change feed (since=<seq>) move context between agents explicitly.
3. Infrastructure inefficiency -> one file. Content-hash dedup,
   supersede chains instead of copies, checksummed single-file bundle
   export/import, cost report (packed vs full-dump tokens), and a
   verify-local import scan proving stdlib-only / zero network.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import time
import uuid
from collections import Counter
from pathlib import Path

SCHEMA_VERSION = 1
KINDS = {"standard", "decision", "lesson", "convention", "fact",
         "episode", "handoff", "preference"}
STOP = set("the a an and or of to in for on with is are be as at by it "
           "this that from into not no do does how what when where which "
           "who why can should would i we you they he she".split())
SYNONYMS = {
    "secret": ["credential", "key", "token", "password"],
    "credential": ["secret", "key", "token"],
    "deploy": ["ship", "release", "publish"],
    "ship": ["deploy", "release"],
    "test": ["verify", "check", "validate"],
    "verify": ["test", "check"],
    "error": ["failure", "bug", "crash"],
    "failure": ["error", "bug"],
    "price": ["pricing", "cost"],
    "pricing": ["price", "cost"],
    "agent": ["agents"],
    "agents": ["agent"],
    "memory": ["recall", "context"],
    "context": ["memory"],
    "database": ["db", "store", "storage"],
    "store": ["database", "storage"],
}
SECRET_PATTERNS = [
    re.compile(r"(?i)\b(api[_-]?key|secret|password|passwd|token|private[_-]?key)\s*[:=]\s*\S{8,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)\b(seed phrase|mnemonic)\s*[:=]"),
]
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-]*")


class MemoryError_(Exception):
    pass


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall((text or "").lower())
            if t not in STOP and len(t) > 1]


def estimate_tokens(text: str) -> int:
    return max(1, math.ceil(len(text or "") / 4))


def refuse_secrets(*texts: str) -> None:
    for text in texts:
        for pat in SECRET_PATTERNS:
            if pat.search(text or ""):
                raise MemoryError_("secret-shaped input refused, never stored or echoed")


def _now() -> float:
    return time.time()


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def visible_scopes(agent: str | None = None,
                   project: str | None = None) -> list[str]:
    scopes = ["global"]
    if project:
        scopes.append(f"project:{project}")
    if agent:
        scopes.append(f"agent:{agent}")
    return scopes


class MemoryStore:
    """Single-file shared memory. One SQLite file is the whole stack."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if str(path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        # DELETE journal (default): literally one file on disk, no
        # -wal/-shm sidecars. Concurrent writers serialize via SQLite
        # locking; busy_timeout rides out short contention.
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA busy_timeout=5000")
        self._init_schema()

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _init_schema(self):
        c = self.db
        c.executescript("""
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS records(
          id TEXT PRIMARY KEY, scope TEXT NOT NULL, kind TEXT NOT NULL,
          title TEXT NOT NULL, body TEXT NOT NULL, tags TEXT NOT NULL,
          authority REAL NOT NULL DEFAULT 0.5, author TEXT NOT NULL,
          source TEXT NOT NULL DEFAULT '', content_hash TEXT NOT NULL,
          supersedes TEXT, superseded_by TEXT,
          created_at REAL NOT NULL, updated_at REAL NOT NULL,
          expires_at REAL, UNIQUE(scope, content_hash));
        CREATE TABLE IF NOT EXISTS changes(
          seq INTEGER PRIMARY KEY AUTOINCREMENT, record_id TEXT,
          action TEXT NOT NULL, scope TEXT NOT NULL, author TEXT NOT NULL,
          detail TEXT NOT NULL DEFAULT '', at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS query_log(
          id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL,
          agent TEXT, project TEXT, coverage REAL, top_score REAL,
          result_count INTEGER, uncovered TEXT, abstained INTEGER,
          at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS handoffs(
          id TEXT PRIMARY KEY, from_agent TEXT NOT NULL,
          to_agent TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
          record_ids TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
          created_at REAL NOT NULL, accepted_at REAL);
        """)
        try:
            c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS records_fts "
                      "USING fts5(title, body, tags, record_id UNINDEXED, "
                      "scope UNINDEXED)")
            self.fts = True
        except sqlite3.OperationalError:
            self.fts = False
        c.execute("INSERT OR IGNORE INTO meta VALUES('schema_version',?)",
                  (str(SCHEMA_VERSION),))
        c.commit()

    # -- write ---------------------------------------------------------
    def add(self, title, body, *, scope="global", kind="fact",
            author="unknown", tags=None, authority=0.5, source="",
            supersedes=None, expires_at=None) -> dict:
        refuse_secrets(title, body, source)
        if kind not in KINDS:
            raise MemoryError_(f"kind must be one of {sorted(KINDS)}")
        if not (scope == "global" or scope.startswith(("project:", "agent:"))):
            raise MemoryError_("scope must be global, project:<name>, or agent:<id>")
        if scope.startswith("agent:") and scope != f"agent:{author}":
            raise MemoryError_("an agent may only write its own private scope")
        if not title.strip() or not body.strip():
            raise MemoryError_("title and body are required")
        authority = min(1.0, max(0.0, float(authority)))
        tags = list(tags or [])
        chash = hashlib.sha256(
            f"{kind}\n{title.strip().lower()}\n{body.strip()}".encode()).hexdigest()
        existing = self.db.execute(
            "SELECT * FROM records WHERE scope=? AND content_hash=?",
            (scope, chash)).fetchone()
        if existing:
            return {"id": existing["id"], "deduped": True, "scope": scope,
                    "conflicts": self._conflicts(title, body, scope)}
        rid = _id(kind)
        now = _now()
        self.db.execute(
            "INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, scope, kind, title.strip(), body.strip(), json.dumps(tags),
             authority, author, source, chash, supersedes, None, now, now,
             expires_at))
        if self.fts:
            self.db.execute("INSERT INTO records_fts VALUES(?,?,?,?,?)",
                            (title, body, " ".join(tags), rid, scope))
        if supersedes:
            self.db.execute("UPDATE records SET superseded_by=? WHERE id=?",
                            (rid, supersedes))
        self._change(rid, "supersede" if supersedes else "add", scope, author,
                     title.strip())
        self.db.commit()
        return {"id": rid, "deduped": False, "scope": scope,
                "conflicts": self._conflicts(title, body, scope, exclude=rid)}

    def _conflicts(self, title, body, scope, exclude=None):
        """Same normalized title, different body, overlapping scope."""
        rows = self.db.execute(
            "SELECT id,scope,title,body FROM records WHERE superseded_by IS NULL"
        ).fetchall()
        out = []
        nt = " ".join(tokens(title))
        for r in rows:
            if r["id"] == exclude or r["body"].strip() == body.strip():
                continue
            if " ".join(tokens(r["title"])) == nt and (
                    r["scope"] == scope or r["scope"] == "global"
                    or scope == "global"):
                out.append({"id": r["id"], "scope": r["scope"],
                            "title": r["title"],
                            "note": "same title, different body — supersede or reconcile, never silent"})
        return out

    def _change(self, record_id, action, scope, author, detail=""):
        self.db.execute(
            "INSERT INTO changes(record_id,action,scope,author,detail,at) "
            "VALUES(?,?,?,?,?,?)", (record_id, action, scope, author, detail, _now()))

    def promote(self, record_id, to_scope, *, author, approved=False) -> dict:
        """Move a record out of a private/project scope. Approval-gated."""
        row = self.get(record_id)
        if not row:
            raise MemoryError_("record not found")
        if row["scope"] == to_scope:
            return {"id": record_id, "scope": to_scope, "moved": False}
        if not approved:
            return {"id": record_id, "scope": row["scope"], "moved": False,
                    "gate": f"promotion to {to_scope} needs explicit approval; "
                            "private context never leaks by default"}
        refuse_secrets(row["title"], row["body"])
        self.db.execute("UPDATE records SET scope=?, updated_at=? WHERE id=?",
                        (to_scope, _now(), record_id))
        if self.fts:
            self.db.execute("UPDATE records_fts SET scope=? WHERE record_id=?",
                            (to_scope, record_id))
        self._change(record_id, "promote", to_scope, author,
                     f"{row['scope']} -> {to_scope}")
        self.db.commit()
        return {"id": record_id, "scope": to_scope, "moved": True}

    def get(self, record_id) -> dict | None:
        row = self.db.execute("SELECT * FROM records WHERE id=?",
                              (record_id,)).fetchone()
        return self._row(row) if row else None

    @staticmethod
    def _row(r) -> dict:
        d = dict(r)
        d["tags"] = json.loads(d["tags"])
        return d

    def _visible(self, agent, project, include_superseded=False):
        scopes = visible_scopes(agent, project)
        q = ("SELECT * FROM records WHERE scope IN (%s)" %
             ",".join("?" * len(scopes)))
        if not include_superseded:
            q += " AND superseded_by IS NULL"
        q += " AND (expires_at IS NULL OR expires_at > ?)"
        return [self._row(r) for r in
                self.db.execute(q, (*scopes, _now())).fetchall()], scopes

    # -- retrieval: the paradox, made visible --------------------------
    def search(self, query, *, agent=None, project=None, limit=10,
               log=True) -> dict:
        refuse_secrets(query)
        records, scopes = self._visible(agent, project)
        qterms = tokens(query)
        expanded = {}
        for t in qterms:
            expanded[t] = 1.0
            for s in SYNONYMS.get(t, []):
                expanded.setdefault(s, 0.6)
        corpus = []
        df = Counter()
        for rec in records:
            rt = tokens(rec["title"] + " " + rec["body"] + " " +
                        " ".join(rec["tags"]))
            title_t = set(tokens(rec["title"]))
            corpus.append((rec, Counter(rt), title_t))
            for t in set(rt):
                df[t] += 1
        n = max(1, len(records))
        vocab = set(df)
        covered = [t for t in qterms
                   if t in vocab or any(s in vocab for s in SYNONYMS.get(t, []))]
        uncovered = [t for t in qterms if t not in covered]
        coverage = (len(covered) / len(qterms)) if qterms else 0.0
        avg_len = (sum(sum(c.values()) for _, c, _ in corpus) / n) if corpus else 1
        results = []
        for rec, counts, title_t in corpus:
            tfidf = bm25 = 0.0
            dl = max(1, sum(counts.values()))
            for term, weight in expanded.items():
                tf = counts.get(term, 0)
                if not tf:
                    continue
                idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                tfidf += weight * (1 + math.log(tf)) * idf
                bm25 += weight * idf * (tf * 2.2) / (
                    tf + 1.2 * (0.25 + 0.75 * dl / avg_len))
                if term in title_t:
                    tfidf += weight * 0.5 * idf
            if tfidf <= 0:
                continue
            base = 0.65 * tfidf + 0.35 * bm25
            age_days = max(0.0, (_now() - rec["updated_at"]) / 86400)
            recency = math.exp(-age_days / 365.0)
            multiplier = 0.85 + 0.15 * rec["authority"] + 0.10 * recency
            multiplier = min(1.15, multiplier)
            results.append({
                "id": rec["id"], "scope": rec["scope"], "kind": rec["kind"],
                "title": rec["title"], "body": rec["body"],
                "tags": rec["tags"], "author": rec["author"],
                "score": round(base * multiplier, 4),
                "breakdown": {"tfidf": round(tfidf, 4),
                              "bm25": round(bm25, 4),
                              "authority_recency_multiplier": round(multiplier, 3)}})
        results.sort(key=lambda r: -r["score"])
        total_mass = sum(r["score"] for r in results) or 0.0
        top = results[0]["score"] if results else 0.0
        # Normalize confidence against the best possible-ish scale so the
        # abstention rule is stable as the corpus grows.
        confidence = round(min(1.0, top / (top + 2.0)) * (0.5 + 0.5 * coverage), 3) \
            if results else 0.0
        abstained = (not results) or coverage < 0.34 or confidence < 0.18
        out = {
            "query": query, "scopes_searched": scopes,
            "records_visible": len(records),
            "results": results[:limit],
            "coverage": round(coverage, 3), "covered_terms": covered,
            "uncovered_terms": uncovered, "confidence": confidence,
            "abstained": abstained,
            "gap_note": ("memory cannot answer this reliably — capture a "
                         "record for: " + ", ".join(uncovered)
                         if abstained and uncovered else
                         "weak evidence — treat results as leads, not answers"
                         if abstained else None),
            "relevance_mass_total": round(total_mass, 4),
        }
        if log:
            self.db.execute(
                "INSERT INTO query_log(query,agent,project,coverage,top_score,"
                "result_count,uncovered,abstained,at) VALUES(?,?,?,?,?,?,?,?,?)",
                (query, agent, project, coverage, top, len(results),
                 json.dumps(uncovered), int(abstained), _now()))
            self.db.commit()
        return out

    def pack(self, task, *, budget=800, agent=None, project=None) -> dict:
        """Context pack under a token budget, with the paradox quantified."""
        found = self.search(task, agent=agent, project=project, limit=100)
        packed, used, mass = [], 0, 0.0
        for r in found["results"]:
            cost = estimate_tokens(r["title"] + "\n" + r["body"])
            if used + cost > budget and packed:
                continue
            packed.append({**r, "tokens_est": cost})
            used += cost
            mass += r["score"]
        total = found["relevance_mass_total"] or 0.0
        captured = round(mass / total, 3) if total else 0.0
        curve = []
        for b in (200, 400, 800, 1200, 2000, 4000):
            u = m = 0.0
            cnt = 0
            for r in found["results"]:
                cost = estimate_tokens(r["title"] + "\n" + r["body"])
                if u + cost > b and cnt:
                    continue
                u += cost; m += r["score"]; cnt += 1
            curve.append({"budget": b, "tokens_used": int(u),
                          "mass_captured": round(m / total, 3) if total else 0.0})
        recommended = next((c["budget"] for c in curve
                            if c["mass_captured"] >= 0.90), 4000)
        verdict = ("too_small" if captured < 0.70 else
                   "too_large" if budget > recommended * 2 and captured >= 0.90
                   else "right_sized")
        return {"task": task, "budget": budget, "tokens_used": used,
                "mass_captured": captured, "verdict": verdict,
                "recommended_budget": recommended, "budget_curve": curve,
                "abstained": found["abstained"],
                "uncovered_terms": found["uncovered_terms"],
                "coverage": found["coverage"], "packed": packed}

    def gap_ledger(self, limit=20) -> dict:
        rows = self.db.execute(
            "SELECT * FROM query_log ORDER BY at DESC LIMIT 500").fetchall()
        term_freq = Counter()
        weak = []
        for r in rows:
            for t in json.loads(r["uncovered"] or "[]"):
                term_freq[t] += 1
            if r["abstained"]:
                weak.append({"query": r["query"], "agent": r["agent"],
                             "coverage": r["coverage"],
                             "uncovered": json.loads(r["uncovered"] or "[]")})
        return {"queries_logged": len(rows),
                "abstained_queries": len(weak),
                "top_uncovered_terms": term_freq.most_common(limit),
                "recent_weak_queries": weak[:limit],
                "capture_suggestions": [
                    f"capture a record covering '{t}' ({c} asks)"
                    for t, c in term_freq.most_common(10)]}

    # -- silos: feed + handoffs ----------------------------------------
    def feed(self, *, since=0, agent=None, project=None, limit=100) -> dict:
        scopes = visible_scopes(agent, project)
        rows = self.db.execute(
            "SELECT * FROM changes WHERE seq>? AND scope IN (%s) "
            "ORDER BY seq LIMIT ?" % ",".join("?" * len(scopes)),
            (since, *scopes, limit)).fetchall()
        items = [dict(r) for r in rows]
        return {"since": since, "scopes": scopes, "changes": items,
                "next_since": items[-1]["seq"] if items else since}

    def handoff(self, from_agent, to_agent, title, body, record_ids=None):
        refuse_secrets(title, body)
        record_ids = list(record_ids or [])
        for rid in record_ids:
            rec = self.get(rid)
            if not rec:
                raise MemoryError_(f"handoff record not found: {rid}")
            if rec["scope"] not in visible_scopes(from_agent) and \
                    not rec["scope"].startswith("project:"):
                raise MemoryError_("sender cannot hand off a record it cannot see")
        hid = _id("handoff")
        self.db.execute("INSERT INTO handoffs VALUES(?,?,?,?,?,?, 'open',?,NULL)",
                        (hid, from_agent, to_agent, title, body,
                         json.dumps(record_ids), _now()))
        self.db.commit()
        return {"id": hid, "from": from_agent, "to": to_agent,
                "records": record_ids, "status": "open"}

    def accept_handoff(self, handoff_id, *, agent) -> dict:
        row = self.db.execute("SELECT * FROM handoffs WHERE id=?",
                              (handoff_id,)).fetchone()
        if not row:
            raise MemoryError_("handoff not found")
        if row["to_agent"] != agent:
            raise MemoryError_("handoff is addressed to another agent")
        if row["status"] != "open":
            return {"id": handoff_id, "status": row["status"], "already": True}
        self.db.execute(
            "UPDATE handoffs SET status='accepted', accepted_at=? WHERE id=?",
            (_now(), handoff_id))
        self.db.commit()
        # Land it in the recipient's private scope as an episode: explicit
        # transfer, no silent sharing.
        landed = self.add(
            f"Handoff: {row['title']}",
            row["body"] + f"\n[from {row['from_agent']}, records: "
            f"{row['record_ids']}]",
            scope=f"agent:{agent}", kind="episode", author=agent,
            source=f"handoff:{handoff_id}")
        return {"id": handoff_id, "status": "accepted",
                "landed_record": landed["id"]}

    # -- infra: one file, bundle, cost, stats --------------------------
    def stats(self) -> dict:
        total = self.db.execute("SELECT COUNT(*) c FROM records").fetchone()["c"]
        by_scope = {r["scope"]: r["c"] for r in self.db.execute(
            "SELECT scope, COUNT(*) c FROM records GROUP BY scope")}
        by_kind = {r["kind"]: r["c"] for r in self.db.execute(
            "SELECT kind, COUNT(*) c FROM records GROUP BY kind")}
        size = (self.path.stat().st_size
                if str(self.path) != ":memory:" and self.path.exists() else 0)
        return {"store": str(self.path), "one_file": True, "fts5": self.fts,
                "records": total, "by_scope": by_scope, "by_kind": by_kind,
                "file_bytes": size,
                "queries_logged": self.db.execute(
                    "SELECT COUNT(*) c FROM query_log").fetchone()["c"],
                "changes": self.db.execute(
                    "SELECT COUNT(*) c FROM changes").fetchone()["c"],
                "stack": "stdlib sqlite3+FTS5 only — no vector DB, RAG "
                         "pipeline, conversation store, or network service"}

    def cost(self, tasks, *, budget=800, agent=None, project=None,
             price_per_1k=0.0) -> dict:
        records, _ = self._visible(agent, project)
        full = sum(estimate_tokens(r["title"] + "\n" + r["body"])
                   for r in records)
        rows, packed_total = [], 0
        for task in tasks:
            p = self.pack(task, budget=budget, agent=agent, project=project)
            packed_total += p["tokens_used"]
            rows.append({"task": task, "packed_tokens": p["tokens_used"],
                         "mass_captured": p["mass_captured"],
                         "verdict": p["verdict"]})
        naive = full * max(1, len(tasks))
        saved = naive - packed_total
        return {"visible_records": len(records),
                "full_dump_tokens_per_task": full, "tasks": rows,
                "naive_total_tokens": naive, "packed_total_tokens": packed_total,
                "tokens_saved": saved,
                "saved_pct": round(100 * saved / naive, 1) if naive else 0.0,
                "est_money_saved": round(saved / 1000 * price_per_1k, 4)
                if price_per_1k else None,
                "note": "token counts are chars/4 estimates, labeled as such"}

    def export_bundle(self, out_path) -> dict:
        rows = [self._row(r) for r in
                self.db.execute("SELECT * FROM records ORDER BY created_at")]
        payload = {"schema_version": SCHEMA_VERSION, "exported_at": _now(),
                   "records": rows}
        blob = json.dumps(payload, sort_keys=True).encode()
        bundle = {"sha256": hashlib.sha256(blob).hexdigest(),
                  "payload": payload}
        Path(out_path).write_text(json.dumps(bundle, indent=1))
        return {"path": str(out_path), "records": len(rows),
                "sha256": bundle["sha256"]}

    def import_bundle(self, in_path, *, author="import") -> dict:
        bundle = json.loads(Path(in_path).read_text())
        blob = json.dumps(bundle["payload"], sort_keys=True).encode()
        if hashlib.sha256(blob).hexdigest() != bundle.get("sha256"):
            raise MemoryError_("bundle checksum mismatch — refusing tampered import")
        added = deduped = 0
        for rec in bundle["payload"]["records"]:
            # Imported private records stay private to their author scope.
            r = self.add(rec["title"], rec["body"], scope=rec["scope"],
                         kind=rec["kind"], author=rec["author"],
                         tags=rec["tags"], authority=rec["authority"],
                         source=rec.get("source", "bundle"))
            added += 0 if r["deduped"] else 1
            deduped += 1 if r["deduped"] else 0
        return {"added": added, "deduped": deduped, "sha256_verified": True}

    def import_datapack(self, datapack_path, *, project=None) -> dict:
        """Bridge from Project Memory: pmemory datapack.json -> this store."""
        data = json.loads(Path(datapack_path).read_text())
        project = project or data.get("project") or "default"
        scope = f"project:{project}"
        mapping = [("standards", "standard"), ("decisions", "decision"),
                   ("lessons", "lesson"), ("conventions", "convention")]
        added = deduped = 0
        for section, kind in mapping:
            for rec in data.get(section, []):
                body = rec.get("text") or "\n".join(
                    str(rec.get(k, "")) for k in
                    ("context", "decision", "consequences", "broke", "fix",
                     "guardrail") if rec.get(k))
                r = self.add(rec.get("title", "untitled"), body or rec["title"],
                             scope=scope, kind=kind, author="pmemory-import",
                             tags=rec.get("tags", []),
                             authority=0.9 if rec.get("severity") == "critical"
                             else 0.7,
                             source=rec.get("source", "pmemory datapack"))
                added += 0 if r["deduped"] else 1
                deduped += 1 if r["deduped"] else 0
        return {"project": project, "scope": scope, "added": added,
                "deduped": deduped}


def verify_local(package_dir=None) -> dict:
    """Prove the infra claim: scan own imports, stdlib only, no network."""
    import ast
    import sys
    root = Path(package_dir or Path(__file__).parent)
    stdlib = set(sys.stdlib_module_names)
    network = {"socket", "urllib", "http", "requests", "httpx", "ftplib",
               "smtplib", "telnetlib", "websocket", "websockets"}
    imports, violations = set(), []
    for py in sorted(root.rglob("*.py")):
        tree = ast.parse(py.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                imports.add(name)
                if name in network:
                    violations.append(f"{py.name}: network import {name}")
                elif name not in stdlib and name != "agentmemory":
                    violations.append(f"{py.name}: non-stdlib import {name}")
    return {"imports": sorted(imports), "violations": violations,
            "stdlib_only": not violations, "network_modules": sorted(
                imports & network),
            "claim": "one SQLite file; no DB server, vector store, RAG "
                     "pipeline, conversation store, or network to run"}
