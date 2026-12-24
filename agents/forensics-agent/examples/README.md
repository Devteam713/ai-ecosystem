# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**.
`SYNTH-*` ids are invented, hosts are `.example`, IPs are TEST-NET
documentation ranges, and the demo's second artifact uses an invented
all-`a` hash. They are **not Erik's data** and not real artifacts or
evidence. Every number derived from them describes the sample only.

- `synthetic_artifact.txt` — a supplied-artifact stand-in; the demo
  hashes it in place and verifies the hash matches.
- `synthetic_events.json` — 5 events, deliberately out of order, with
  mixed timezones (one `-06:00`), one naive timestamp, one undated
  event, and a >24h gap for the gap flag.
- `synthetic_events.csv` — 2-row CSV; the `# SYNTHETIC` comment labels
  it in every output.

Run: `python3 -m forensics demo`.
