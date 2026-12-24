# Retention / Lifecycle Agent

Cohort retention tables, recency/frequency churn-risk flags, lifecycle
segments and approval-gated winback **drafts** — over customer activity
**you supply** as CSV/JSON. Python 3.12, standard library only; no
connectors, no network, **no sending capability**. Missing data is
**unavailable**, never invented. Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the activity
export** (`customer_id, date`, optional `amount`). Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/retention-lifecycle-agent
python3 -m retentionagent demo
python3 -m retentionagent cohorts   activity.csv
python3 -m retentionagent lifecycle activity.csv [--as-of 2026-06-15]
python3 -m retentionagent risk      activity.csv [--as-of 2026-06-15]
python3 -m retentionagent winback   activity.csv --segment dormant
python3 -m retentionagent winback   activity.csv --segment dormant --approved-by "Erik"
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## Methods and limits

- **Cohorts**: cohort = first-seen month in the supplied data; retention
  = share active in cohort month + offset. First-seen left-censors
  customers acquired before the window — stated in output.
- **Lifecycle rules** (thresholds stated in every output): dormant =
  recency > 90d; at_risk = recency > 60d; new = first seen ≤ 30d ago
  (and not at-risk/dormant); loyal = ≥ 5 activities and recent; else
  active. `--as-of` defaults to the max activity date in the data, and
  the basis is always named.
- **Churn risk**: recency/frequency flags with reasons. **No churn
  probability is estimated** — these are transparent rules, not a model.
- **Winback**: template drafts with `{{placeholders}}` for the
  at_risk/dormant/new segments. Status is `draft_pending_approval`
  until a named human passes `--approved-by`, which only marks it
  `approved_for_manual_send`. **`sent` is always false** — this tool
  cannot send email/SMS/push; sending is a manual step elsewhere with
  its own consent/unsubscribe obligations.

## LangChain tools

`retentionagent/langchain_tools.py`: `cohort_retention`,
`lifecycle_segments`, `churn_risk_flags`, `winback_draft` — JSON
strings, `@tool`-wrapped when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT.md` carries the drafts-only rule.

## Demo (synthetic)

`python3 -m retentionagent demo` on `examples/synthetic_activity.csv`
(**synthetic sample data**, rerun 2026-12-24): 10 fake customers,
as-of 2026-06-15 (max date in data). Cohorts: 2026-01 (4 customers)
retention 100/75/25/25/25/50% by month offset; 2026-02 (2) 100/50/50/0/50;
2026-03 (2) 100/50/50/50. Lifecycle: new 2, active 3, loyal 1, at_risk 1,
dormant 3. Churn-risk flags: C03/C10/C06 high (151/115/105 days since
activity), C04 medium (73 days). Winback draft for dormant segment:
audience 3, `draft_pending_approval`, `sent: false`. 11 tests, all passing.

## Honest limits / gates

- No CRM/email-platform connectors are built or claimed; Erik supplies
  the export and sends (or not) outside this tool.
- Identity resolution is the export's: one `customer_id` = one customer.
- Revenue is summed only when `amount` is supplied; otherwise `null`,
  never zero-filled.

## License

MIT — see LICENSE.
