# Workplace Investigation Agent

HR-adjacent case tracker, interview-notes register (masked),
allegation/evidence matrix, findings **draft** generator and timeline —
over records **you supply** (CSV/JSON). Python 3.12, standard library
only. **No legal conclusions**: determinations are reported only as
supplied by the investigator, findings are drafts for human review, and
nothing here is legal advice. Missing data is **unavailable**, never
estimated. Personal data is masked in all output. Original code, no
vendor branding.

Boundary: lawful use on **Erik's own matters only**. No doxxing, no
third-party personal-data aggregation or harvesting, no surveillance.
The gate to real records is explicit: **Erik supplies the case records**
(from his own notes/HR correspondence). Bundled examples are labeled
synthetic everywhere.

## Quick start

```bash
cd ~/workspace/workplace-investigation-agent
python3 -m workplaceinv demo
python3 -m workplaceinv cases      cases.csv
python3 -m workplaceinv interviews interviews.csv
python3 -m workplaceinv matrix     matrix.csv
python3 -m workplaceinv findings   matrix.csv
python3 -m workplaceinv timeline   events.csv
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **cases**: register from `case_id, title, category, status,
  opened_date, closed_date, priority`. Counts by status/category,
  open-case age in days measured to the latest date present in the
  supplied data (labeled `as_of`), overdue flags only against a
  supplied `due_date`. Missing dates make age unavailable, not guessed.
- **interviews**: register from `interview_id, case_id, interviewee,
  role, interviewer, date, notes_summary, follow_up`. Names are masked
  to initials; emails, phone numbers and ID-like numbers in notes are
  redacted. Follow-ups due are listed; the register organizes supplied
  notes, it does not assess credibility.
- **matrix**: allegation/evidence matrix from `allegation_id, case_id,
  allegation, evidence_ref, evidence_type, stance, determination`.
  One row per evidence item; `stance` (supports/contradicts/neutral) and
  `determination` (substantiated/unsubstantiated/inconclusive) are
  **as supplied only**. Allegations with no evidence rows are flagged;
  a missing determination is unavailable, never inferred from stance.
- **findings**: a structured findings **DRAFT** built from the matrix
  file — allegation, evidence list, supplied determination or
  "unavailable — no determination supplied". Explicitly no legal
  conclusions, not legal advice, human review required.
- **timeline**: events from `date, case_id, event, source_ref`, sorted;
  undated events listed separately as date unavailable; gaps over
  30 days between dated events flagged. Events are as supplied; the
  timeline does not verify them.

## LangChain tools

`workplaceinv/langchain_tools.py`: `case_register`, `interview_register`,
`allegation_matrix`, `findings_draft`, `case_timeline` — JSON strings,
`@tool`-wrapped when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT.md` forbids legal conclusions and unmasking.

## Demo (synthetic)

`python3 -m workplaceinv demo` runs on the labeled synthetic examples in
`examples/` (fake case, fake people — names still masked in output).
See the demo output for counts; README numbers are quoted from a real
run, not hand-written.

## Honest limits / gates

- Organizes supplied records only: no HR-system, email or messaging
  connector is built or claimed; no fetching of any kind.
- Masking is pattern-based (initials, email/phone/ID patterns); it is a
  safeguard, not a guarantee — review output before sharing.
- Determinations, credibility and outcomes belong to the human
  investigator/HR/counsel, not this tool.

## License

MIT — see LICENSE.
