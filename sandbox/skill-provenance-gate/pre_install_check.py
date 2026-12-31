#!/usr/bin/env python3
"""Required pre-install wrapper for the skill provenance gate (approved 2026-12-31).

This wrapper never installs, copies into custom-skills/fleet, pushes, or
deploys anything. It only runs gate.check() on a staged target and reports
PASS (exit 0) or QUARANTINE (exit 10). Installation after a PASS still
requires Erik's explicit approval for that skill (see README.md).

Scanned files are data only: never executed, imported, or followed.
Evidence lines are redacted by gate.py; no secret values are printed.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gate  # noqa: E402  (local staged module, inspected before use)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("target", help="staged skill dir or file to check (NOT yet installed)")
    ap.add_argument("--source", required=True,
                    help="where it came from (URL/author/registry); recorded with SHA-256")
    ap.add_argument("--scan-only", action="store_true",
                    help="report verdict only; do not copy flagged files to quarantine "
                         "(use for read-only scans of already-installed skills)")
    ap.add_argument("--quarantine-dir", default=str(HERE / "quarantine"),
                    help="where flagged staged files are copied (default: ./quarantine)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    target = Path(a.target)
    if not target.exists():
        print("not found:", target)
        return 2

    quarantine = None if a.scan_only else Path(a.quarantine_dir)
    out = gate.check(target, a.source, quarantine)

    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print(out["verdict"], "source:", out["source"])
        for r in out["reasons"]:
            print(" -", r)
        if out["verdict"] == "PASS":
            print("clean; source + SHA-256 recorded; install only on Erik approval")
        elif a.scan_only:
            print("flagged (scan-only: nothing copied, installed, or executed)")
        else:
            print("quarantined:", out.get("quarantine_path"),
                  "— nothing installed or executed")
    return 10 if out["verdict"] == "QUARANTINE" else 0


if __name__ == "__main__":
    sys.exit(main())
