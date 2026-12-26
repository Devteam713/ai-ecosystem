"""Desk Chief: aggregate the 9 seat verdicts into one paper decision.

Rules (fail-closed): a Risk-seat veto is absolute and overrides quorum,
score, and every approval. Any other seat's veto also blocks approval.
Approval needs quorum, enough approvals, a weighted score at/above the
floor, and a present, non-abstaining Risk seat. The chief authorizes a
PAPER fill only -- it executes nothing.
"""
from __future__ import annotations

from .common import InputError, clamp, is_number, opt_num, opt_str, round2

VERDICTS = ("approve", "reject", "veto", "abstain", "unavailable")
EXPECTED_SEATS = 9
MAX_PAPER_POSITION_PCT = 1.0  # of paper bankroll, per desk caps


def _parse_verdicts(data):
    if not isinstance(data, dict):
        raise InputError("input must be a JSON object with a 'verdicts' list")
    raw = data.get("verdicts")
    if not isinstance(raw, list) or not raw:
        raise InputError("'verdicts' must be a non-empty list (missing = "
                         "refused, never invented)")
    seen, out = set(), []
    for i, v in enumerate(raw):
        where = f"verdicts[{i}]"
        if not isinstance(v, dict):
            raise InputError(f"{where} must be an object")
        agent = opt_str(v, "agent", where)
        if not agent or not agent.strip():
            raise InputError(f"{where}.agent is required")
        agent = agent.strip()
        if agent.lower() in seen:
            raise InputError(f"duplicate verdict from seat {agent!r}; "
                             "one verdict per seat, refusing ambiguity")
        seen.add(agent.lower())
        verdict = opt_str(v, "verdict", where)
        if verdict is None or verdict.lower() not in VERDICTS:
            raise InputError(f"{where}.verdict must be one of "
                             f"{'/'.join(VERDICTS)}")
        score = opt_num(v, "score", where)
        if score is not None and not 0 <= score <= 100:
            raise InputError(f"{where}.score must be 0..100")
        conf = opt_num(v, "confidence", where)
        if conf is not None and not 0 < conf <= 1:
            raise InputError(f"{where}.confidence must be in (0, 1]")
        reasons = v.get("reasons", [])
        if not isinstance(reasons, list) or \
                not all(isinstance(r, str) for r in reasons):
            raise InputError(f"{where}.reasons must be a list of strings")
        out.append({"agent": agent, "verdict": verdict.lower(),
                    "score": score, "confidence": conf,
                    "is_risk_seat": "risk" in agent.lower(),
                    "reasons": reasons})
    return out


def decide(data, quorum=7, min_approvals=6, min_score=70.0):
    if not is_number(quorum) or int(quorum) != quorum or quorum < 1:
        raise InputError("quorum must be a positive integer")
    if not is_number(min_approvals) or int(min_approvals) != min_approvals \
            or min_approvals < 1:
        raise InputError("min_approvals must be a positive integer")
    if not is_number(min_score) or not 0 <= min_score <= 100:
        raise InputError("min_score must be 0..100")
    verdicts = _parse_verdicts(data)
    tally = {v: 0 for v in VERDICTS}
    for v in verdicts:
        tally[v["verdict"]] += 1
    counted = [v for v in verdicts
               if v["verdict"] in ("approve", "reject", "veto")]
    scored = [v for v in counted if v["score"] is not None]
    weighted = None
    if scored:
        wsum = sum(v["confidence"] or 1.0 for v in scored)
        weighted = sum(v["score"] * (v["confidence"] or 1.0)
                       for v in scored) / wsum
    risk_seats = [v for v in verdicts if v["is_risk_seat"]]
    risk_veto = any(v["verdict"] == "veto" for v in risk_seats)
    any_veto = tally["veto"] > 0
    risk_decided = any(v["verdict"] in ("approve", "reject", "veto")
                       for v in risk_seats)
    blockers, reasons = [], []
    if risk_veto:
        decision = "REJECT"
        reasons.append("Risk veto is absolute: it overrides quorum, score, "
                       "and every approval")
    elif any_veto:
        decision = "REJECT"
        vetoers = ", ".join(v["agent"] for v in verdicts
                            if v["verdict"] == "veto")
        reasons.append(f"veto from {vetoers} blocks approval (fail-closed)")
    elif not risk_seats:
        decision = "NO_DECISION"
        blockers.append("risk seat verdict missing: no approval without "
                        "Risk at the table (fail-closed)")
    elif not risk_decided:
        decision = "NO_DECISION"
        blockers.append("risk seat abstained/unavailable: no approval "
                        "without a Risk decision (fail-closed)")
    elif len(counted) < quorum:
        decision = "NO_DECISION"
        blockers.append(f"quorum not met: {len(counted)} counted verdicts "
                        f"< quorum {int(quorum)} (abstain/unavailable do "
                        "not count)")
    elif weighted is None:
        decision = "NO_DECISION"
        blockers.append("no scored verdicts: weighted score unavailable, "
                        "never estimated")
    elif tally["approve"] < min_approvals:
        decision = "REJECT"
        reasons.append(f"approvals {tally['approve']} < required "
                       f"{int(min_approvals)}")
    elif tally["approve"] <= tally["reject"]:
        decision = "REJECT"
        reasons.append("approvals do not outnumber rejects")
    elif weighted < min_score:
        decision = "REJECT"
        reasons.append(f"weighted score {weighted:.1f} < floor {min_score}")
    else:
        decision = "APPROVE_PAPER"
        reasons.append(f"quorum {len(counted)}/{EXPECTED_SEATS}, approvals "
                       f"{tally['approve']}, weighted score "
                       f"{weighted:.1f} >= {min_score}, no veto")
    # Paper fill authorization only; the chief executes nothing.
    bankroll = opt_num(data, "paper_bankroll_usd")
    proposed = opt_num(data, "proposed_size_usd")
    if bankroll is not None and bankroll <= 0:
        raise InputError("paper_bankroll_usd must be > 0")
    if proposed is not None and proposed <= 0:
        raise InputError("proposed_size_usd must be > 0")
    auth = {"authorized": False, "paper_only": True, "signed": False,
            "sent": False, "max_size_usd": None,
            "cap_pct_of_bankroll": MAX_PAPER_POSITION_PCT}
    if decision != "APPROVE_PAPER":
        auth["reason"] = "no paper fill authorized: decision is not APPROVE_PAPER"
    elif bankroll is None:
        auth["reason"] = ("paper_bankroll_usd unavailable: size cap cannot "
                          "be computed, authorization refused (fail-closed)")
    else:
        cap = bankroll * MAX_PAPER_POSITION_PCT / 100.0
        size = cap if proposed is None else min(proposed, cap)
        auth.update({"authorized": True, "max_size_usd": round2(size),
                     "cap_applied": bool(proposed and proposed > cap),
                     "reason": "paper fill authorized up to max_size_usd; "
                               "execution is a separate paper step, "
                               "nothing signed or sent"})
    cand = data.get("candidate") if isinstance(data.get("candidate"), dict) else {}
    return {
        "decision": decision,
        "verdict": ("approve" if decision == "APPROVE_PAPER"
                    else "reject" if decision == "REJECT" else "abstain"),
        "candidate": {"symbol": opt_str(cand, "symbol", "candidate"),
                      "address": opt_str(cand, "address", "candidate")},
        "tally": tally,
        "seats_reporting": len(verdicts),
        "expected_seats": EXPECTED_SEATS,
        "counted_verdicts": len(counted),
        "quorum_required": int(quorum),
        "quorum_met": len(counted) >= quorum,
        "min_approvals_required": int(min_approvals),
        "weighted_score": round2(weighted),
        "min_score_required": float(min_score),
        "scored_verdicts": len(scored),
        "risk_veto": risk_veto,
        "any_veto": any_veto,
        "risk_seat_present": bool(risk_seats),
        "blockers": blockers,
        "reasons": reasons,
        "seat_verdicts": [{"agent": v["agent"], "verdict": v["verdict"],
                           "score": v["score"]} for v in verdicts],
        "paper_fill_authorization": auth,
    }


RULES = {
    "expected_seats": EXPECTED_SEATS,
    "verdict_vocabulary": list(VERDICTS),
    "defaults": {"quorum": 7, "min_approvals": 6, "min_score": 70.0},
    "risk_veto": "absolute: overrides quorum, score, and all approvals",
    "any_veto": "blocks approval (fail-closed)",
    "missing_risk_seat": "NO_DECISION, never approval",
    "abstain_unavailable": "do not count toward quorum",
    "weighted_score": "confidence-weighted mean of scored counted verdicts",
    "paper_fill": "authorization only, capped at 1% of paper bankroll; "
                  "nothing executed, signed, or sent",
}
