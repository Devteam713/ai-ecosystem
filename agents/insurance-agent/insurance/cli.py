"""CLI: python3 -m insurance <command> file ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .register import (claim_summary, coverage_gaps, load_json,
                       register_summary, renewal_alerts)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    data = load_json(EXAMPLES/"synthetic_policies.json")
    pols, claims = data["policies"], data["claims"]
    return {"demo": True, "data_label": data["_label"],
      "register": register_summary(pols),
      "renewals_as_of_2026-01-01": renewal_alerts(pols, as_of="2026-01-01", within_days=90),
      "coverage_gaps": coverage_gaps(pols, data["checklist"]),
      "claims_as_of_2026-01-31": claim_summary(claims, as_of="2026-01-31")}

def _policies(data):
    return data["policies"] if isinstance(data, dict) else data

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="insurance",
        description="Policy register / renewals / gaps / claims (tracking only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("register"); s.add_argument("file")
    s = sub.add_parser("renewals"); s.add_argument("file")
    s.add_argument("--as-of"); s.add_argument("--within-days", type=int, default=60)
    s = sub.add_parser("gaps"); s.add_argument("file")
    s.add_argument("--checklist", required=True,
                   help="comma list, e.g. auto,home,life,health")
    s = sub.add_parser("claims"); s.add_argument("file"); s.add_argument("--as-of")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = _demo()
        else:
            data = load_json(a.file)
            label = data.get("_label") if isinstance(data, dict) else None
            if a.cmd == "register": out = register_summary(_policies(data))
            elif a.cmd == "renewals":
                out = renewal_alerts(_policies(data), as_of=a.as_of,
                                     within_days=a.within_days)
            elif a.cmd == "gaps":
                out = coverage_gaps(_policies(data),
                        [c.strip() for c in a.checklist.split(",") if c.strip()])
            elif a.cmd == "claims":
                claims = data["claims"] if isinstance(data, dict) else data
                out = claim_summary(claims, as_of=a.as_of)
            if label: out["data_label"] = label
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__": raise SystemExit(main())
