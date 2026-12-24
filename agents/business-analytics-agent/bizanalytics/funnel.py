"""Funnel conversion from explicit stage data. No stage field -> unavailable;
stages are never inferred from other columns."""
from __future__ import annotations

from .ingest import Dataset
from .kpis import _r, unavailable

# Canonical funnel order for well-known stage names; unknown stages keep
# first-appearance order after the known ones.
_KNOWN = ("visit", "view", "impression", "click", "lead", "signup",
          "sign_up", "register", "trial", "demo", "cart", "checkout",
          "purchase", "paid", "subscribe", "retained", "renewal")


def _rank(stage: str, appearance: int) -> tuple[int, int]:
    s = stage.strip().lower().replace(" ", "_").replace("-", "_")
    return (_KNOWN.index(s), 0) if s in _KNOWN else (len(_KNOWN), appearance)


def funnel(ds: Dataset) -> dict:
    if not ds.has("stage"):
        return unavailable(
            "no stage/funnel_stage column present; funnel conversion "
            "needs explicit stage data (one row per person/event per stage)")
    use_customers = ds.has("customer_id")
    seen: dict[str, set] = {}
    counts: dict[str, int] = {}
    order: list[str] = []
    for r in ds.rows:
        stage = r.get("stage")
        if stage is None:
            continue
        if stage not in counts:
            counts[stage] = 0
            seen[stage] = set()
            order.append(stage)
        counts[stage] += 1
        if r.get("customer_id") is not None:
            seen[stage].add(r["customer_id"])
    stages = sorted(order, key=lambda s: _rank(s, order.index(s)))
    basis = "unique customers per stage" if use_customers else \
        "rows per stage (no customer_id column)"
    n_of = (lambda s: len(seen[s])) if use_customers else (lambda s: counts[s])
    rows, first_n, prev_n = [], None, None
    for stage in stages:
        n = n_of(stage)
        if first_n is None:
            first_n = n
        rows.append({
            "stage": stage, "count": n,
            "conversion_from_previous_pct":
                _r(n / prev_n * 100) if prev_n else None,
            "conversion_from_first_pct":
                _r(n / first_n * 100) if first_n else None,
            "drop_off_from_previous":
                (prev_n - n) if prev_n is not None else None})
        prev_n = n
    overall = (_r(rows[-1]["count"] / first_n * 100)
               if rows and first_n else None)
    return {"available": True, "basis": basis, "stages": rows,
            "overall_conversion_pct": overall,
            "note": "stage order: known funnel names in canonical order, "
                    "unknown stages in first-appearance order"}
