# Rekit Advisor

Erik's read-only financial advisor agent: Firefly CFO analysis (Plaid)
plus durable advisor memory, manual assets, debt/goal/tax/retirement
planners, proactive alerts, a document vault index, and read-only Rekit
paper-trading status. Original Rekit/Firefly naming and copy.

It remembers goals/decisions with dates, has no product agenda, thinks
in decades, and judges decisions against goals. It cannot move money,
pay bills, or place trades. Rekit live gates are untouched: spot-only,
no leverage, capped, hard loss limit, trading-only keys, withdrawals
disabled, live refuses without Erik's explicit enable.

## Run (from ~/workspace/rekit)

```bash
python3 -m advisor brief [--days 90]     # unified advisor brief
python3 -m advisor goals                 # goal progress
python3 -m advisor goal-add "House down payment + closing" --target 60000 --date 2028-01-01
python3 -m advisor note-add "Decision: ..."
python3 -m advisor notes
python3 -m advisor asset-add "Rolex" collectible 12000 --source "appraisal 2026"
python3 -m advisor asset-add "Main wallet" crypto 2500 --address 0x...
python3 -m advisor debt-add "Card" 3000 --apr 24 --minimum 75 --due-day 15
python3 -m advisor debts                 # avalanche vs snowball
python3 -m advisor alerts
python3 -m advisor vault-add "Will" legal ~/docs/will.pdf
python3 -m advisor vault [query]
python3 -m advisor rekit-status          # paper status, read-only
python3 -m unittest discover -s advisor/tests
```

Profile data: `advisor/data/profile.json` (local only, excluded from
zips). Never enter secrets, seeds, keys, or account numbers — the store
refuses secret-like text. Wallet entries are address + label only.

LangChain: `advisor/tools.py` exposes advisor_brief, goals_status,
debt_status, advisor_alerts, retirement_plan, rekit_status (+ Firefly
CFO tools in firefly-agent) and SYSTEM_PROMPT. LangSmith env:
LANGSMITH_ENDPOINT=https://api.smith.langchain.com,
LANGSMITH_AGENT_ID=rekit-advisor, LANGSMITH_AGENT_ENVIRONMENT=production
(register the agent + working key in host env to trace).

## Gates / honest limits

- Coverage = linked Plaid accounts + what Erik enters manually. Link
  more institutions/brokerage through Plaid add-account for a complete
  picture; partial coverage is flagged, never hidden.
- House goal: property price is not the savings target; the owner sets the target
  (down payment + closing) — unset until he does.
- Manual valuations are user-entered with dates; >90 days = stale flag.
- Tax/retirement planners are educational with explicit assumed
  inputs; no tax-law figures are asserted. Not a licensed advisor,
  not SOC 2 certified, no user/AUM claims. Educational only.
- Balances are Plaid last-reported, not live.
