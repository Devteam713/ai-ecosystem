# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**.
Indicators are invented (`.example` domains, a TEST-NET-3 address
`203.0.113.10`, a patterned hash) and are **not real intel and not
Erik's data**. Every number derived from them describes the sample
only. Output defangs every indicator (`evil-login[.]example`,
`hxxps://...`, `sender[@]bad[.]example`).

- `synthetic_intel.json` — 10 rows: a duplicate domain (once defanged,
  merged across two synthetic sources), an expiring-soon IP, an expired
  URL, a revoked domain, a no-expiry hash, a stale domain with no
  relevance metadata, a type-inferred domain, and an unkeyable row
  with no indicator value.
- `synthetic_profile.json` — invented asset profile (sector/stack/
  keywords) for the relevance demo; not Erik's real profile.
- `synthetic_intel.csv` — 3-row CSV with alias headers
  (`ioc,type,feed,...`); the `# SYNTHETIC` comment labels it in every
  output.

Run: `python3 -m threat_intel demo` (fixed as-of 2026-12-24 so the
synthetic lifecycle numbers are stable).
