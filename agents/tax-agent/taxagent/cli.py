"""CLI: python3 -m taxagent <command> ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .estimate import checklist_state, deadlines, quarterly_estimate
from .tracker import load_records, summarize
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    loaded = load_records(EXAMPLES/"synthetic_records.csv")
    s = summarize(loaded); t = s["totals_by_type"]
    docs = json.loads((EXAMPLES/"synthetic_checklist.json").read_text())
    return {"demo": True,
      "data_label": "SYNTHETIC SAMPLE DATA - invented records, not Erik's tax data",
      "tracking": s,
      "quarterly_estimate_example": quarterly_estimate(
          t["income"], t["deduction"] + t["expense"], rate_pct=20,
          payments_made=600, quarters_remaining=2),
      "checklist": checklist_state(docs["items"]),
      "deadlines_2026": deadlines(2026, as_of="2026-01-01")}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="taxagent",
        description="Tax tracking/estimates (planning only, not tax advice/filing).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("track"); s.add_argument("file")
    s = sub.add_parser("estimate"); s.add_argument("--income", type=float, required=True)
    s.add_argument("--deductions", type=float, default=0)
    s.add_argument("--rate", type=float, default=None,
                   help="YOUR assumed effective rate % (none built in)")
    s.add_argument("--paid", type=float, default=0)
    s.add_argument("--quarters-remaining", type=int, default=4)
    s = sub.add_parser("checklist"); s.add_argument("file", help="JSON {items:[{name,status}]}")
    s = sub.add_parser("deadlines"); s.add_argument("--year", type=int, required=True)
    s.add_argument("--as-of"); s.add_argument("--user-file",
                   help="JSON list of {name, date} extra deadlines")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = _demo()
        elif a.cmd == "track": out = summarize(load_records(a.file))
        elif a.cmd == "estimate":
            out = quarterly_estimate(a.income, a.deductions, rate_pct=a.rate,
                    payments_made=a.paid, quarters_remaining=a.quarters_remaining)
        elif a.cmd == "checklist":
            data = json.loads(Path(a.file).read_text())
            out = checklist_state(data["items"] if isinstance(data, dict) else data)
            if isinstance(data, dict) and data.get("_label"):
                out["data_label"] = data["_label"]
        elif a.cmd == "deadlines":
            user = json.loads(Path(a.user_file).read_text()) if a.user_file else None
            out = deadlines(a.year, user_dates=user, as_of=a.as_of)
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__": raise SystemExit(main())
