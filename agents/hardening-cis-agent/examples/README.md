# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**.
Hosts are `.example` names and every result is invented. They are
**not Erik's data** and not any real system's posture. Every number
derived from them describes the sample only.

- `synthetic_results.json` — 16 rows, 2 hosts: a duplicate host+control
  (latest date wins), an unrecognized result (`maybe` → unavailable,
  not pass), an unknown control ID (`HC-99.9`, unrankable fail), an
  `na`, and an unkeyable row with no host.
- `synthetic_results_baseline.json` — earlier invented snapshot for the
  trend demo (2 improved, 2 regressed vs the current sample).
- `synthetic_results.csv` — 3-row CSV with alias headers
  (`hostname,check_id,status,...`); the `# SYNTHETIC` comment labels it
  in every output.

Run: `python3 -m hardening_cis demo`
