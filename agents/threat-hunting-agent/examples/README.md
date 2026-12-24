# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**.
`SYNTH-*` ids are invented, hosts are `.example`, IPs are TEST-NET
documentation ranges, and the catalog is a 6-entry mini list — **not**
the MITRE ATT&CK matrix. They are **not Erik's data** and not any real
system's logs. Every number derived from them describes the sample only.

- `synthetic_hypotheses.json` — 3 hypotheses (active / completed /
  proposed) and 2 findings with lessons.
- `synthetic_logs.json` — 10 log records: failed/denied logons, a rare
  admin source, a missing timestamp, and a timezone-missing timestamp.
- `synthetic_logs.csv` — 3-row CSV; the `# SYNTHETIC` comment labels it
  in every output.
- `synthetic_attack_catalog.json` — supplied-catalog demo (hunted
  techniques cover 3 of its 6 entries; the proposed hunt's technique is
  planned, not hunted).

Run: `python3 -m threat_hunting demo`.
