"""CLI: python3 -m branddesign <command> ...  JSON on stdout
(except `tokens --format css`, which prints raw CSS for piping to a file).
Exit 0 ok (unavailable reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .register import (load_register, save_register, guidelines_summary,
                       add_guideline, add_asset, asset_inventory)
from .tokens import tokens_json, tokens_css
from .review import checklist, run_review, review_history
from .consistency import check_files
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    data = load_register(EXAMPLES / "synthetic_brand.json")
    check = check_files([EXAMPLES / "synthetic_sample.css"], data.get("tokens"))
    return {"demo": True,
            "data_label": data.get("_label"),
            "guidelines": guidelines_summary(data),
            "assets": asset_inventory(data),
            "tokens_css": tokens_css(data.get("tokens")),
            "review_history": review_history(data),
            "consistency_check": check}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="branddesign",
        description="Brand guidelines/assets/tokens/review/consistency (register you supply).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("guidelines", "assets", "reviews"):
        s = sub.add_parser(name); s.add_argument("file")
        if name == "assets":
            s.add_argument("--check-paths", action="store_true")
    s = sub.add_parser("tokens"); s.add_argument("file")
    s.add_argument("--format", choices=("json", "css"), default="json")
    s = sub.add_parser("add-guideline"); s.add_argument("file")
    s.add_argument("--category", required=True); s.add_argument("--rule", required=True)
    s.add_argument("--detail", default=""); s.add_argument("--updated", default="")
    s = sub.add_parser("add-asset"); s.add_argument("file")
    s.add_argument("--name", required=True); s.add_argument("--type", required=True)
    s.add_argument("--path", required=True); s.add_argument("--version", required=True)
    s.add_argument("--owner", default=""); s.add_argument("--notes", default="")
    sub.add_parser("checklist")
    s = sub.add_parser("review")
    s.add_argument("--answers", required=True,
                   help='JSON object, e.g. \'{"contrast":"pass","voice_tone":"fail"}\'')
    s.add_argument("--reviewer", default=""); s.add_argument("--date", default="")
    s.add_argument("--subject", default="")
    s = sub.add_parser("check"); s.add_argument("file", help="brand register JSON")
    s.add_argument("targets", nargs="+", help="text/CSS files to scan")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            out = _demo()
        elif a.cmd == "checklist":
            out = checklist()
        elif a.cmd == "review":
            out = run_review(json.loads(a.answers), reviewer=a.reviewer,
                             date=a.date, subject=a.subject)
        else:
            data = load_register(a.file)
            if a.cmd == "guidelines":
                out = guidelines_summary(data)
            elif a.cmd == "assets":
                out = asset_inventory(data, check_paths=a.check_paths)
            elif a.cmd == "reviews":
                out = review_history(data)
            elif a.cmd == "tokens":
                if a.format == "css":
                    res = tokens_css(data.get("tokens"))
                    if not res["available"]:
                        print(f"error: {res['reason']}", file=sys.stderr); return 2
                    sys.stdout.write(res["css"]); return 0
                out = tokens_json(data.get("tokens"))
            elif a.cmd == "add-guideline":
                entry = add_guideline(data, a.category, a.rule,
                                      detail=a.detail, updated=a.updated)
                save_register(a.file, data)
                out = {"added": entry, "guideline_count": len(data["guidelines"])}
            elif a.cmd == "add-asset":
                entry = add_asset(data, a.name, a.type, a.path, a.version,
                                  owner=a.owner, notes=a.notes)
                save_register(a.file, data)
                out = {"added": entry, "asset_count": len(data["assets"])}
            elif a.cmd == "check":
                out = check_files(a.targets, data.get("tokens"))
                if data.get("_label"):
                    out["data_label"] = data["_label"]
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2


if __name__ == "__main__":
    raise SystemExit(main())
