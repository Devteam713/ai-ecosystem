"""CLI: python3 -m travel <command>. JSON stdout; exit 2 on input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (plan_trip, budget_tracker, itinerary, packing_state,
                   convert_currency)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _load(path): return json.loads(Path(path).read_text(encoding="utf-8"))

def demo():
    d = _load(EXAMPLES / "synthetic_trip.json"); t = d["trip"]
    plan = plan_trip(t["name"], t["start"], t["end"], t["destinations"], t["budget"])
    return {"demo": True, "data_label": d["_label"], "plan": plan,
            "budget": budget_tracker(t["budget"], d["expenses"], days=plan["days"]),
            "itinerary": itinerary(d["itinerary"]),
            "packing": packing_state(d["packing"]["items"], d["packing"]["packed"]),
            "currency": convert_currency(**{"amount": d["currency"]["amount"],
                "rate": d["currency"]["rate"],
                "from_currency": d["currency"]["from"],
                "to_currency": d["currency"]["to"]})}

def main(argv=None):
    p = argparse.ArgumentParser(prog="travel", description="Trip planning over supplied data. No booking.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    for name in ("plan", "budget", "itinerary", "packing"):
        sp = sub.add_parser(name); sp.add_argument("file", help="JSON input file")
    sp = sub.add_parser("convert"); sp.add_argument("amount", type=float)
    sp.add_argument("--rate", type=float, default=None, help="user-supplied rate")
    sp.add_argument("--from", dest="frm", default="?"); sp.add_argument("--to", default="?")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = demo()
        elif a.cmd == "convert":
            out = convert_currency(a.amount, a.rate, a.frm, a.to)
        else:
            d = _load(a.file)
            if a.cmd == "plan":
                t = d.get("trip", d)
                out = plan_trip(t["name"], t["start"], t["end"],
                                t["destinations"], t.get("budget"))
            elif a.cmd == "budget":
                out = budget_tracker(d["planned"], d["expenses"], d.get("days"))
            elif a.cmd == "itinerary":
                out = itinerary(d.get("itinerary", d.get("items", [])))
            else:
                pk = d.get("packing", d)
                out = packing_state(pk["items"], pk.get("packed", []))
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
