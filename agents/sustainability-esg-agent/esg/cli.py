"""CLI: python3 -m esg <command> ...  JSON on stdout (report: Markdown
by default). Exit 0 ok (unavailable in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (disclosure_checklist, emissions_inventory, full_report,
                   goals_progress, load_esg, render_markdown,
                   resource_tracking)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="esg",
        description="Sustainability/ESG: emissions from user-supplied "
                    "activity x cited factor, resources, goals, "
                    "disclosure checklist. Estimates only.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("emissions", "resources", "goals", "disclosures",
                 "report"):
        s = sub.add_parser(name); s.add_argument("file")
        if name == "report":
            s.add_argument("--format", choices=["md", "json"], default="md")
            s.add_argument("--out")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            data = load_esg(EXAMPLES / "synthetic_esg.json")
            out = {"demo": True, "data_label": data["_label"],
                   **full_report(data)}
            print(json.dumps(out, indent=2, default=str)); return 0
        data = load_esg(a.file)
        if a.cmd == "report" and a.format == "md":
            text = render_markdown(data)
            if a.out:
                Path(a.out).write_text(text, encoding="utf-8")
                print(json.dumps({"out": a.out, "format": "md"}))
            else:
                print(text, end="")
            return 0
        out = {"emissions": lambda: emissions_inventory(data),
               "resources": lambda: resource_tracking(data),
               "goals": lambda: goals_progress(data),
               "disclosures": lambda: disclosure_checklist(data),
               "report": lambda: full_report(data)}[a.cmd]()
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
