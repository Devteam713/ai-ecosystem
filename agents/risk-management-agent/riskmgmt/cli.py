"""CLI: python3 -m riskmgmt <command> ...  JSON on stdout (report: Markdown
by default). Exit 0 ok (unavailable in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (appetite_check, controls_mapping, full_report, heatmap,
                   kri_status, load_register, register_summary,
                   render_markdown, review_cycles)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="riskmgmt",
        description="Enterprise risk register: scoring, controls, KRIs, "
                    "appetite, heat map, review cycles.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("summary", "controls", "kris", "appetite", "heatmap",
                 "reviews", "report"):
        s = sub.add_parser(name); s.add_argument("file")
        if name in ("reviews", "report"):
            s.add_argument("--as-of")
        if name == "report":
            s.add_argument("--format", choices=["md", "json"], default="md")
            s.add_argument("--out")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            reg = load_register(EXAMPLES / "synthetic_risk_register.json")
            out = {"demo": True, "data_label": reg["_label"],
                   **full_report(reg, as_of="2026-02-01")}
            print(json.dumps(out, indent=2, default=str)); return 0
        reg = load_register(a.file)
        if a.cmd == "report" and a.format == "md":
            text = render_markdown(reg, as_of=a.as_of)
            if a.out:
                Path(a.out).write_text(text, encoding="utf-8")
                print(json.dumps({"out": a.out, "format": "md"}))
            else:
                print(text, end="")
            return 0
        out = {"summary": lambda: register_summary(reg),
               "controls": lambda: controls_mapping(reg),
               "kris": lambda: kri_status(reg),
               "appetite": lambda: appetite_check(reg),
               "heatmap": lambda: heatmap(reg),
               "reviews": lambda: review_cycles(reg, as_of=a.as_of),
               "report": lambda: full_report(reg, as_of=a.as_of)}[a.cmd]()
        if reg.get("_label") and isinstance(out, dict):
            out["data_label"] = reg["_label"]
        if a.cmd == "report" and a.out:
            Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
            out = {"out": a.out, "format": "json"}
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__":
    raise SystemExit(main())
