# Firefly — AI CFO Agent

Read-only AI CFO over Erik's Plaid-linked accounts. Connect every
account, asset, and position; Firefly reports net worth, cash vs
invested vs debt, liquidity runway, spending, recurring bills,
upcoming due dates, concentration/anomaly flags — every figure
labeled with the accounts and dates it covers.

## Run

```bash
cd ~/workspace/firefly-agent
python3 -m firefly brief [--days 90]   # full CFO brief (Markdown)
python3 -m firefly accounts
python3 -m firefly spending [--days 30]
python3 -m firefly recurring
python3 -m firefly due
python3 -m unittest discover -s tests  # 9 tests, stdlib only
```

Core is Python stdlib only; data comes from the Muse Plaid connector
CLI (`/opt/hatch/bin/plaid`), which is read-only by design.

## LangChain agent

`firefly/langchain_tools.py` exposes `cfo_brief`, `net_worth_summary`,
`spending_summary`, `recurring_summary`, `due_soon_summary` as
LangChain `@tool`s when `langchain_core` is installed (plain functions
otherwise), plus `SYSTEM_PROMPT` (also in `SYSTEM_PROMPT.md`).
Agent skills live in `skills/` (data-analysis, tool-use, web-research,
agent-memory).

LangSmith tracing env (set in the runtime, key never in code/chat):

```bash
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_AGENT_ID=firefly
LANGSMITH_AGENT_ENVIRONMENT=production
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<set in secret manager / host env only>
```

## Gates / honest limits

- **Coverage = linked accounts only.** One institution linked today;
  add more through Plaid's add-account flow before calling any total
  complete. Partial coverage is flagged in every brief.
- **Brokerage holdings** appear only if an investment account is
  linked; otherwise Firefly says so instead of showing zero.
- **Balances are last-reported, not live**, and can lag the bank.
- **Read-only forever:** no moving money, paying bills, or trading
  capability exists in this package. General information, not
  personalized financial advice.
- Recurring amounts are Plaid-detected streams (active only);
  `average_amount` can include one-offs — verify before quoting a
  monthly cost.
