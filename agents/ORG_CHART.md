# Agent Org Chart — Professional Staff by Department

**Fleet:** 65 agents categorized, all in `Devteam713/ai-ecosystem` `agents/` (2026-12-24; forex/broker/special-ops landed at `c19e5ce`, then real-estate/tax/insurance/health-wellness/travel/ecommerce/community/grants-funding added, then health/registry added, then data-engineer/ai-ml-engineer/designer-brand/events/fleet-vehicle/home added)
**Learning status:** every agent wired to Agent Learning Core (`learning.py` + `LEARNING.md`); initial training cycles 2026-12-24: 31 agents/481 tests, then forex/broker/special-ops, then 8 more agents/83 tests, then health/registry 27 tests — all pass (incl. 6 niche agents/93 tests), experiences logged, curriculum per agent. Feedback-driven bounded adaptation — not ML training.
**Reporting line (all agents):** Agent → Department Head (role) → Chief of Staff Agent → CEO Strategy Agent → Erik (owner). Supervisor Agent provides cross-department oversight and health reporting to the Executive Office.

```
Erik (Owner / CEO)
└── Executive Office
    ├── Chief of Staff Agent — coordination, priorities, follow-ups
    ├── CEO Strategy Agent — OKRs, decisions, scenarios, board briefs
    └── Supervisor Agent — fleet registry, health checks, escalations
        ├── Finance Department (CFO)
        ├── Trading Desk (Chief Investment Officer)
        ├── Revenue Department (Chief Revenue Officer)
        ├── Operations Department (Chief Operating Officer)
        ├── Technology Department (Chief Technology Officer)
        ├── Legal, Risk & Security (General Counsel / CISO)
        └── Knowledge & Development (Chief Knowledge Officer)
```

## Executive Office — 4 staff
Reports to: Erik. Department head role: Chief of Staff.

| Agent | Professional role | Responsibility |
|---|---|---|
| chief-of-staff-agent | Chief of Staff | Priorities board, decision/follow-up tracking, weekly review, briefing packs |
| ceo-strategy-agent | Chief Strategy Officer | OKRs, weighted decisions, initiative portfolio, scenarios, board brief |
| supervisor-agent | Director of Agent Operations | Fleet registry/health, task queue, escalations, daily supervisor report |
| grants-funding-agent | Grants & Funding Manager | Opportunity tracker, deadline alerts, eligibility scoring, application packs — no auto-submit |

## Finance Department (CFO org) — 10 staff
Reports to: Chief of Staff. Department head role: Chief Financial Officer (cfo-finance-agent).

| Agent | Professional role | Responsibility |
|---|---|---|
| cfo-finance-agent | Chief Financial Officer | P&L/balance sheet/cash flow, burn/runway, budget variance, 13-week forecast |
| profit-loss-agent | Financial Controller | Granular P&L, margins, variance drivers, per-product/channel profitability |
| business-analytics-agent | Business Intelligence Analyst | KPIs, cohorts/segments, anomalies, labeled forecasts, funnel |
| firefly-agent | Personal CFO | Read-only Plaid net worth/spending/recurring briefs (Erik's personal finances) |
| rekit-advisor | Wealth Advisor | Goals, manual assets/debt, net-worth planning, alerts (read-only, cannot trade) |
| real-estate-agent | Real Estate Analyst | Mortgage amortisation, rent-vs-buy, cap rate/cash-on-cash/NOI, down-payment plan |
| tax-agent | Tax Planning Coordinator | Income/deduction tracking, quarterly estimates (explicit assumptions), deadlines — not tax advice |
| insurance-agent | Insurance & Risk Coordinator | Policy register, renewal alerts, coverage-gap checklist, claim tracker |

| payroll-agent | Payroll Manager | Masked pay register, gross-to-net with user-supplied rates only, approval-gated finalize — no payments sent |
| accounting-bookkeeping-agent | Bookkeeper / Staff Accountant | Chart of accounts, balanced double-entry journal, trial balance, bank reconciliation, period close |

## Trading Desk (CIO org) — 7 staff
Reports to: Chief of Staff. Department head role: Chief Investment Officer (desk lead: backtesting-agent for validation). Paper/education only — no live orders, keys, or profit promises.

| Agent | Professional role | Responsibility |
|---|---|---|
| options-trader-agent | Options Trader | Black-Scholes/Greeks/IV, strategy payoffs, paper positions |
| crypto-agent | Crypto Portfolio Manager | Cost basis, DCA backtest, volatility/drawdown, rebalance plan (paper) |
| stocks-etf-agent | Equity/ETF Portfolio Manager | Allocation, dividends, expense drag, Sharpe/beta, rebalance plan (paper) |
| forex-agent | FX Trader | Pip value, risk sizing, margin/swap math, session windows, paper journal |
| broker-agent | Execution / Broker Relations | Broker scorecard, paper fill simulation, fee reconciliation, best execution |
| backtesting-agent | Quantitative Researcher | Strategy backtests, walk-forward, parameter sweep + overfit warnings |
| volatility-agent | Risk Analyst (Volatility) | Realized vol estimators, regimes, EWMA forecast, vol-target sizing |

## Revenue Department (CRO org) — 10 staff
Reports to: Chief of Staff. Department head role: Chief Revenue Officer (sales-crm-agent as pipeline lead).

| Agent | Professional role | Responsibility |
|---|---|---|
| sales-crm-agent | VP of Sales | Pipeline, lead scoring, weighted forecast, follow-ups, stale deals |
| marketing-agent | VP of Marketing | CAC/ROAS by channel, budget allocation model, A/B significance, funnel |
| social-media-agent | Social Media Manager | Post queue with named-approver gate, engagement/best-times analytics |
| traffic-agent | Web Analytics Manager | Sessions, UTM attribution, anomalies, bot heuristics, funnel |
| customer-support-agent | Customer Support Lead | Ticket queue/SLA, CSAT, canned replies behind approval, escalations |
| ecommerce-agent | E-commerce Manager | Catalog, margin/pricing, inventory alerts, order analytics, listing quality |
| community-agent | Community Manager | Growth/engagement analytics, moderation queue + announcement calendar behind approval gates |

| customer-success-agent | Customer Success Manager | Account health, onboarding, renewal risk, QBR drafts, playbooks |
| partnerships-bd-agent | Partnerships / BD Manager | Partner register/pipeline, referral commissions, co-marketing, scorecards |
| pr-communications-agent | PR & Communications Manager | Media register, press-release approval workflow (no sending), coverage, crisis comms |

## Operations Department (COO org) — 6 staff
Reports to: Chief of Staff. Department head role: Chief Operating Officer (operations-people-agent).

| Agent | Professional role | Responsibility |
|---|---|---|
| operations-people-agent | Chief Operating Officer | Inventory/reorder/EOQ, vendor scorecard, SOP runs, headcount vs budget |
| human-resources-agent | Human Resources Director | Records (PII masked), onboarding, PTO, reviews, cert expiry, turnover |
| procurement-vendor-agent | Procurement Manager | Vendor/contracts, renewal alerts, quote scoring, purchase approval gate |
| enterprise-data-agent | Data Governance Manager | Catalog, profiling, quality checks, lineage, PII flagging, audit log |
| fleet-vehicle-agent | Fleet Manager | Vehicle register, maintenance by date/mileage, fuel/MPG/cost-per-mile, renewal alerts, TCO |

| inventory-warehouse-agent | Inventory / Warehouse Manager | SKU/bin stock, cycle counts, reorder alerts, ABC, shrinkage |

## Technology Department (CTO org) — 10 staff
Reports to: Chief of Staff. Department head role: Chief Technology Officer (engineering-devops-agent).

| Agent | Professional role | Responsibility |
|---|---|---|
| engineering-devops-agent | VP of Engineering / DevOps | Repo health, incidents/postmortems, deploy gate, tech debt, dependency audit |
| qa-testing-agent | QA Manager | Test plans/cases, coverage, bug triage, flaky-test detection |
| product-manager-agent | Product Manager | Roadmap, RICE scoring, backlog/stories, release notes, experiments |
| project-memory-agent | Knowledge Systems Engineer | One datapack → Claude/Cursor/Codex/Gemini rules, drift check, review gate |
| context-aware-agent | Context Engineer | Signal snapshot/freshness/conflicts, relevance context packs, suggestions |
| agent-learning-core | Director of Agent Learning | Experience log, lesson extraction, bounded adaptation, drift, curriculum |
| data-engineer-agent | Data Engineer | Pipeline register, ETL definitions/run log, schema changes, freshness SLA, transform catalog |
| ai-ml-engineer-agent | AI/ML Engineer | Model registry, eval tracking/comparison, experiments, deployment gate, drift (PSI) |
| designer-brand-agent | Brand Designer | Brand guidelines/assets, design tokens export, review checklist, consistency checker |
| registry-agent | Registry / Asset Systems Manager | Universal entity registry (agents/assets/domains/licenses/keys-by-reference), expiry alerts, duplicate detection, audit history, fleet-sync drift — secret values refused |

## Legal, Risk & Security (General Counsel / CISO org) — 10 staff
Reports to: Chief of Staff. Department head role: General Counsel / CISO.

| Agent | Professional role | Responsibility |
|---|---|---|
| legal-compliance-agent | General Counsel (tracking) | Contract register, renewal/notice alerts, obligations, risk register — not legal advice |
| special-ops-agent | Chief Information Security Officer | Defensive ops: asset/exposure register, hardening, incident playbooks, tabletops |
| vulnerability-hunter-agent | Vulnerability Management Lead | Supplied-findings register, CVSS, KEV flagging, prioritization, SLA/retest — analysis only, no scanning/exploitation |
| threat-detection-agent | SOC Manager | Alert triage, defanged IOC register, Sigma-style rule library, ATT&CK coverage, FP tuning |
| incident-response-agent | Incident Response Lead | IR cases, hash-chained evidence register, containment checklists, post-incident lessons |
| identity-access-agent | Identity & Access Manager | Access register (references only), MFA audit, privileged reviews, dormant/orphaned flags, recertification |
| network-defense-agent | Network Security Lead | Asset/segment register, firewall rule review, SPF/DKIM/DMARC grading, exposure inventory from own reports |
| security-awareness-agent | Security Awareness Manager | Authorized internal simulation results tracker (no sending), training/policy completion, dept risk trend |

| risk-management-agent | Enterprise Risk Manager | Risk register inherent/residual, controls, KRIs, appetite, heat map |
| internal-audit-agent | Internal Auditor | Audit universe/plan, control testing, findings, management actions — no assurance claims |

## Knowledge & Development — 8 staff
Reports to: Chief of Staff. Department head role: Chief Knowledge Officer (research-agent).

| Agent | Professional role | Responsibility |
|---|---|---|
| research-agent | Research Director | Cited briefs from supplied sources, claim/evidence table, contradiction flags |
| learning-coach-agent | Learning & Development Coach | Study plans, SM-2 spaced repetition, quizzes from notes, skill gaps |
| health-wellness-agent | Wellness Coordinator | Habit/workout/sleep logging, trends, streaks, goals — tracking only, no medical advice |
| travel-agent | Travel Coordinator | Trip/budget/itinerary/packing planning, supplied-rate currency conversion — no booking |
| events-agent | Events Manager | Event planning, budget, RSVP/capacity, vendor/task timeline, run-of-show |
| home-agent | Household Manager | Household inventory, maintenance, bills/subscriptions, warranties, chore rotation |
| health-agent | Health Records Coordinator | Conditions/medications/allergies register, appointments, adherence log, lab trends vs user-supplied ranges, coverage/providers/documents — records/admin only, NOT medical advice, PII masked |

| sustainability-esg-agent | Sustainability / ESG Coordinator | Emissions estimates from user-supplied factors, energy/water/waste, goals, disclosure checklist |

## Headcount summary

| Department | Head role | Staff |
|---|---|---|
| Executive Office | Chief of Staff | 4 |
| Finance | CFO | 10 |
| Trading Desk | CIO | 7 |
| Revenue | CRO | 10 |
| Operations | COO | 6 |
| Technology | CTO | 10 |
| Legal, Risk & Security | General Counsel / CISO | 10 |
| Knowledge & Development | Chief Knowledge Officer | 8 |
| **Total** | | **65** |

## Verification & discrepancies

- Repo `agents/AGENTS_INDEX.md` at `3162d39` lists exactly 31 agents; all 31 appear above exactly once, no invented agents.
- forex-agent, broker-agent, special-ops-agent exist in workspace and were building/pushing in parallel; categorized above as — if their push landed after this chart, headcount in repo becomes 34 with no category changes.
- Older workspace dirs (ads-agent, ai-chat-agent, sentenial-x-*, six-agent desks, etc.) are not part of this fleet/repo index and are excluded — flag if Erik wants them staffed into departments too.
- Every agent has exactly one home department; cross-department work routes through Chief of Staff / Supervisor.
