# Threat Hunting Agent

Hypothesis-driven defensive **threat hunting over data you supply**:
a hunt hypotheses register (hypothesis, ATT&CK techniques, data sources
needed, status), local analysis of supplied log files (JSON/JSONL/CSV —
pattern/keyword counts, rare-value analysis, time bucketing), a
findings/lessons log, hunt coverage vs ATT&CK (techniques hunted vs a
catalog **you supply**), and a Markdown report. Missing fields are
**unavailable**, never invented. Python 3.12, standard library only; no
database, no connectors, no network.

This is a blue-team complement to the existing SOC/IR agents, not a
duplicate: threat detection triages alerts, incident response handles
cases, and **hunting is proactive hypothesis-driven analysis** — "if an
attacker did X here, what would it look like in our logs, and do we see
it?"

## Hard boundary — defensive, authorized-only

This agent is for **Erik's own assets, his registered targets, and
published bug-bounty scope using his own accounts** — detection,
hardening, and reporting. It contains **no exploit code, no payloads, no
credential attacks, no malware, no evasion tooling, no third-party
targeting, and no network/scanning code of any kind**. It does not
collect logs, tail live systems, resolve or contact indicators, or fetch
an ATT&CK catalog: the operator supplies every file. The same boundary
is stated in `SYSTEM_PROMPT.md`, and the design is fail-closed in line
with Sentenial-X: no catalog ⇒ coverage percentage is *unavailable* (not
0% or 100%), a missing verdict/severity stays unavailable, a proposed
hunt counts as planned — never as hunted. Secret-shaped values are
refused/redacted and never echoed; IOCs (IPs, domains, URLs, emails) are
defanged in every output.

The gate to real numbers is explicit: **Erik supplies log exports** (and
optionally his downloaded ATT&CK catalog file). The bundled example data
is labeled synthetic everywhere it appears; `SYNTH-*` ids are invented,
hosts are `.example`, IPs are TEST-NET ranges, and the example catalog is
a 6-entry mini list, not the MITRE ATT&CK matrix.

## Quick start

```bash
cd ~/workspace/threat-hunting-agent
python3 -m threat_hunting demo                      # labeled synthetic sample
python3 -m threat_hunting hypothesis-add "Rare admin logon sources" \
    --techniques T1078 --data-sources "auth logs,asset inventory"
python3 -m threat_hunting hypothesis-list
python3 -m threat_hunting hypothesis-status HUNT-1 active
python3 -m threat_hunting analyze-logs logs.json --keywords failed,denied \
    --bucket hour --rare-threshold 2 --fields host,user,src_ip
python3 -m threat_hunting analyze-logs logs.csv --bucket day
python3 -m threat_hunting finding-add "No rare sources seen" \
    --hypothesis-id HUNT-1 --verdict not_supported \
    --lesson "auth logs lack source host on 2 systems"
python3 -m threat_hunting finding-list
python3 -m threat_hunting coverage --catalog attack-catalog.json
python3 -m threat_hunting summary
python3 -m threat_hunting report                    # Markdown
python3 -m threat_hunting report --format json
python3 -m unittest discover -s tests -v            # tests
```

State lives in `threat-hunting-state.json` (override with `--state`);
`analyze-logs` is stateless. JSON on stdout except `report` (Markdown by
default). Exit codes: **0** ok (unavailable items are reported in-band,
not errors), **2** usage/input error with a clean `error: ...` on stderr.

## Architecture

```
hypotheses.py  register: hypothesis, techniques (T####[.###] validated),
               data sources needed, status + allowed transitions
logs.py        supplied JSON/JSONL/CSV: coverage, keyword counts,
               rare/top values per field, hour/day time buckets
findings.py    findings/lessons log (verdict/severity optional =
               unavailable, never guessed)
coverage.py    hunted/planned techniques vs supplied ATT&CK catalog
report.py      state store, summary, Markdown rendering
safety.py      IOC defanging, secret-shaped refusal/redaction
cli.py         argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
               langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook
```

## Definitions and limits

- **Statuses**: `proposed → active → completed | inconclusive |
  abandoned` (inconclusive may return to active). Completed/abandoned
  are terminal; invalid transitions are errors.
- **Hunted vs planned**: techniques on active/completed/inconclusive
  hypotheses are *hunted*; techniques only on proposed hypotheses are
  *planned* and never inflate coverage.
- **Coverage** = hunted ∩ supplied catalog ÷ catalog size, with gaps and
  hunted-outside-catalog listed. No catalog ⇒ percentage unavailable.
  Coverage says a technique was hunted, not that detection would catch
  it — it is a hunt-activity measure, not a detection-efficacy claim.
- **Log analysis**: records are objects; timestamp aliases
  (`timestamp/time/@timestamp/ts/...`) are recognized, timezone-aware
  values bucket in UTC, naive values bucket separately labeled
  "timezone unavailable" (never silently assumed UTC), missing/
  unparseable timestamps are counted in coverage. Keyword counts are
  per-record substring hits over non-secret field values (operator list,
  or a small defensive default). Rare values are values occurring
  ≤ `--rare-threshold` times in a field (capped display, total given).
  A keyword hit or rare value is a **lead, not proof** of malicious
  activity.
- **Secrets**: secret-shaped values in hypotheses/findings/keywords are
  refused without echo; secret-shaped log values are excluded from
  counts/output and tallied as redacted.

## Honest limits

- Analysis of supplied data only. It cannot collect logs, confirm a
  finding is a real intrusion, or prove a negative — "not supported"
  means not seen in the supplied records, within their coverage gaps.
- Coverage/keyword/rare-value outputs inherit whatever the supplied
  logs got wrong or never recorded; coverage counts surface that, they
  don't fix it.
- No ticketing, notifications, or multi-user workflow: files in,
  JSON/Markdown out; the state JSON is the only file it writes, and only
  where `--state` points.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
