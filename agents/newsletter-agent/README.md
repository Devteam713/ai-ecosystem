# Newsletter Agent

Issue builder from supplied sections, subscriber analytics from CSV
import, list-hygiene flags, and an approval-gated send queue. Python
3.12, standard library only; no network, no email-provider connectors,
no credentials. Original code, no vendor branding. TEAM 4 — Content & Media.

**This agent never sends.** Issues move
`draft → approved → ready_to_send`, `sent` is **always false**, and
approval requires a named approver (`--by Erik`). There is no send
command and no LangChain send tool; Erik sends in his provider
manually. Hygiene flags are review prompts — nobody is removed.

Missing data is unavailable, never invented: open/click rates exist
only when `sent`/`opens`/`clicks` fields were supplied. Emails are
masked in hygiene output. Bundled example data is labeled synthetic.

## Quick start

```bash
cd ~/workspace/newsletter-agent
python3 -m newsletteragent demo
python3 -m newsletteragent build-issue --subject "December update" \
    --section "Lead: body text here" --section "Tips: more body text"
python3 -m newsletteragent analytics snapshots.csv
python3 -m newsletteragent hygiene subscribers.csv --as-of 2026-12-24
python3 -m newsletteragent issue-add --subject "December update" --section "Lead: body"
python3 -m newsletteragent issue-approve issue-0001 --by Erik
python3 -m newsletteragent issue-ready issue-0001   # sent stays false
python3 -m unittest discover -s tests -v   # 11 tests
```

JSON on stdout; exit **0** ok (unavailable metrics in-band), **2**
input/state error. Issue state in one JSON store (`--store`, default
`newsletter-store.json`), atomic writes.

## How it works

- **Issue builder**: subject + supplied sections (`Heading: body` or
  `--sections-file` JSON) → word counts, links found, reading-time
  estimate (200 wpm, stated), preheader (supplied, else first 140
  chars of first section, labeled). No copy is invented; subject is
  required from Erik.
- **Subscriber analytics** (snapshot CSV: `date, subscribers` plus
  optional `sent, opens, clicks, unsubscribes`): first→last growth,
  net + %, avg net/day, aggregate open rate, click rate, and
  click-to-open — each rate only when its fields exist, with basis
  stated; otherwise `available: false` with reason.
- **List hygiene** (subscriber CSV: `email` plus optional `status,
  subscribed_date, last_activity`): invalid format, duplicates, role
  accounts, unsubscribed/bounced/complained/suppressed status,
  inactivity >180d (configurable; unavailable without an activity
  field). Emails masked (`a***@example.com`).

CSV `# SYNTHETIC` comment lines label a dataset synthetic in output.

## LangChain tools

`newsletteragent/langchain_tools.py`: `issue_builder`,
`analytics_report`, `hygiene_report`, `issue_queue_status`
(read-only) — JSON strings, `@tool`-wrapped when `langchain_core` is
importable. No approve/send tool. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) enforces the gate.

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m newsletteragent demo` — **generated sample data, not
Erik's records**:

- Synthetic snapshots: 1,000 → 1,250 subscribers (+250, +25.0%,
  4.098/day), open rate **30.73%**, click rate **5.39%**,
  click-to-open 17.54%, 12 unsubscribes
- Synthetic list hygiene: 8 rows, 7 unique emails, 6 flagged
  (duplicate 1, invalid 1, role 1, unsubscribed 1, bounced 1,
  inactive>180d 3 — overlaps counted per flag)
- Synthetic issue built, approved, ready_to_send, `sent: false`;
  nothing sent anywhere

## Honest limits / gates

- No sending, no provider sync, no deliverability/authentication
  (SPF/DKIM) checks — Erik's provider remains the system of record.
- Rates are aggregate over supplied snapshots; Apple Mail privacy,
  bot clicks, and provider definitions are not modeled.
- Hygiene flags can false-positive (role accounts may be legit);
  Erik reviews before removing anyone in his provider.
- Single-writer JSON store. Sending integration is a gate: Erik's own
  provider account/API key, separate explicit approval, never assumed.

## License

MIT — see LICENSE.
