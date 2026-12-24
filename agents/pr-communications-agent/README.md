# PR / Communications Agent

Media contact register, press-release **draft** workflow with a named approval gate, coverage log, messaging/talking points, and crisis comms checklist. Distinct from social-media (posting) and marketing (campaigns/ads). **There is no sending/pitching capability at all.** Python 3.12, standard library only; no network, no connectors,
no secrets (secret-shaped fields are refused by validation). Missing data
is reported as **unavailable**, never invented. Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/pr-communications-agent
python3 -m prcomms demo
python3 -m prcomms contacts examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms release-check examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms coverage examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms talking-points examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms crisis --type outage --severity medium
python3 -m unittest discover -s tests -v
```

JSON on stdout; exit **0** ok, **2** error. `demo` runs on the synthetic
example at fixed as-of 2026-01-01.

## Demo (real run; synthetic data)

`python3 -m prcomms demo` — **3 invented media contacts** (2 technology,
1 business; 1 do-not-contact honored, 1 missing contact detail =
unavailable). Releases: rel-1 in_review and ready_for_approval, rel-2 draft
missing body/boilerplate/media_contact, rel-3 approved with a named
approver recorded — and the demo send attempt still returns
`sent: false, blocked: true` because the tool has no sender. Coverage:
3 items, reach known 5,000 with 2 items missing reach, sentiment
positive/neutral/unrated as supplied. Talking points: 1 stale, 1 missing
proof. Crisis checklist: 8 steps, external ones gated on Erik's named
approval, confirmed facts unavailable rather than invented.

## LangChain tools

`prcomms/langchain_tools.py` — JSON-string tools, `@tool` when
`langchain_core` is importable, plain functions otherwise. `SYSTEM_PROMPT`
(see SYSTEM_PROMPT.md) carries the approval gates.

## Honest limits / gates

- No sender, no pitch tool, no media database, no scraping: contact details, coverage, reach, and sentiment exist only if you supply them; missing = unavailable.
- Approval is a recorded named approver on the exact text (`approved_by`); even an approved release is `sendable_by_this_tool: false` — distribution is a separate, explicitly approved manual step by Erik.
- Talking points without supplied proof are flagged, not fact-checked; crisis checklist never invents facts.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
