# Network Defense Agent

Defensive network analysis over exports and reports **you supply**: asset /
segment register, firewall rule review, SPF/DKIM/DMARC posture grading,
exposure inventory imported from your own scan reports, and segmentation
gap flags. Python 3.12, standard library only; no database, no connectors,
no network calls. Original code, no vendor branding.

## Hard boundary — defensive / authorized only

**This agent does not scan, probe, exploit, brute-force, or connect to any
host or network — anyone's, ever.** It analyzes only supplied exports and
reports: a firewall rule export, an asset inventory, SPF/DKIM/DMARC record
text, and scan reports Erik already produced with his own tooling on
networks he is authorized to assess. There is no scanner, no packet code,
no DNS lookup, and no credential handling in this codebase. Requests to
attack, scan, or break into anything are refused in `SYSTEM_PROMPT.md`
with the defensive analysis offered instead. Recommendations stay
defensive: restrict, segment, remove, rotate, patch, monitor — the owner
makes changes in their own systems.

The gate to real findings is explicit: **Erik supplies the export/report**
and this computes on it. Missing inputs are reported **unavailable** with
the reason, never invented. Bundled example data is labeled synthetic
everywhere it appears.

## Quick start

```bash
cd ~/workspace/network-defense-agent
python3 -m netdefense demo                                   # labeled synthetic sample
python3 -m netdefense assets       inventory.csv             # register + flags
python3 -m netdefense firewall     fw-export.csv             # rule review
python3 -m netdefense dns          records.json              # SPF/DKIM/DMARC grade
python3 -m netdefense exposure     my-scan-report.csv        # import only
python3 -m netdefense segmentation inventory.csv --firewall fw-export.csv
python3 -m netdefense report --assets inventory.csv --firewall fw-export.csv \
    --dns records.json --exposure my-scan-report.csv         # Markdown
python3 -m netdefense report --firewall fw-export.csv --format json --out r.json
python3 -m unittest discover -s tests -v                     # 17 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable sections are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
supplied export ─▶ ingest.py       alias-mapped CSV/JSON, coverage,
                                   `# SYNTHETIC` labeling
                   ├─ assets.py       register counts + hygiene flags
                   ├─ firewall.py     any-any, shadowed/redundant,
                   │                  sensitive-port, unused (hit count)
                   ├─ dns_posture.py  SPF/DKIM/DMARC parse + grade
                   ├─ exposure.py     import own scan report, summarize
                   ├─ segmentation.py gap flags (register + firewall)
                   └─ report.py       combined report, Markdown/JSON
cli.py             argparse subcommands, exit-code contract
langchain_tools.py 5 tools over the same modules (plain functions if
                   langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
its source, row count, mapped fields, and synthetic label. A section whose
input was not supplied returns `{"available": false, "reason": "..."}`.

## Inputs (supplied exports only)

- **Assets** CSV/JSON: `asset, ip, segment, asset_type, owner,
  criticality, internet_facing, os` (aliases: hostname, zone/vlan,
  type/role, team, tier, public, platform…). Flags: unsegmented assets,
  duplicates, no owner, internet-facing asset in an internal segment.
- **Firewall** CSV/JSON: `rule_id, order, source, destination, protocol,
  destination_port, action, enabled, hit_count, description` (aliases:
  src/dst, dport, hits, comment…). Sources/destinations as CIDRs or `any`;
  ports as numbers, ranges (`8000-8010`), lists, or common service names
  (`ssh`, `rdp`…). Findings:
  - `any_any_allow` (critical): any → any, any port.
  - `any_to_any_allow` / `any_source_any_port` (high).
  - `sensitive_port_open_to_any` (high): SSH/RDP/SMB/databases/etc.
    reachable from any source.
  - `shadowed_conflict` (high): an earlier rule matches first with a
    different action, so this rule never fires.
  - `redundant` (medium): earlier rule already covers it, same action.
  - `unused_rule` (medium): `hit_count` is 0 — **only when hit counts are
    supplied**; without that column the analysis is unavailable, and the
    counter window is the exporter's to confirm before removal.
  - `disabled_rule`, `no_description` (low).
  Named objects/groups that are not CIDRs cannot be resolved offline, so
  shadowing is claimed only where coverage is provable from the export —
  stated in the output notes.
- **DNS/email** JSON `{"domain", "spf", "dkim": {selector: record},
  "dmarc"}` or CSV `record_type,record_name,record_value`. Record text is
  parsed and graded (A–F); **no DNS lookups are performed** — a record not
  supplied is unavailable, not fetched. SPF: `+all`/`?all`/`~all`/`-all`,
  >10 lookup mechanisms (RFC 7208 permerror risk), `ptr`. DKIM: revoked
  empty `p=`, approximate key size from decoded key bytes (~1024-bit
  flagged, 2048+ pass), `t=y` testing mode. DMARC: `p=none` monitoring
  only, `pct<100`, missing `rua`, `sp=none` subdomain gap.
- **Exposure** CSV/JSON from Erik's own scan report: `host, port,
  protocol, service, state, severity, finding, cve`. Summarizes open
  entries by host/port, severity counts, sensitive services exposed, and
  high/critical findings. **Import only — nothing is scanned.**
- **Segmentation** flags over register (+ firewall if supplied):
  unsegmented assets, internet-facing + high-criticality sharing a
  non-DMZ segment, internet-facing in an internal segment, wide
  criticality mix, any-source allow into a named internal segment,
  cross-segment any-port allows. Heuristics to verify, not proof of a
  live attack path.

## LangChain tools

`netdefense/langchain_tools.py`: `review_firewall_export(path)`,
`check_dns_posture(path)`, `asset_and_segmentation(assets_path,
firewall_path="")`, `import_exposure_report(path)`,
`full_defense_report(...)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) states the hard boundary:
defensive/authorized only, supplied exports only, refuse scanning or
exploitation requests, cite coverage, unavailable over invented, synthetic
called synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m netdefense demo` runs all sections on `examples/` —
**generated sample data, not Erik's or any real network's records** (see
`examples/README.md`). Run 2026-12-24:

- Assets: 10; segments dmz 3, lan 3, internal-data 2, internal-app 1,
  unknown 1; 4 internet-facing. Flags: unsegmented (printer-01), no owner
  (ws-01, nas-01), internet-facing in internal segment (nas-01 in lan).
- Firewall: 10 rules, 9 enabled; findings critical 1, high 2, medium 5,
  low 3 — `fw-any-any` any-any allow (critical), `fw-ssh-any` SSH open to
  any (high), `fw-allow-telnet-lan` shadowed by the earlier telnet deny
  (high), `fw-app-db-narrow` redundant + unused (hit_count 0),
  `fw-unused-web` unused, `fw-old-vendor` disabled; `fw-dns-out` and
  `fw-unused-web` also redundant because the any-any rule above them
  already matches everything — exactly the kind of thing this catches.
- DNS posture: overall **63/100 (C)** — SPF 90 (`~all` softfail), DKIM 70
  (~1024-bit synthetic key), DMARC 30/F (`p=none`, `pct=50`, no `rua`).
- Exposure (imported synthetic report): 5 hosts with open entries, 7 open
  entries, severity critical 1 / high 2 / medium 2 / low 1 / info 2;
  sensitive services exposed: app-01:22, db-01:5432, nas-01:445,
  ws-01:3389.
- Segmentation: flags unsegmented (medium), mixed-exposure lan segment
  (high), internet-facing in internal segment (high).

## Testing

17 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
asset register counts/flags + missing-column unavailability, any-any and
sensitive-port detection, shadowed-conflict vs redundant, unused-by-hit-
count and its unavailability without the column, port parsing, SPF/DKIM/
DMARC grading incl. `+all`, lookup-limit, revoked DKIM, `p=none`, exposure
import (closed entries excluded), segmentation flags, report unavailable
sections + Markdown boundary/synthetic labels, CLI subcommands + exit
codes, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies each export/report. No firewall, DNS,
  cloud, or scanner connectors are built or claimed; adding one is a
  separate, explicitly-approved step — and active scanning stays out of
  scope for this agent by design.
- Firewall analysis is only as complete as the export: NAT, object groups,
  identity-based rules, and vendor semantics beyond CIDR/port/protocol are
  not resolved; unprovable coverage is not claimed.
- DKIM key size is approximated from decoded key length; SPF nested
  includes are counted, not resolved (offline by design).
- Segmentation and exposure flags are review prompts over supplied data,
  not proof of exploitability or of a live path.
- Single-file, in-memory analysis: right-sized for exports up to roughly
  hundreds of thousands of rows; shadowing is O(n²) in rule count, fine
  for typical rulebases (thousands of rules), slow for tens of thousands.

## License

MIT — see LICENSE.
