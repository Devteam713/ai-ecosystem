"""Labeled eval: recall, gap/abstention, budget curve, silo isolation."""
from __future__ import annotations

from .core import MemoryStore

SEED = [
    ("Secrets never in chat", "API keys and credentials go in host env only, never pasted in chat or committed.", "global", "standard"),
    ("Deploy to Cloudflare free", "Ship the worker to Cloudflare free tier; verify health, privacy and terms return 200.", "project:demo", "decision"),
    ("Empty search proves nothing", "A bare empty mailbox search missed real mail; always search the explicit account first.", "global", "lesson"),
    ("Paper trading only", "Trading desks stay paper until fifty closed paper trades and explicit approval; max drawdown five percent.", "project:demo", "standard"),
    ("Private scratch notes", "Agent alpha private scratch: half-formed pricing idea, not shared.", "agent:alpha", "episode"),
    ("Pricing tiers", "Free, Home and Business pricing tiers; checkout stays fail-closed without payment secrets.", "project:demo", "fact"),
]
QUERIES = [  # (query, expected title substring or None for a true gap)
    ("where do credentials go", "Secrets"),
    ("ship release to cloudflare", "Deploy"),
    ("empty mailbox search missed mail", "Empty search"),
    ("paper trades drawdown limit", "Paper trading"),
    ("pricing checkout tiers", "Pricing"),
    ("quantum teleportation lattice", None),
    ("underwater basket weaving championship", None),
]


def run_eval() -> dict:
    store = MemoryStore(":memory:")
    for title, body, scope, kind in SEED:
        author = "alpha" if scope == "agent:alpha" else "eval"
        store.add(title, body, scope=scope, kind=kind, author=author,
                   authority=0.8)
    hits = {1: 0, 3: 0, 5: 0}
    rr, answerable, gap_ok, gaps = 0.0, 0, 0, 0
    rows = []
    for query, expected in QUERIES:
        found = store.search(query, agent="beta", project="demo", limit=5)
        titles = [r["title"] for r in found["results"]]
        if expected is None:
            gaps += 1
            ok = found["abstained"]
            gap_ok += int(ok)
            rows.append({"query": query, "expected": None,
                         "abstained": found["abstained"],
                         "uncovered": found["uncovered_terms"], "ok": ok})
            continue
        answerable += 1
        rank = next((i + 1 for i, t in enumerate(titles)
                     if expected.lower() in t.lower()), None)
        for k in hits:
            hits[k] += int(rank is not None and rank <= k)
        rr += 1 / rank if rank else 0
        rows.append({"query": query, "expected": expected, "rank": rank,
                     "coverage": found["coverage"],
                     "abstained": found["abstained"]})
    # Silo isolation: beta must never see alpha's private record.
    leak = store.search("private scratch pricing idea", agent="beta",
                        project="demo")
    leaked = any("Private scratch" in r["title"] for r in leak["results"])
    own = store.search("private scratch", agent="alpha", project="demo")
    own_sees = any("Private scratch" in r["title"] for r in own["results"])
    pack = store.pack("deploy pricing secrets", budget=200,
                      agent="beta", project="demo")
    ledger = store.gap_ledger()
    result = {
        "seed_records": len(SEED), "answerable": answerable, "gap_queries": gaps,
        "recall@1": round(hits[1] / answerable, 3),
        "recall@3": round(hits[3] / answerable, 3),
        "recall@5": round(hits[5] / answerable, 3),
        "mrr": round(rr / answerable, 3),
        "gap_abstention": f"{gap_ok}/{gaps}",
        "silo_isolation": {"beta_sees_alpha_private": leaked,
                           "alpha_sees_own_private": own_sees},
        "pack_example": {"budget": 200, "mass_captured": pack["mass_captured"],
                         "verdict": pack["verdict"],
                         "recommended_budget": pack["recommended_budget"]},
        "gap_ledger_top_uncovered": ledger["top_uncovered_terms"][:5],
        "rows": rows,
        "note": "small-n labeled set; harness is the point — rerun on your store",
    }
    result["pass"] = (result["recall@3"] >= 0.8 and gap_ok == gaps
                      and not leaked and own_sees)
    store.close()
    return result
