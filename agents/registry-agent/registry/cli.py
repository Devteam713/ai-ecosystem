"""CLI: python3 -m registry <command> ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error (incl. secret refused)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (RegistryStore, entities_of, expiry_alerts, export_csv,
                   export_json, find_duplicates, fleet_sync, import_csv,
                   import_json, load_json, load_registry, registry_summary,
                   search_entities)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    data = load_json(EXAMPLES / "synthetic_registry.json")
    ents = entities_of(data)
    ws = Path.home() / "workspace"
    if not ws.is_dir():
        ws = Path(__file__).resolve().parent.parent.parent
    sync = fleet_sync(ws, ents)
    return {"demo": True, "data_label": data["_label"],
            "registry": registry_summary(ents),
            "search_tag_fleet": search_entities(ents, tag="fleet"),
            "expiry_as_of_2026-01-01_within_90d":
                expiry_alerts(ents, as_of="2026-01-01", within_days=90),
            "duplicates": find_duplicates(ents),
            "fleet_sync": {**sync,
                "counts_label": "REAL read-only scan of the workspace above, "
                                "compared against the SYNTHETIC registry - "
                                "drift is expected"}}

def _filters(s):
    s.add_argument("--type"); s.add_argument("--status")
    s.add_argument("--owner"); s.add_argument("--tag"); s.add_argument("--text")

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="registry",
        description="Universal entity registry; secret values refused, "
                    "references only.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("list", "search"):
        s = sub.add_parser(name); s.add_argument("file"); _filters(s)
    s = sub.add_parser("expiry"); s.add_argument("file")
    s.add_argument("--as-of"); s.add_argument("--within-days", type=int, default=30)
    s = sub.add_parser("duplicates"); s.add_argument("file")
    s = sub.add_parser("export"); s.add_argument("file")
    s.add_argument("--format", choices=["json", "csv"], default="json")
    s.add_argument("--out")
    s = sub.add_parser("import"); s.add_argument("file")
    s.add_argument("--format", choices=["json", "csv"], default="json")
    s.add_argument("--out", help="write imported entities to this store file")
    s = sub.add_parser("fleet-sync"); s.add_argument("file", nargs="?")
    s.add_argument("--workspace", default=str(Path.home() / "workspace"))
    s = sub.add_parser("add"); s.add_argument("store")
    s.add_argument("--entity", required=True, help="entity as a JSON object")
    s.add_argument("--actor")
    s = sub.add_parser("update"); s.add_argument("store"); s.add_argument("id")
    s.add_argument("--changes", required=True, help="changes as a JSON object")
    s.add_argument("--actor")
    s = sub.add_parser("audit"); s.add_argument("store")
    a = p.parse_args(argv)
    try:
        label = None
        if a.cmd == "demo":
            out = _demo()
        elif a.cmd == "add":
            out = RegistryStore(a.store).add(json.loads(a.entity),
                                             actor=a.actor)
        elif a.cmd == "update":
            out = RegistryStore(a.store).update(a.id, json.loads(a.changes),
                                                actor=a.actor)
        elif a.cmd == "audit":
            store = RegistryStore(a.store)
            out = {"store": a.store, "audit_count": len(store.audit),
                   "audit": store.audit}
        elif a.cmd == "import":
            text = Path(a.file).read_text(encoding="utf-8")
            ents = import_csv(text) if a.format == "csv" else import_json(text)
            if a.out:
                out = RegistryStore(a.out).import_entities(ents)
            else:
                out = {"imported_count": len(ents), "entities": ents,
                       "note": "validated only; pass --out STORE to save"}
        elif a.cmd == "fleet-sync":
            ents = load_registry(a.file)["entities"] if a.file else []
            if a.file:
                label = load_registry(a.file)["_label"]
            out = fleet_sync(a.workspace, ents)
        else:
            reg = load_registry(a.file)
            ents, label = reg["entities"], reg["_label"]
            if a.cmd in ("list", "search"):
                if any([a.type, a.status, a.owner, a.tag, a.text]):
                    out = search_entities(ents, type=a.type, status=a.status,
                                          owner=a.owner, tag=a.tag, text=a.text)
                else:
                    out = registry_summary(ents)
            elif a.cmd == "expiry":
                out = expiry_alerts(ents, as_of=a.as_of,
                                    within_days=a.within_days)
            elif a.cmd == "duplicates":
                out = find_duplicates(ents)
            elif a.cmd == "export":
                content = export_csv(ents) if a.format == "csv" \
                    else export_json(ents)
                if a.out:
                    Path(a.out).write_text(content, encoding="utf-8")
                    out = {"exported_count": len(ents), "format": a.format,
                           "out": a.out}
                else:
                    out = {"exported_count": len(ents), "format": a.format,
                           "content": content}
        if label and isinstance(out, dict):
            out["data_label"] = label
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__":
    raise SystemExit(main())
