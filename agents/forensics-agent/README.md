# Forensics Agent

Defensive **artifact analysis over artifacts you supply**: an artifact
register (artifact, source host, SHA-256 supplied or computed from a
local file path you give, collector, timestamp), a hash-verification
command (recompute a local file's hash and compare), a timeline builder
from supplied events (sorted, gap flags, timezone-aware), a hash-chained
chain-of-custody / analysis log (transfers and analysis actions),
analysis notes/findings, and a Markdown report. Missing fields are
**unavailable**, never invented. Python 3.12, standard library only; no
database, no connectors, no network.

This is a blue-team complement to the existing SOC/IR agents, not a
duplicate: **forensics here is artifact analysis**, distinct from the IR
agent's case evidence register (case phases/containment) and from threat
hunting's hypothesis-driven log analysis.

## Hard boundary — defensive, authorized-only

This agent is for **Erik's own assets, his registered targets, and
published bug-bounty scope using his own accounts** — detection,
hardening, and reporting. It contains **no exploit code, no payloads, no
credential attacks, no malware, no evasion tooling, no third-party
targeting, and no network/scanning code of any kind**. **No disk
imaging, no memory acquisition** — supplied artifacts only. Local files
the operator names are hashed in place, never copied, modified, or
uploaded; nothing is collected from live systems and no indicator is
resolved or contacted. The same boundary is stated in
`SYSTEM_PROMPT.md`, and the design is fail-closed in line with
Sentenial-X: a missing file means hash verification is *unavailable*
(not a match, not a mismatch), naive timestamps are labeled
timezone-unavailable and excluded from gap analysis (never silently
assumed UTC), and missing collector/host/timestamp fields are counted,
not filled in. Secret-shaped values are refused/redacted and never
echoed; IOCs (IPs, domains, URLs, emails) are defanged in every output.

The gate to real numbers is explicit: **Erik supplies artifacts** (files
to hash in place, or precomputed hashes with collector/host/timestamp)
and event exports for timelines. The bundled example data is labeled
synthetic everywhere it appears; `SYNTH-*` ids are invented, hosts are
`.example`, IPs are TEST-NET ranges, and the demo's hash-only artifact
uses an invented all-`a` hash.

## Quick start

```bash
cd ~/workspace/forensics-agent
python3 -m forensics demo                           # labeled synthetic sample
python3 -m forensics artifact-add export.json --source-host ws-01 \
    --file ./export.json --collector erik \
    --collected-at 2026-12-24T09:00:00-06:00
python3 -m forensics artifact-add disk-export --sha256 <64-hex> \
    --source-host srv-01 --collector erik
python3 -m forensics artifact-list
python3 -m forensics verify-hash ./export.json --artifact-id ART-1
python3 -m forensics verify-hash ./export.json --expected <64-hex>
python3 -m forensics timeline events.json --gap-hours 24
python3 -m forensics custody-add ART-1 received --actor erik
python3 -m forensics custody-add ART-1 transfer --actor erik \
    --from erik --to reviewer --note "handoff for review"
python3 -m forensics custody-add ART-1 analysis --actor reviewer \
    --note "hash verified; timeline built"
python3 -m forensics custody-list
python3 -m forensics custody-verify
python3 -m forensics note-add "Rare source in supplied events" \
    --artifact-id ART-1 --finding --confidence medium --severity low
python3 -m forensics note-list --findings-only
python3 -m forensics summary
python3 -m forensics report                         # Markdown
python3 -m forensics report --format json
python3 -m unittest discover -s tests -v            # tests
```

State lives in `forensics-state.json` (override with `--state`);
`verify-hash` and `timeline` are stateless reads. JSON on stdout except
`report` (Markdown by default). Exit codes: **0** ok (unavailable items
are reported in-band, not errors), **2** usage/input error with a clean
`error: ...` on stderr.

## Architecture

```
artifacts.py  register: name, source host, SHA-256 (supplied or computed
              from an operator-named local file), collector, timestamp
hashing.py    chunked SHA-256 of a local file in place; verify/compare
timeline.py   supplied JSON/CSV events: UTC-normalized sort, gap flags,
              naive/unparseable timestamps flagged and separated
custody.py    append-only hash-chained custody/analysis log + verify
notes.py      analysis notes/findings (confidence/severity optional =
              unavailable, never guessed)
report.py     state store, summary, Markdown rendering
safety.py     IOC defanging, secret-shaped refusal/redaction
cli.py        argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
              langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
```

## Definitions and limits

- **Artifact registration** takes exactly one of `--sha256` (supplied,
  validated as 64 hex, labeled not-recomputed) or `--file` (local file
  hashed in place, size recorded). Duplicate artifact ids are refused;
  duplicate hashes are flagged (`duplicate_hash_of`), not merged.
- **Hash verification** recomputes the named local file and reports
  match / MISMATCH / unavailable (file missing). A match proves the file
  content is identical to the registered hash — not that the artifact
  was collected correctly or is authentic evidence.
- **Timeline**: timezone-aware events sort by UTC instant (original
  timestamp kept); gaps longer than `--gap-hours` between consecutive
  aware events are flagged. Naive timestamps are listed separately as
  timezone-unavailable; missing/unparseable ones as invalid. A gap means
  *no supplied events*, not proof nothing happened; ordering is only as
  trustworthy as the supplied clocks.
- **Custody chain**: each entry (received / transfer / analysis /
  stored / released; transfers require from/to holders) hash-chains to
  the previous entry, IR-agent style. `custody-verify` recomputes every
  link. **Tamper-evident, not tamper-proof**: anyone with write access
  to the state file could recompute a self-consistent chain — anchor the
  head hash somewhere the file's writers cannot reach. This log is
  analysis bookkeeping, not legal chain-of-custody certification.

## Honest limits

- Supplied artifacts only. It cannot image a disk, acquire memory,
  carve files, parse proprietary forensic formats, or authenticate
  where an artifact really came from — collector/host/timestamp are
  operator assertions, recorded and gap-counted, not verified.
- Timeline/custody outputs inherit whatever the supplied records got
  wrong; flags surface that, they don't fix it.
- No ticketing, notifications, or multi-user workflow: files in,
  JSON/Markdown out; the state JSON is the only file it writes, and only
  where `--state` points.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
