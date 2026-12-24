# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**.
Assets are `.example` hosts, addresses are RFC 5737 documentation IPs,
and no real domain, certificate, or system is described. Every number
derived from them describes the sample only.

- `synthetic_assets.json` — 9 rows: a dangling CNAME to a GitHub Pages
  pattern with supplied `nxdomain` status (takeover *possible*), a CNAME
  to a Heroku pattern with no target status (takeover *review*), a
  claimed CNAME (no flag), an expired cert, certs expiring in ≤30 days,
  an ownerless admin panel, an asset with unknown exposure, an internal
  database, and an unkeyable row with no asset.
- `synthetic_assets_snapshot2.json` — later snapshot for the diff demo:
  the dangling blog record removed, promo moved/claimed, VPN cert
  renewed, the database flipped internet-facing (callout), one new API
  asset added.
- `synthetic_assets.csv` — 3-row CSV with export-style headers
  (`hostname,type,points_to,...`) showing alias mapping; the
  `# SYNTHETIC` comment labels it in every output.

Run: `python3 -m attack_surface demo` (fixed as-of 2026-12-24 so the
synthetic cert numbers are stable).
