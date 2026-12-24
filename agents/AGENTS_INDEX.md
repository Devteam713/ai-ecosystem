# Agents Index

Standalone agents added 2026-12-24. Each is Python stdlib-only with a CLI,
LangChain tools, a system prompt, and a unittest suite. See each folder's
README for architecture, usage, and honest limits.

| Agent | Purpose |
|---|---|
| [firefly-agent](firefly-agent/) | Read-only personal CFO brief from Plaid data |
| [rekit-advisor](rekit-advisor/) | Goals/debt/tax/retirement advisor; cannot trade or move money |
| [project-memory-agent](project-memory-agent/) | One datapack generating Claude/Cursor/Codex/Gemini rules; drift + review |
| [business-analytics-agent](business-analytics-agent/) | KPIs, cohorts, anomalies, forecast from CSV/JSON business data |
| [context-aware-agent](context-aware-agent/) | Local context signals, freshness, relevance packs, suggestions |
| [enterprise-data-agent](enterprise-data-agent/) | Data catalog, profiling, quality, lineage, PII flags, audit log |
| [ceo-strategy-agent](ceo-strategy-agent/) | OKRs, weighted decisions, portfolio, scenarios, board brief |
| [cfo-finance-agent](cfo-finance-agent/) | P&L/cash flow, burn/runway, variance, 13-week forecast |
| [sales-crm-agent](sales-crm-agent/) | Pipeline, lead scoring, weighted forecast, follow-ups |
| [marketing-agent](marketing-agent/) | CAC/ROAS by channel, budget model, A/B significance |
| [operations-people-agent](operations-people-agent/) | Inventory/reorder, vendor scorecard, SOPs, headcount plan |
| [human-resources-agent](human-resources-agent/) | Directory, onboarding, PTO, reviews, training expiry, turnover; PII masked |
| [traffic-agent](traffic-agent/) | Web traffic analytics: sessions, UTM attribution, anomalies, bot flags, funnel |
| [social-media-agent](social-media-agent/) | Post queue with approval gate (no auto-posting), engagement analytics |
| [customer-support-agent](customer-support-agent/) | Ticket queue/SLA, categorization, canned replies behind approval gate, CSAT |
| [legal-compliance-agent](legal-compliance-agent/) | Contract/obligation/checklist/document/risk tracking; not legal advice |
| [profit-loss-agent](profit-loss-agent/) | Granular P&L: margins, variance drivers, product/channel, break-even, cash vs accrual |
| [options-trader-agent](options-trader-agent/) | Paper/education: Black-Scholes + Greeks, IV, strategy payoffs, risk flags |
| [crypto-agent](crypto-agent/) | Paper portfolio: FIFO/avg cost, DCA backtest, drawdown, rebalance; no wallet/keys |
| [stocks-etf-agent](stocks-etf-agent/) | Paper portfolio: dividends, ETF expense drag, Sharpe/beta, FIFO tax-lot estimate |
| [backtesting-agent](backtesting-agent/) | Paper backtests on supplied OHLCV: SMA/RSI/breakout/custom rules, walk-forward, sweep overfit warnings |
| [volatility-agent](volatility-agent/) | Realized vol estimators, rolling percentile/regime, ATR, IV spread, vol-target sizing (paper) |
| [research-agent](research-agent/) | Cited briefs from supplied sources: claim/evidence, contradictions, quality rubric; fetch opt-in only |
| [supervisor-agent](supervisor-agent/) | Agent registry/health/task queue/escalations over local workspace; no auto-fix or deploy |
| [chief-of-staff-agent](chief-of-staff-agent/) | Priorities/Eisenhower board, decisions/follow-ups, meeting prep, weekly review, briefing packs |

Real profile/balance data, briefs, and `.env` files are intentionally not in
this repo; sample datasets are labeled synthetic/sample.
