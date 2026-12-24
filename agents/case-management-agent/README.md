# Case Management Agent

Investigation case register, evidence register with SHA-256 hash chain +
verification, chain-of-custody log, and deadline/overdue flags — over
records **you supply** (CSV/JSON) about **your own lawful matters and
assets**. Python 3.12, standard library only. No doxxing, no third-party
personal-data aggregation, no legal conclusions or legal advice. Missing
data is **unavailable**, never estimated. PII is masked in outputs;
secret-shaped values are refused and never echoed. Original code, no
vendor branding.

The gate to real use is explicit: **Erik supplies the case/evidence/
custody exports**. Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/case-management-agent
python3 -m casemgmt demo
python3 -m casemgmt cases     cases.csv [--today 2026-12-24]
python3 -m casemgmt evidence  evidence.csv
python3 -m casemgmt verify    evidence_export.json
python3 -m casemgmt custody   custody.csv
python3 -m casemgmt deadlines cases.csv [--today 2026-12-24]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **cases**: register from `case_id, title, matter_type, status,
  opened_date, deadline, owner`. Status counts, open/closed, overdue ids,
  duplicate-id flags, per-case missing fields. Owner is masked.
- **evidence**: register from `evidence_id, case_id, description, source,
  collected_at, collected_by, file_name` plus `sha256` (supplied, validated
  as 64-hex) or `content_text` (hashed for you). Each record gets
  `chain_hash = SHA256(prev_hash + canonical record)`, genesis `0`*64.
  The chain proves the register hasn't changed since chaining — it does
  **not** prove evidence is authentic or admissible. Keep originals
  read-only; this tool never modifies evidence files.
- **verify**: recomputes the chain from an exported register (the
  `evidence` output saved as JSON) and reports every break (missing hash,
  prev-hash mismatch, record changed). It never repairs silently.
- **custody**: log from `evidence_id, case_id, from_holder, to_holder,
  transferred_at, purpose, condition`. Holders masked; missing fields,
  out-of-order transfers and holder discontinuities are flagged, never
  filled in. Current holder = last supplied `to_holder`.
- **deadlines**: buckets overdue / due ≤7d / due ≤30d / later / closed /
  unavailable (no deadline supplied). Calendar arithmetic only — not
  filing advice; Erik/lawyer confirm any real deadline.

## LangChain tools

`casemgmt/langchain_tools.py`: `case_register`, `evidence_register`,
`verify_evidence_chain`, `custody_log`, `deadline_flags` — JSON strings,
`@tool`-wrapped when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT.md` carries the boundary rules.

## Demo (synthetic)

`python3 -m casemgmt demo` on the synthetic examples (**synthetic sample
data**, as-of 2026-12-24, rerun 2026-12-24): 4 cases (3 open, 1 closed),
CASE-001 overdue; deadline buckets overdue 1 / due≤7d 1 / closed 1 /
unavailable 1. Evidence: 3 items chained, EV-003 missing sha256 (flagged,
not invented). Custody: 4 entries, 1 deliberate holder discontinuity
flagged on EV-002. Owner email renders as `***@***`. 14 tests, all passing.

## Honest limits / gates

- No case-law, court, people-search or any external connector is built or
  claimed; adding one is a separate approved step, lawful-access only.
- Hashing `content_text` covers the text you paste, not a binary original;
  for files, supply the SHA-256 you computed over the read-only original.
- Masking is output hygiene, not anonymization of the source files —
  store supplied records accordingly.

## License

MIT — see LICENSE.
