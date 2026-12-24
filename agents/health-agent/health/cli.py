"""CLI: python3 -m health <command> file ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error.
Record-keeping only - not medical advice/diagnosis/treatment."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .records import (adherence_report, appointment_report,
                      document_inventory, lab_trends, load_json,
                      provider_directory, section, summary_report)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    data = load_json(EXAMPLES / "synthetic_records.json")
    return {"demo": True, "data_label": data["_label"],
      "summary_as_of_2026-01-15": summary_report(data, as_of="2026-01-15",
                                                 within_days=30),
      "adherence_2026-01-01_to_2026-01-07": adherence_report(
          data["medications"], data["adherence_log"],
          start="2026-01-01", end="2026-01-07"),
      "labs": lab_trends(data["labs"])}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="health",
        description="Health records register / appointments / adherence / "
                    "labs / documents (record-keeping only, PII masked).")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summary"); s.add_argument("file")
    s.add_argument("--as-of"); s.add_argument("--within-days", type=int, default=30)
    s = sub.add_parser("appointments"); s.add_argument("file")
    s.add_argument("--as-of"); s.add_argument("--within-days", type=int, default=30)
    s = sub.add_parser("adherence"); s.add_argument("file")
    s.add_argument("--start"); s.add_argument("--end")
    s = sub.add_parser("labs"); s.add_argument("file")
    s = sub.add_parser("documents"); s.add_argument("file")
    s = sub.add_parser("providers"); s.add_argument("file")
    sub.add_parser("demo")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo": out = _demo()
        else:
            data = load_json(a.file)
            label = data.get("_label") if isinstance(data, dict) else None
            if a.cmd == "summary":
                out = summary_report(data, as_of=a.as_of,
                                     within_days=a.within_days)
            elif a.cmd == "appointments":
                out = appointment_report(section(data, "appointments"),
                    as_of=a.as_of, within_days=a.within_days)
            elif a.cmd == "adherence":
                out = adherence_report(section(data, "medications"),
                    section(data, "adherence_log"),
                    start=a.start, end=a.end)
            elif a.cmd == "labs":
                out = lab_trends(section(data, "labs"))
            elif a.cmd == "documents":
                out = document_inventory(section(data, "documents"))
            elif a.cmd == "providers":
                out = provider_directory(section(data, "providers"))
            if label: out["data_label"] = label
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__": raise SystemExit(main())
