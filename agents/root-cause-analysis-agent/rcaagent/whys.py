"""5-whys chain builder/validation over supplied answers only.
The chain is only as good as the supplied answers; this validates shape
(depth, gaps, repeats, blame language), it does not invent causes."""
from __future__ import annotations
from .ingest import get, as_list, text

BLAME_WORDS = ("fault", "blame", "negligent", "negligence", "careless",
               "stupid", "lazy", "incompetent", "should have known")

def _answers(data):
    raw = get(data, "whys", "five_whys", "chain", "why_chain")
    out = []
    for item in as_list(raw):
        if isinstance(item, dict):
            out.append(text(get(item, "because", "answer", "cause", "why")))
        else:
            out.append(text(item))
    return out

def build_whys(data):
    problem = text(get(data, "problem", "incident", "title", "summary"))
    answers = _answers(data)
    warnings, chain = [], []
    if not problem:
        warnings.append("problem statement unavailable (not supplied)")
    if not answers:
        warnings.append("no why-answers supplied; chain unavailable")
    seen = set()
    for i, ans in enumerate(answers, 1):
        entry = {"level": i, "question": f"Why {i}?", "because": ans}
        if ans is None:
            entry["status"] = "unavailable"
            warnings.append(f"why {i}: answer missing/unavailable")
        else:
            entry["status"] = "supplied"
            key = ans.lower()
            if key in seen:
                warnings.append(f"why {i}: repeats an earlier answer (possible loop)")
            seen.add(key)
            if len(ans.split()) < 3:
                warnings.append(f"why {i}: very short answer; may not explain mechanism")
            hits = [w for w in BLAME_WORDS if w in key]
            if hits:
                warnings.append(f"why {i}: blame language {hits}; reframe blamelessly "
                                "(describe the system condition, not a person)")
        chain.append(entry)
    supplied = [a for a in answers if a]
    depth = len(supplied)
    return {
        "basis": "supplied answers only; no causes inferred or invented",
        "problem": problem if problem else "unavailable",
        "chain": chain,
        "depth": depth,
        "depth_assessment": ("meets 5-whys depth" if depth >= 5 else
                             f"only {depth} of 5 whys supplied; root cause not yet established"
                             if depth else "unavailable"),
        "root_cause_candidate": supplied[-1] if supplied else "unavailable",
        "root_cause_label": ("candidate from supplied chain; confirm with evidence "
                             "before treating as established root cause"),
        "warnings": warnings,
    }
