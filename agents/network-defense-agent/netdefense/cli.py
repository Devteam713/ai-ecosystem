"""CLI: python3 -m netdefense <command> ...
JSON on stdout except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections reported in-band), 2 usage/input error.
Defensive analysis of supplied exports only; nothing is scanned.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .assets import asset_register
from .dns_posture import dns_posture, load_dns_records
from .exposure import exposure_inventory
from .firewall import review_firewall
from .ingest import IngestError, load_dataset
from .report import BOUNDARY, build_report, render_markdown
from .segmentation import segmentation_gaps

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    rep = build_report(
        assets_ds=load_dataset(EXAMPLES / "synthetic_assets.csv"),
        firewall_ds=load_dataset(EXAMPLES / "synthetic_firewall.csv"),
        dns_records=load_dns_records(EXAMPLES / "synthetic_dns.json"),
        exposure_ds=load_dataset(EXAMPLES / "synthetic_exposure.csv"))
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real network's records",
            "boundary": BOUNDARY, "report": rep}

def main(argv=None):
    p = argparse.ArgumentParser(prog="netdefense",
        description="Defensive network analysis of supplied exports only. "
                    "No scanning, no exploitation.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_text in [
            ("assets", "asset/segment register from supplied inventory CSV/JSON"),
            ("firewall", "firewall rule review from supplied export CSV/JSON"),
            ("dns", "SPF/DKIM/DMARC posture from supplied records JSON/CSV"),
            ("exposure", "exposure inventory imported from your own scan report")]:
        sp = sub.add_parser(name, help=help_text); sp.add_argument("file")
    sp = sub.add_parser("segmentation", help="segmentation gap flags")
    sp.add_argument("assets"); sp.add_argument("--firewall", default=None)
    sp = sub.add_parser("report", help="combined report (Markdown or JSON)")
    sp.add_argument("--assets"); sp.add_argument("--firewall")
    sp.add_argument("--dns"); sp.add_argument("--exposure")
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "assets":
            out = asset_register(load_dataset(args.file))
        elif args.cmd == "firewall":
            out = review_firewall(load_dataset(args.file))
        elif args.cmd == "dns":
            out = dns_posture(load_dns_records(args.file))
        elif args.cmd == "exposure":
            out = exposure_inventory(load_dataset(args.file))
        elif args.cmd == "segmentation":
            out = segmentation_gaps(load_dataset(args.assets),
                                    load_dataset(args.firewall) if args.firewall else None)
        elif args.cmd == "report":
            rep = build_report(
                assets_ds=load_dataset(args.assets) if args.assets else None,
                firewall_ds=load_dataset(args.firewall) if args.firewall else None,
                dns_records=load_dns_records(args.dns) if args.dns else None,
                exposure_ds=load_dataset(args.exposure) if args.exposure else None)
            text = (json.dumps(rep, indent=2, default=str)
                    if args.format == "json" else render_markdown(rep))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else:
                print(text)
            return 0
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
