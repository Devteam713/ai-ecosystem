# Incident Response Agent

Defensive incident-response **case management** for systems you own or
are explicitly authorized to defend: case phases and timeline, a
SHA-256 hash-chained evidence register, containment checklist runs, a
communications log, post-incident review with lessons export, and
MTTD/MTTC/MTTR metrics — over a JSON case file you control. Python 3.12,
standard library only; no database, no connectors, no network. Original
code, no vendor branding. Missing data is **unavailable** with a reason,
never invented; bundled examples are labeled synthetic everywhere.

## Hard boundary — defensive / authorized only

This agent **records and analyzes**; it acts on nothing. No exploitation,
no offensive tooling, no scanning or probing third parties, no
credential attacks, no malware, no retaliation, no unauthorized access.
It does not connect to live systems, execute containment steps, or send
communications — checklist runs and the comms log are records of what a
human did. Use it only on your own assets / explicitly authorized
targets; if authorization is unstated, the system prompt
(`SYSTEM_PROMPT.md`) requires asking, never assuming. Secret values
(passwords, keys, tokens, seeds) must never be recorded — the code
refuses common secret shapes in notes/logs, and evidence content is
hashed, never stored.

## Quick start

```bash
cd ~/workspace/incident-response-agent
python3 -m incident_response demo                       # labeled synthetic
python3 -m incident_response init cases.json
python3 -m incident_response create cases.json --id INC-1 \
    --title "Mailbox compromise" --severity high --asset mailbox \
    --owner erik --occurred-at 2026-12-20T08:00:00Z \
    --detected-at 2026-12-20T10:00:00Z
python3 -m incident_response timeline cases.json INC-1 \
    --at 2026-12-20T10:00:00Z --note "alert triaged" --actor erik
python3 -m incident_response add-evidence cases.json INC-1 \
    --description "mail audit log export" --source "admin console" \
    --collected-by erik --at 2026-12-20T11:00:00Z \
    --evidence-file ./audit-log.txt        # hashed in place, not copied
python3 -m incident_response verify cases.json          # hash-chain check
python3 -m incident_response checklist-template
python3 -m incident_response checklist-run cases.json INC-1 \
    --results preserve-evidence=done,revoke-sessions=done,scope-check=blocked \
    --actor erik --at 2026-12-20T12:30:00Z
python3 -m incident_response transition cases.json INC-1 contain \
    --at 2026-12-20T12:00:00Z --actor erik --note "sessions revoked"
python3 -m incident_response comms cases.json INC-1 --channel email \
    --audience "account owner" --summary "mailbox locked, reset scheduled"
python3 -m incident_response review cases.json INC-1 \
    --root-cause "reused password, no MFA" \
    --what-failed "MFA not enforced" \
    --action "Enforce MFA on all mailboxes|erik|2027-01-15"
python3 -m incident_response lessons cases.json         # learning shape
python3 -m incident_response lessons cases.json --format datapack
python3 -m incident_response metrics cases.json         # MTTD/MTTC/MTTR
python3 -m incident_response report cases.json INC-1    # Markdown
python3 -m unittest discover -s tests -v                # 13 tests
```

JSON on stdout except `report` (Markdown by default, `--format json`
available). Exit codes: **0** ok (unavailable metrics and a broken
evidence chain are reported in-band, not errors), **2** usage/input error
with a clean `error: ...` on stderr. Mutating commands rewrite the case
file atomically (temp file + rename).

## Architecture

```
cases.json ─▶ io_utils.py    load/save (wrapper|list|single case), ISO
                             timestamps, secret-shape guard, synthetic label
              ├─ cases.py    phases/severity/timeline/comms, MTTD/MTTC/MTTR
              ├─ evidence.py SHA-256 hash chain register + verify
              ├─ checklist.py containment template, runs, scoring
              └─ review.py   post-incident review, lessons export, report
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py       fleet feedback hook (see LEARNING.md)
```

## How each piece works (and its limits)

- **Cases/phases**: `detect → contain → eradicate → recover → lessons →
  closed`, one step at a time — skipped/backward transitions are
  rejected so the timeline stays honest. Severity is
  `low|medium|high|critical`. Transition timestamps stamp
  `contained_at`/`eradicated_at`/`recovered_at`/`closed_at`. Timeline
  entries are timestamped, phased, attributed, kept sorted.
- **Evidence register**: each entry stores metadata + the SHA-256 of the
  evidence content (content itself is **not** stored; `--content` hashes
  in memory, `--evidence-file` hashes in place, `--sha256` accepts a
  precomputed digest), the previous entry's hash, and its own
  `entry_hash = sha256(canonical JSON of the entry fields + prev_hash)`.
  `verify` recomputes every link: editing, deleting, reordering, or
  inserting an entry breaks verification and names the sequence.
  **Tamper-evident, not tamper-proof**: no signing key and no external
  anchor, so a full-file rewrite can recompute a consistent chain —
  anchor the head hash somewhere the case file cannot reach (ticket,
  email, another system). This is a register, not forensic imaging,
  chain-of-custody, or legal advice.
- **Containment checklist runs**: a 9-item defensive template (preserve
  evidence, isolate, revoke sessions, disable compromised accounts,
  rotate exposed credentials, block known-bad at your own boundary,
  check backups, notify stakeholders, scope check). A run records
  `done|pending|blocked|na` per item; unlisted items stay **pending**,
  never assumed done. Score = done / applicable (na excluded), with
  blocked/pending lists. Recording a run performs none of the actions.
- **Comms log**: timestamped channel/audience/sender/summary entries.
  Records communication; sends nothing.
- **Post-incident review + lessons**: root cause, what worked/failed,
  action items (`title|owner|due`). Lessons export uses the fleet shape
  shared by Agent Learning Core and the project-memory datapack —
  `{id, title, broke, fix, guardrail, agent, source_experience_ids}` (+
  tags) — as a plain list (`--format lessons`) or datapack
  (`--format datapack`, other kinds present-but-empty). Export is a
  document for the operator to ingest; nothing writes into those systems
  directly. No review → lessons unavailable, never inferred from the
  timeline.
- **Metrics**: MTTD = detected − occurred; MTTC = contained − detected;
  MTTR = recovered − detected (falls back to closed, labeled, when
  recovered is absent). Means + medians across cases, each with a basis
  count (`1/2 cases had the timestamps...`). Missing or inconsistent
  (negative) timestamps → unavailable with a reason.
- **Report**: per-case Markdown — severity/phase, metrics, timeline,
  evidence verification + head hash, containment score, comms, review —
  with unavailable sections stated, and the synthetic label when the
  file is synthetic.

## LangChain tools

`incident_response/langchain_tools.py`: `case_summary_tool(path, case_id)`,
`verify_evidence(path, case_id="")`, `ir_metrics(path)`,
`lessons_export(path, case_id="")`, `case_report(path, case_id)` — JSON
strings (Markdown for the report), wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) states the defensive-only hard
boundary, the no-secrets rule, unavailable-not-invented, the
tamper-evident caveat, and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m incident_response demo` runs over
`examples/synthetic_cases.json` — **two generated fictional cases, not
real incidents** (see `examples/README.md`). Run 2026-12-24:

- INC-2026-001 (high, phase `lessons`): MTTD **2.0 h**, MTTC **2.0 h**,
  MTTR **24.0 h**; containment **87.5%** (7/8 applicable, `scope-check`
  blocked); evidence 2 entries, chain **valid**.
- INC-2026-002 (medium, phase `recover`): MTTD **unavailable** (no
  `occurred_at` — honestly), MTTC **1.0 h**, MTTR **6.0 h**;
  containment **71.43%** (5/7, 2 pending); evidence 1 entry, chain valid;
  no review → lessons unavailable for this case.
- Aggregate: mean MTTD **2.0 h** (basis 1/2), mean MTTC **1.5 h** (2/2),
  mean MTTR **15.0 h** (2/2).
- Lessons: **3** exported from case 1 (1 review lesson + 2 action items)
  in learning-core/project-memory shape.

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
one-step phase transitions + timestamp stamping, hand-checked
MTTD/MTTC/MTTR + unavailable reasons, aggregate means/basis, timeline
sorting, secret-shape refusal, hash-chain validity + content-not-stored,
tamper detection (edit/delete/reorder), evidence input validation
(incl. file hashing), checklist scoring with unlisted=pending, lessons
shape + datapack + unavailable-without-review, Markdown report labels,
full CLI lifecycle on a temp case file + exit codes, demo assertions on
the synthetic examples, LangChain tools.

## Honest limits / gates

- **Records, not response**: nothing here contains, eradicates, recovers,
  notifies, or connects to anything. A human (or a separately approved
  tool) does the work; this keeps the case honest.
- Evidence chain is tamper-evident only (above); anchor the head hash
  externally. Content is hashed, not preserved — keep the originals
  wherever your retention policy says.
- Single JSON file, single writer: right-sized for one operator's cases,
  not concurrent multi-responder use. No locking beyond atomic rename.
- Metrics are only as good as the timestamps recorded; basis counts say
  how many cases actually contributed.
- The secret-shape guard catches common patterns (`password=...`,
  private-key blocks, common token prefixes); it is a guard rail, not
  DLP. Still never paste secrets into a case.
- Real use gate: Erik opens a case file for a real incident on his own
  systems and records as he goes; the synthetic examples prove the math
  and the chain, nothing about any real posture.

## License

MIT — see LICENSE.
