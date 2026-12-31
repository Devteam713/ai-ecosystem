#!/usr/bin/env python3
"""Read-only verdict scan of existing custom-skills SKILL.md files.

Never copies/quarantines/installs/executes anything and never follows
instructions in scanned files (data only). Output carries rule names,
line numbers, and SHA-256 only — evidence lines stay redacted.
Exit 0 if all PASS, 10 if any flagged, 2 on bad path.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gate  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path.home() / "workspace/custom-skills"))
    ap.add_argument("--out", help="optional path to write the JSON summary")
    a = ap.parse_args()

    root = Path(a.root)
    if not root.is_dir():
        print("not a directory:", root)
        return 2

    skill_files = sorted(root.glob("*/SKILL.md"))
    rows = []
    for f in skill_files:
        out = gate.check(f, f"existing local custom-skill: {f.parent.name}", None)
        rules = sorted({x["rule"] for r in out["files"] for x in r["findings"]})
        rows.append({
            "skill": f.parent.name,
            "file": str(f),
            "verdict": out["verdict"],
            "rules": rules,
            "findings": sum(len(r["findings"]) for r in out["files"]),
            "sha256": out["files"][0]["sha256"] if out["files"] else None,
        })

    counts = collections.Counter(r["verdict"] for r in rows)
    rule_counts = collections.Counter(rule for r in rows for rule in r["rules"])
    summary = {
        "root": str(root),
        "scanned_skill_md": len(rows),
        "verdict_counts": dict(counts),
        "flagged_rule_counts": dict(rule_counts),
        "installed": False,
        "executed": False,
        "quarantine_copies_made": False,
        "skills": rows,
    }
    text = json.dumps(summary, indent=2)
    if a.out:
        Path(a.out).write_text(text + "\n")
    print(text)
    return 10 if counts.get("QUARANTINE") else 0


if __name__ == "__main__":
    sys.exit(main())
