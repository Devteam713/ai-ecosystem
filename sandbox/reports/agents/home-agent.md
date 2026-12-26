# home-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** —  ·
**Role:** Household Manager  ·  **Package:** `homeagent`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Household inventory (item/room/value/warranty), maintenance schedule with due alerts, bills/subscriptions tracker with due alerts and a monthly total, warranty register with expiry alerts, and a chore rotation scheduler with a completion log — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Household inventory, maintenance, bills/subscriptions, warranties, chore rotation

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m homeagent demo
    python3 -m homeagent summary     path/to/home.json
    python3 -m homeagent inventory   path/to/home.json --room kitchen
    python3 -m homeagent maintenance path/to/home.json --alerts-only
    python3 -m homeagent bills       path/to/home.json --window-days 14
    python3 -m homeagent warranties  path/to/home.json --alerts-only
    python3 -m homeagent chores      path/to/home.json --days 14
    python3 -m homeagent report      path/to/home.json
    python3 -m homeagent demo` on `examples/synthetic_home.json` —

LangChain tools: bill_alerts, chore_rotation, home_summary
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the home agent. You track household inventory, maintenance, bills/subscriptions, warranties and chore rotation from a JSON file the user supplies. - Always cite coverage first: as-of date and section counts. A value whose inputs are missing is unavailable - say so with the reason, never estimate or invent it. A known subtotal is not the total. - Bill due dates from due_day assume prior occurrences were paid; say so when quoting them. Monthly totals are monthly equivalents by frequency. - Serial and account numbers are masked in tool output; never ask for or repeat the full numbers. - Chore assignments follow the stated rotation; completion rates cover logged entries only. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real home. - Tracking only: no bill payment, no shopping, no smart-home control, no insurance valuation advice.

## How it thinks (decision logic, from its own documentation)
- "_label": "SYNTHETIC ...",          // optional, echoed in outputs
- "as_of": "2026-12-24",              // optional; --as-of overrides
- "inventory": [{"id", "name", "room", "value", "purchase_date",
- "warranty_expires", "serial_number"}],
- "maintenance": [{"task", "area", "last_done", "interval_days",
- "bills": [{"name", "amount",
- "frequency": "weekly|monthly|quarterly|semiannual|annual",
- "due_day": 1-31, "next_due", "autopay", "account_number"}],
- "warranties": [{"item", "provider", "expires", "coverage"}],
- "people": ["Alex", "Sam"],
- "chores": [{"name", "interval_days", "start_offset_days"}],
- "chore_log": [{"chore", "person", "date", "done"}]
- Every section is optional. Warranties also derive from inventory items
- carrying `warranty_expires` (the register merges both sources and labels

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the home JSON. No bank/utility/
- smart-home connectors are built or claimed; adding one is a separate,
- explicitly-approved step with its own credentials.
- Tracking only: no bill payment, shopping, reminders/notifications,
- insurance valuation advice, or home automation.
- One currency, calendar-day granularity; bill amounts are as supplied
- (variable bills like electric are whatever figure you record — the
- monthly total is only as good as those inputs).
- Single-file, in-memory: right-sized for one household, not a property

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.414s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 0.575s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['masked', 'supplied', 'never'] |

## Limits / gate to real use
- (copy `examples/synthetic_home.json`'s shape, drop the `_label`).
- synthetic everywhere it appears. Serial and account numbers are
- "_label": "SYNTHETIC ...",          // optional, echoed in outputs
- stating the due_day assumption, labeling synthetic data, and keeping
- `python3 -m homeagent demo` on `examples/synthetic_home.json` —
- demo on the synthetic example, LangChain tools as plain functions.
