"""Transparent keyword categorization rules (no ML, no guessing).

Each suggestion lists the exact keywords that matched and a score
(matched-keyword count). No match -> 'uncategorized', never a forced
label. An existing category in the export is kept and compared, not
overwritten.
"""
from __future__ import annotations

RULES = [  # order breaks ties: specific before general
    ("refund", ["refund", "money back", "chargeback", "return my payment"]),
    ("billing", ["invoice", "charged", "billing", "payment failed",
                 "subscription price", "receipt", "overcharged", "bill"]),
    ("account_access", ["password", "login", "log in", "locked out",
                        "two-factor", "2fa", "account access", "sign in",
                        "verification code"]),
    ("security", ["hacked", "unauthorized", "suspicious", "phishing",
                  "security", "breach", "fraud"]),
    ("shipping_delivery", ["delivery", "shipping", "tracking", "package",
                           "arrived", "shipment", "courier", "lost parcel"]),
    ("technical_bug", ["error", "bug", "crash", "not working", "broken",
                       "fails", "failure", "blank screen", "timeout",
                       "app freezes"]),
    ("feature_request", ["feature request", "would be nice", "please add",
                         "suggestion", "enhancement", "wish"]),
    ("complaint", ["complaint", "unacceptable", "terrible", "angry",
                   "disappointed", "worst"]),
    ("how_to", ["how do i", "how to", "where is", "instructions",
                "help me set up", "tutorial"]),
]


def categorize_text(subject, body):
    text = f"{subject or ''} {body or ''}".lower()
    if not text.strip():
        return {"category": None, "available": False,
                "reason": "subject and body missing - categorization unavailable",
                "matched_keywords": [], "score": 0}
    best, best_hits = None, []
    for category, keywords in RULES:
        hits = [k for k in keywords if k in text]
        if len(hits) > len(best_hits):
            best, best_hits = category, hits
    if best is None:
        return {"category": "uncategorized", "available": True,
                "reason": "no rule matched", "matched_keywords": [],
                "score": 0}
    return {"category": best, "available": True, "reason": "keyword rules",
            "matched_keywords": best_hits, "score": len(best_hits)}


def categorize_tickets(ds):
    results, counts, mismatches = [], {}, 0
    for row in ds.rows:
        suggestion = categorize_text(row.get("subject"), row.get("body"))
        existing = row.get("category")
        mismatch = bool(existing and suggestion["category"]
                        and existing.strip().lower().replace(" ", "_")
                        != suggestion["category"])
        mismatches += mismatch
        label = suggestion["category"] or "unavailable"
        counts[label] = counts.get(label, 0) + 1
        results.append({
            "ticket_id": row.get("ticket_id"),
            "subject": row.get("subject"),
            "existing_category": existing,
            "suggested": suggestion,
            "mismatch_with_existing": mismatch,
        })
    return {
        "method": "transparent keyword rules; existing categories are "
                  "compared, never overwritten",
        "suggested_counts": counts,
        "mismatches_with_existing": mismatches,
        "uncategorized": counts.get("uncategorized", 0),
        "unavailable": counts.get("unavailable", 0),
        "tickets": results,
    }
