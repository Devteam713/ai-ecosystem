"""CLI: python3 -m grants <command>. JSON stdout; exit 2 on input error.
Nothing is auto-submitted."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (tracker_summary, deadline_alerts, eligibility_score,
                   application_pack, submission_log)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def demo():
    d = json.loads((EXAMPLES / "synthetic_grants.json").read_text())
    return {"demo": True, "data_label": d["_label"],
            "tracker": tracker_summary(d["opportunities"]),
            "deadlines": deadline_alerts(d["opportunities"], today=d["today"]),
            "eligibility": eligibility_score(d["eligibility"]),
            "pack": application_pack(d["pack"]["required"], d["pack"]["present"]),
            "submissions": submission_log(d["submissions"])}

def main(argv=None):
    p = argparse.ArgumentParser(prog="grants", description="Grants/funding tracking over supplied data. No auto-submit.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    for name in ("tracker", "deadlines", "eligibility", "pack", "submissions"):
        sp = sub.add_parser(name); sp.add_argument("file", help="JSON input file")
        if name == "deadlines":
            sp.add_argument("--today", default=None)
            sp.add_argument("--warn-days", type=int, default=14)
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = demo()
        else:
            d = json.loads(Path(a.file).read_text(encoding="utf-8"))
            opps = d.get("opportunities", [])
            if a.cmd == "tracker": out = tracker_summary(opps)
            elif a.cmd == "deadlines":
                out = deadline_alerts(opps, today=a.today or d.get("today"),
                                      warn_days=a.warn_days)
            elif a.cmd == "eligibility":
                out = eligibility_score(d.get("eligibility", []))
            elif a.cmd == "pack":
                pk = d.get("pack", d)
                out = application_pack(pk["required"], pk.get("present", []))
            else: out = submission_log(d.get("submissions", []))
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
