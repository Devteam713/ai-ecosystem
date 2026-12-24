"""CLI: python3 -m internalaudit <command> ...  JSON on stdout (report:
Markdown by default). Exit 0 ok (unavailable in-band), 2 input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (action_tracking, evidence_inventory, findings_register,
                   full_report, load_audit, plan_coverage, render_markdown,
                   testing_checklist, universe_summary)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DATED = ("plan", "findings", "actions", "report")

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="internalaudit",
        description="Internal audit: universe/plan, control testing, "
                    "findings, actions, evidence inventory. No assurance.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("universe", "plan", "checklist", "findings", "actions",
                 "evidence", "report"):
        s = sub.add_parser(name); s.add_argument("file")
        if name in DATED:
            s.add_argument("--as-of")
        if name == "report":
            s.add_argument("--format", choices=["md", "json"], default="md")
            s.add_argument("--out")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            data = load_audit(EXAMPLES / "synthetic_audit.json")
            out = {"demo": True, "data_label": data["_label"],
                   **full_report(data, as_of="2026-02-01")}
            print(json.dumps(out, indent=2, default=str)); return 0
        data = load_audit(a.file)
        if a.cmd == "report" and a.format == "md":
            text = render_markdown(data, as_of=a.as_of)
            if a.out:
                Path(a.out).write_text(text, encoding="utf-8")
                print(json.dumps({"out": a.out, "format": "md"}))
            else:
                print(text, end="")
            return 0
        out = {"universe": lambda: universe_summary(data),
               "plan": lambda: plan_coverage(data, as_of=a.as_of),
               "checklist": lambda: testing_checklist(data),
               "findings": lambda: findings_register(data, as_of=a.as_of),
               "actions": lambda: action_tracking(data, as_of=a.as_of),
               "evidence": lambda: evidence_inventory(data),
               "report": lambda: full_report(data, as_of=a.as_of)}[a.cmd]()
        if data.get("_label") and isinstance(out, dict):
            out["data_label"] = data["_label"]
        if a.cmd == "report" and a.out:
            Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
            out = {"out": a.out, "format": "json"}
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__":
    raise SystemExit(main())
