"""Design review checklist runs: fixed checklist, human pass/fail/na answers.

The agent scores answers a reviewer supplies; it does not judge designs
itself. Unanswered items are reported, not assumed to pass.
"""
from __future__ import annotations

CHECKLIST = [
    {"id": "logo_clear_space", "category": "logo",
     "item": "Logo clear space and minimum size respected"},
    {"id": "logo_variant", "category": "logo",
     "item": "Correct logo variant for background (light/dark/mono)"},
    {"id": "colors_on_token", "category": "color",
     "item": "Only brand token colors used (consistency check clean)"},
    {"id": "contrast", "category": "color",
     "item": "Text/background contrast meets WCAG AA (4.5:1 body, 3:1 large)"},
    {"id": "fonts_on_token", "category": "typography",
     "item": "Only brand fonts used, correct weights"},
    {"id": "type_hierarchy", "category": "typography",
     "item": "Type scale/hierarchy follows typography tokens"},
    {"id": "spacing_grid", "category": "layout",
     "item": "Spacing follows the layout grid; alignment consistent"},
    {"id": "imagery_style", "category": "imagery",
     "item": "Imagery matches brand style; rights/license confirmed"},
    {"id": "voice_tone", "category": "copy",
     "item": "Copy matches brand voice; no off-brand claims"},
    {"id": "asset_versions", "category": "assets",
     "item": "Assets are current registered versions (inventory check)"},
    {"id": "accessibility", "category": "accessibility",
     "item": "Alt text / labels present; not color-only meaning"},
    {"id": "export_specs", "category": "delivery",
     "item": "Export format/size/color profile matches channel spec"},
]
VALID_ANSWERS = ("pass", "fail", "na")


def checklist() -> dict:
    return {"available": True, "item_count": len(CHECKLIST), "items": CHECKLIST,
            "valid_answers": list(VALID_ANSWERS)}


def run_review(answers: dict, reviewer: str = "", date: str = "",
               subject: str = "") -> dict:
    if not isinstance(answers, dict) or not answers:
        raise ValueError("answers must be a non-empty {item_id: pass|fail|na} object")
    known = {i["id"] for i in CHECKLIST}
    unknown = sorted(set(answers) - known)
    if unknown:
        raise ValueError(f"unknown checklist item(s): {', '.join(unknown)}; "
                         f"valid ids: {', '.join(sorted(known))}")
    bad = {k: v for k, v in answers.items() if v not in VALID_ANSWERS}
    if bad:
        raise ValueError(f"answers must be pass|fail|na, got: {bad}")
    passed = sorted(k for k, v in answers.items() if v == "pass")
    failed = sorted(k for k, v in answers.items() if v == "fail")
    na = sorted(k for k, v in answers.items() if v == "na")
    unanswered = sorted(known - set(answers))
    scored = len(passed) + len(failed)
    return {"available": True, "subject": subject or None,
            "reviewer": reviewer or None, "date": date or None,
            "pass": passed, "fail": failed, "na": na,
            "unanswered": unanswered,
            "score_pct": (round(100 * len(passed) / scored, 2)
                          if scored else None),
            "score_note": ("pass / (pass+fail); na and unanswered excluded"
                           if scored else
                           "unavailable: no pass/fail answers to score"),
            "complete": not unanswered,
            "verdict": ("fail" if failed else
                        "incomplete" if unanswered else "pass")}


def review_history(data: dict) -> dict:
    rows = data.get("reviews")
    if rows is None:
        return {"available": False, "reason": "no 'reviews' list in register"}
    runs = []
    for r in rows:
        try:
            runs.append(run_review(r.get("answers") or {},
                                   reviewer=r.get("reviewer", ""),
                                   date=r.get("date", ""),
                                   subject=r.get("subject", "")))
        except ValueError as e:
            runs.append({"available": False, "reason": str(e),
                         "date": r.get("date")})
    return {"available": True, "review_count": len(rows), "runs": runs}
