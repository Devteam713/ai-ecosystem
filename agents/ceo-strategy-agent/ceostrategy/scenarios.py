"""Scenario planner: base / bull / bear from explicit assumptions only.

Each case needs growth_pct_per_period; margin_pct and probability are
optional and, when absent, profit / probability-weighting are reported
unavailable. Probabilities are never silently normalized: they must sum
to 1 (within 0.01) or the weighted result is unavailable with the sum.
Outputs are arithmetic on the stated assumptions, not forecasts."""
from __future__ import annotations

CASES = ("base", "bull", "bear")


def _num(value):
    return float(value) if isinstance(value, (int, float)) \
        and not isinstance(value, bool) else None


def run_scenario(scn: dict) -> dict:
    base_value, periods = _num(scn.get("base_value")), scn.get("periods")
    assumptions = scn.get("assumptions") or {}
    out = {"id": scn.get("id"), "name": scn.get("name"),
           "metric": scn.get("metric"), "unit": scn.get("unit"),
           "base_value": base_value, "periods": periods,
           "period_label": scn.get("period_label", "period"),
           "assumptions_echoed": assumptions,
           "notes": scn.get("notes")}
    if base_value is None or not isinstance(periods, int) or periods < 1:
        return {**out, "available": False,
                "reason": "needs numeric base_value and integer "
                          "periods >= 1"}
    cases, problems = {}, []
    for case in CASES:
        a = assumptions.get(case) or {}
        growth = _num(a.get("growth_pct_per_period"))
        if growth is None:
            problems.append(f"{case}: growth_pct_per_period missing")
            continue
        if growth <= -100:
            problems.append(f"{case}: growth must be > -100%")
            continue
        margin, prob = _num(a.get("margin_pct")), _num(a.get("probability"))
        values, value = [], base_value
        for _ in range(periods):
            value *= (1 + growth / 100.0)
            values.append(round(value, 2))
        cases[case] = {
            "growth_pct_per_period": growth, "margin_pct": margin,
            "probability": prob, "values_by_period": values,
            "final_value": values[-1],
            "cumulative_value": round(sum(values), 2),
            "final_profit": round(values[-1] * margin / 100.0, 2)
            if margin is not None else None,
            "final_profit_reason": None if margin is not None else
            "margin_pct not supplied for this case",
            "drivers": a.get("drivers"),
        }
    if problems:
        return {**out, "available": False,
                "reason": "; ".join(problems), "cases": cases}
    base_final = cases["base"]["final_value"]
    for case in ("bull", "bear"):
        cases[case]["delta_vs_base_final"] = round(
            cases[case]["final_value"] - base_final, 2)
        cases[case]["delta_vs_base_pct"] = round(
            (cases[case]["final_value"] / base_final - 1) * 100, 2) \
            if base_final else None
    probs = [cases[c]["probability"] for c in CASES]
    if any(p is None for p in probs):
        weighted, weighted_reason = None, \
            "probability not supplied for every case"
    elif abs(sum(probs) - 1.0) > 0.01:
        weighted, weighted_reason = None, \
            f"probabilities sum to {round(sum(probs), 4)}, not 1; " \
            "not normalized silently"
    else:
        weighted = round(sum(cases[c]["probability"]
                             * cases[c]["final_value"] for c in CASES), 2)
        weighted_reason = None
    return {**out, "available": True, "cases": cases,
            "probability_weighted_final": weighted,
            "probability_weighted_reason": weighted_reason,
            "method": "value compounds at the stated "
                      "growth_pct_per_period; arithmetic on supplied "
                      "assumptions, not a forecast"}


def scenario_report(store: dict) -> dict:
    scenarios = [run_scenario(s) for s in store.get("scenarios") or []]
    if not scenarios:
        return {"available": False, "reason": "no scenarios supplied",
                "scenarios": []}
    return {"available": True, "scenario_count": len(scenarios),
            "scenarios": scenarios}
