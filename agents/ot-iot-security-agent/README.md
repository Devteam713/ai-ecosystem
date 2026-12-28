# OT/IoT Security Agent

**OT/IoT asset inventory and segmentation checklist from passive supplied data only: zone/segmentation gaps, end-of-life support status, stale last-seen, and remote-access exposure flags.**

Distinct from network-defense-agent (IT asset/segment register and firewall review): this agent covers operational-technology and IoT devices where active probing can be unsafe, so it is passive-supplied-data only by design. It scans, probes, and connects to nothing.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Passive supplied data only: no scanning, probing, discovery traffic, or device connection of any kind — OT/IoT safety boundary. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies a passive inventory export (JSON `{"devices": [...]}`) from his own OT/IoT environment.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/ot-iot-security-agent
python3 -m ot_iot_security demo
python3 -m ot_iot_security analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Segmentation:** `segmented` must be explicitly true with a named zone; missing/false is a gap, never assumed segmented.
- **Support status:** supplied `supported` / `eol` / `unknown`; eol and unknown are flagged, unknown is never treated as supported.
- **Staleness:** last-seen (passive observation date) over 30 days before `--as-of` is flagged stale; missing last-seen is unavailable, not current.
- **Remote access:** supplied true on an unsegmented or eol device is a compound high-priority flag.
- **Priority:** criticality weight x (unsegmented 20 + eol 20 + remote-access 15 + stale 5).
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Checklist over supplied passive inventory only; it cannot discover devices, verify segmentation, or confirm firmware/support claims.
- No safety determination: physical-process risk decisions belong to Erik and the equipment operator.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
