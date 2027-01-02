# Agents Index — Devteam713/ai-ecosystem

All agents: Python stdlib, CLI, LangChain tools, tests, synthetic labeled demos.

## Continuous learning

Every agent is wired to Agent Learning Core (`agent-learning-core/`): `learning.py` feedback hook + `LEARNING.md`. Initial training cycle 2026-12-24: 31 agents, 481 tests, all pass; 31 experiences logged, 0 lessons (no failures), curriculum task per agent. Added 2026-12-24: forex-agent (17 tests), broker-agent (19), special-ops-agent (15) — initial training recorded, fleet now 34 agents. Added 2026-12-24: real-estate-agent (12 tests), tax-agent (11), insurance-agent (9), health-wellness-agent (9), travel-agent (11), ecommerce-agent (11), community-agent (10), grants-funding-agent (10) — 83 tests, initial training recorded, fleet now 42 agents. Added 2026-12-24: health-agent (13 tests), registry-agent (14) — 27 tests, initial training recorded, fleet now 44 agents. Added 2026-12-24: data-engineer-agent (16 tests), ai-ml-engineer-agent (16), designer-brand-agent (18), events-agent (16), fleet-vehicle-agent (13), home-agent (14) — 93 tests, initial training recorded, fleet now 50 agents. Added 2026-12-24: cybersecurity defense team — vulnerability-hunter-agent (16 tests), threat-detection-agent (14), incident-response-agent (13), identity-access-agent (19), network-defense-agent (17), security-awareness-agent (16) — 95 tests, initial training recorded, fleet now 56 agents. Defensive/authorized-target only. Added 2026-12-24: final gap sweep — payroll-agent (13 tests), accounting-bookkeeping-agent (12 tests), inventory-warehouse-agent (12 tests), customer-success-agent (11 tests), partnerships-bd-agent (10 tests), pr-communications-agent (10 tests), risk-management-agent (13 tests), internal-audit-agent (11 tests), sustainability-esg-agent (12 tests) — 104 tests, initial training recorded, fleet now 65 agents. Repo fix: corrected learning.py log_experience signature fleet-wide (home argument), pytest collection scoped to root tests/ in pyproject. Feedback-driven bounded adaptation — not ML training. Added 2026-12-24: Growth Team — growth-experiments-agent (14 tests), seo-agent (11), retention-lifecycle-agent (11), referral-affiliate-agent (11); Product Launch Team — launch-manager-agent (13), beta-program-agent (12), pricing-agent (12), documentation-agent (12); Personal Life Team — family-coordinator-agent (9), career-agent (10), home-security-agent (10), errands-concierge-agent (10) — 135 tests, initial training recorded, fleet now 77 agents. Added 2026-12-24: Content & Media Team — content-strategy-agent (11 tests), video-production-agent (11), podcast-agent (11), newsletter-agent (11); Trading Research Team — market-structure-agent (11), sentiment-agent (11), risk-manager-trading-agent (12), trade-journal-agent (11); Infrastructure Team — cloud-cost-agent (11), database-admin-agent (11), api-management-agent (10), release-engineering-agent (11) — 132 tests, initial training recorded, fleet now 89 agents. Added 2026-12-24: Red Team — red-team-planner-agent (21 tests), attack-surface-mapper-agent (16), detection-validation-agent (14), adversary-emulation-library-agent (14); Blue Team — threat-hunting-agent (13), forensics-agent (13), hardening-cis-agent (14), threat-intelligence-agent (15) — 120 tests, initial training recorded, fleet now 97 agents. Added 2026-12-24: Tech Outage Team — incident-commander-agent (14 tests), sre-reliability-agent (13), root-cause-analysis-agent (17), status-comms-agent (16); Investigation Team — case-management-agent (14 tests), fraud-investigation-agent (15), workplace-investigation-agent (12), osint-research-agent (12) — 113 tests, initial training recorded. SRE boundary: no infra changes/restarts/rollbacks without explicit authorization, no invented telemetry. Investigation boundary: lawful, Erik's own matters/assets only, no doxxing/personal-data aggregation, PII masked, no legal conclusions. Reconciled 2026-12-24 after parallel pushes (Content/Trading-Research/Infrastructure `abf6002`, Tech Outage/Investigation `c581483`, Red/Blue `e93e584`): all 105 agent folders verified present in repo; index/org rebuilt to list every folder — fleet now 105 agents. Defensive/authorized-only: adversary-emulation planning + detection validation against Erik's own assets/registered targets/published bug-bounty scope; no exploit code, payloads, credential attacks, malware, evasion tooling, third-party targeting, or network/scanning code. See `agent-learning-core/FLEET_TRAINING_REPORT.md`. Added 2026-12-25: arb-ev-scanner-agent (19 tests, Trading Desk / Trading Research Team) — arbitrage/+EV/middle/promo-conversion alerts over supplied odds; alerts only, never places bets, no book logins/scraping credentials; initial training recorded, fleet now 106 agents. Added 2026-12-25: dex-trading-agent (21 tests, Trading Desk / Trading Research Team) — AMM quotes, fail-closed honeypot/risk gate, paper trading engine; paper only, never signs/sends, no seed/private-key handling, live gate 50 closed paper trades + owner wallet + per-trade approval; initial training recorded, fleet now 107 agents. Added 2026-12-25: Problem-Solving Swarm Team — swarm-coordinator-agent (12 tests), swarm-researcher-agent (11), swarm-critic-agent (12), swarm-synthesizer-agent (12), collaborating via shared JSON task board (decompose/evidence/critique/consensus/synthesize, team demo 22 CLI steps); Crypto Algorithms Team — hash-merkle-agent (14), signatures-keys-agent (13, verify-only, never keys/seeds/signing), consensus-finality-agent (14), encoding-addresses-agent (15), zk-concepts-agent (13, no fake proofs), onchain-forensics-agent (13, supplied-graph heuristics, defensive) — 129 tests, initial training recorded, fleet now 117 agents, 12 teams.

Added 2026-12-25: Erik's personal backtesting team — strategy-designer-agent (8 tests), backtest-engine-agent (14, incl. clever-fox-big-dips v1), risk-stats-validator-agent (10), weekly-strategy-report-agent (6) — 38 tests, initial training recorded, fleet now 121 agents. Paper-only; 75% bar requires win rate + expectancy + PF + sample + out-of-sample.

Added 2026-12-25: opportunity-scanner-agent (11 tests, Trading Desk / Trading Research Team; Erik's personal backtesting team) — broad-universe scan (20 Kraken crypto pairs + 25 equities/ETFs, public daily data), 26 strategy variants/symbol incl. clever-fox dip-buy, walk-forward OOS ranking by shrunk expectancy with drawdown/volatility; proven = win>=75% + expectancy>0 + PF>=1.2 + >=50 OOS trades, else research only; paper-only, never orders/keys, multiple-testing + survivorship warnings; initial training recorded, fleet now 122 agents.

## Fleet (162 agents)

- `agents/accounting-bookkeeping-agent/` — learning wired ✅
- `agents/adversary-emulation-library-agent/` — learning wired ✅
- `agents/agent-learning-core/` — learning wired ✅
- `agents/ai-ml-engineer-agent/` — learning wired ✅
- `agents/api-management-agent/` — learning wired ✅
- `agents/arb-ev-scanner-agent/` — learning wired ✅
- `agents/attack-surface-mapper-agent/` — learning wired ✅
- `agents/backtest-engine-agent/` — learning wired ✅
- `agents/backtesting-agent/` — learning wired ✅
- `agents/beta-program-agent/` — learning wired ✅
- `agents/broker-agent/` — learning wired ✅
- `agents/business-analytics-agent/` — learning wired ✅
- `agents/career-agent/` — learning wired ✅
- `agents/case-management-agent/` — learning wired ✅
- `agents/ceo-strategy-agent/` — learning wired ✅
- `agents/cfo-finance-agent/` — learning wired ✅
- `agents/chief-of-staff-agent/` — learning wired ✅
- `agents/cloud-cost-agent/` — learning wired ✅
- `agents/community-agent/` — learning wired ✅
- `agents/consensus-finality-agent/` — learning wired ✅
- `agents/content-strategy-agent/` — learning wired ✅
- `agents/context-aware-agent/` — learning wired ✅
- `agents/crypto-agent/` — learning wired ✅
- `agents/customer-success-agent/` — learning wired ✅
- `agents/customer-support-agent/` — learning wired ✅
- `agents/data-engineer-agent/` — learning wired ✅
- `agents/database-admin-agent/` — learning wired ✅
- `agents/designer-brand-agent/` — learning wired ✅
- `agents/detection-validation-agent/` — learning wired ✅
- `agents/dex-trading-agent/` — learning wired ✅
- `agents/documentation-agent/` — learning wired ✅
- `agents/ecommerce-agent/` — learning wired ✅
- `agents/encoding-addresses-agent/` — learning wired ✅
- `agents/engineering-devops-agent/` — learning wired ✅
- `agents/enterprise-data-agent/` — learning wired ✅
- `agents/errands-concierge-agent/` — learning wired ✅
- `agents/events-agent/` — learning wired ✅
- `agents/family-coordinator-agent/` — learning wired ✅
- `agents/firefly-agent/` — learning wired ✅
- `agents/fleet-vehicle-agent/` — learning wired ✅
- `agents/forensics-agent/` — learning wired ✅
- `agents/forex-agent/` — learning wired ✅
- `agents/fraud-investigation-agent/` — learning wired ✅
- `agents/grants-funding-agent/` — learning wired ✅
- `agents/growth-experiments-agent/` — learning wired ✅
- `agents/hardening-cis-agent/` — learning wired ✅
- `agents/hash-merkle-agent/` — learning wired ✅
- `agents/health-agent/` — learning wired ✅
- `agents/health-wellness-agent/` — learning wired ✅
- `agents/home-agent/` — learning wired ✅
- `agents/home-security-agent/` — learning wired ✅
- `agents/human-resources-agent/` — learning wired ✅
- `agents/identity-access-agent/` — learning wired ✅
- `agents/incident-commander-agent/` — learning wired ✅
- `agents/incident-response-agent/` — learning wired ✅
- `agents/insurance-agent/` — learning wired ✅
- `agents/internal-audit-agent/` — learning wired ✅
- `agents/inventory-warehouse-agent/` — learning wired ✅
- `agents/launch-manager-agent/` — learning wired ✅
- `agents/learning-coach-agent/` — learning wired ✅
- `agents/legal-compliance-agent/` — learning wired ✅
- `agents/market-structure-agent/` — learning wired ✅
- `agents/marketing-agent/` — learning wired ✅
- `agents/network-defense-agent/` — learning wired ✅
- `agents/newsletter-agent/` — learning wired ✅
- `agents/onchain-forensics-agent/` — learning wired ✅
- `agents/operations-people-agent/` — learning wired ✅
- `agents/opportunity-scanner-agent/` — learning wired ✅
- `agents/options-trader-agent/` — learning wired ✅
- `agents/osint-research-agent/` — learning wired ✅
- `agents/partnerships-bd-agent/` — learning wired ✅
- `agents/payroll-agent/` — learning wired ✅
- `agents/podcast-agent/` — learning wired ✅
- `agents/pr-communications-agent/` — learning wired ✅
- `agents/pricing-agent/` — learning wired ✅
- `agents/procurement-vendor-agent/` — learning wired ✅
- `agents/product-manager-agent/` — learning wired ✅
- `agents/profit-loss-agent/` — learning wired ✅
- `agents/project-memory-agent/` — learning wired ✅
- `agents/qa-testing-agent/` — learning wired ✅
- `agents/real-estate-agent/` — learning wired ✅
- `agents/red-team-planner-agent/` — learning wired ✅
- `agents/referral-affiliate-agent/` — learning wired ✅
- `agents/registry-agent/` — learning wired ✅
- `agents/rekit-advisor/` — learning wired ✅
- `agents/release-engineering-agent/` — learning wired ✅
- `agents/research-agent/` — learning wired ✅
- `agents/retention-lifecycle-agent/` — learning wired ✅
- `agents/risk-management-agent/` — learning wired ✅
- `agents/risk-manager-trading-agent/` — learning wired ✅
- `agents/risk-stats-validator-agent/` — learning wired ✅
- `agents/root-cause-analysis-agent/` — learning wired ✅
- `agents/sales-crm-agent/` — learning wired ✅
- `agents/security-awareness-agent/` — learning wired ✅
- `agents/sentiment-agent/` — learning wired ✅
- `agents/seo-agent/` — learning wired ✅
- `agents/signatures-keys-agent/` — learning wired ✅
- `agents/social-media-agent/` — learning wired ✅
- `agents/special-ops-agent/` — learning wired ✅
- `agents/sre-reliability-agent/` — learning wired ✅
- `agents/status-comms-agent/` — learning wired ✅
- `agents/stocks-etf-agent/` — learning wired ✅
- `agents/strategy-designer-agent/` — learning wired ✅
- `agents/supervisor-agent/` — learning wired ✅
- `agents/sustainability-esg-agent/` — learning wired ✅
- `agents/swarm-coordinator-agent/` — learning wired ✅
- `agents/swarm-critic-agent/` — learning wired ✅
- `agents/swarm-researcher-agent/` — learning wired ✅
- `agents/swarm-synthesizer-agent/` — learning wired ✅
- `agents/tax-agent/` — learning wired ✅
- `agents/threat-detection-agent/` — learning wired ✅
- `agents/threat-hunting-agent/` — learning wired ✅
- `agents/threat-intelligence-agent/` — learning wired ✅
- `agents/trade-journal-agent/` — learning wired ✅
- `agents/traffic-agent/` — learning wired ✅
- `agents/travel-agent/` — learning wired ✅
- `agents/video-production-agent/` — learning wired ✅
- `agents/volatility-agent/` — learning wired ✅
- `agents/vulnerability-hunter-agent/` — learning wired ✅
- `agents/weekly-strategy-report-agent/` — learning wired ✅
- `agents/workplace-investigation-agent/` — learning wired ✅

- `agents/penetration-tester-agent/` — learning wired ✅
- `agents/soc-analyst-agent/` — learning wired ✅
- `agents/threat-intelligence-researcher-agent/` — learning wired ✅
- `agents/incident-responder-agent/` — learning wired ✅
- `agents/security-engineer-agent/` — learning wired ✅
- `agents/application-security-agent/` — learning wired ✅
- `agents/cloud-security-agent/` — learning wired ✅
- `agents/devsecops-supply-chain-agent/` — learning wired ✅
- `agents/detection-engineer-agent/` — learning wired ✅
- `agents/malware-analyst-agent/` — learning wired ✅
- `agents/grc-compliance-agent/` — learning wired ✅
- `agents/ai-security-agent/` — learning wired ✅
- `agents/purple-team-agent/` — learning wired ✅
- `agents/security-architect-agent/` — learning wired ✅
- `agents/bug-bounty-triage-agent/` — learning wired ✅
- `agents/third-party-risk-agent/` — learning wired ✅
- `agents/privacy-engineer-agent/` — learning wired ✅
- `agents/ot-iot-security-agent/` — learning wired ✅
- `agents/cryptography-engineer-agent/` — learning wired ✅
- `agents/fpna-budgeting-agent/` — learning wired ✅
- `agents/project-program-manager-agent/` — learning wired ✅
- `agents/logistics-fulfillment-agent/` — learning wired ✅
- `agents/it-support-helpdesk-agent/` — learning wired ✅
- `agents/ux-researcher-agent/` — learning wired ✅
- `agents/advertising-paid-media-agent/` — learning wired ✅
- `agents/knowledge-manager-agent/` — learning wired ✅
Added 2026-12-27: Cybersecurity Team — penetration-tester-agent, soc-analyst-agent, threat-intelligence-researcher-agent, incident-responder-agent, security-engineer-agent, application-security-agent, cloud-security-agent, devsecops-supply-chain-agent, detection-engineer-agent, malware-analyst-agent, grc-compliance-agent, ai-security-agent (189 tests) — Erik's named roles as distinct specialists (penetration tester vs red-team planner, SOC analyst vs threat-detection, TI researcher vs IOC register, incident responder vs IR case register, security engineer) plus genuine gaps (AppSec, cloud, DevSecOps/supply-chain, detection engineering, malware static triage, GRC, AI security); defensive/authorized-only, no payloads/scanning/execution; initial training recorded, fleet now 144 agents, 14 teams.
Added 2026-12-27: final army expansion — purple-team-agent, security-architect-agent, bug-bounty-triage-agent, third-party-risk-agent, privacy-engineer-agent, ot-iot-security-agent, cryptography-engineer-agent (Cybersecurity Team, defensive/authorized-only, passive/supplied data, no scanning/exploits/key material); fpna-budgeting-agent (Finance), project-program-manager-agent + logistics-fulfillment-agent (Operations), it-support-helpdesk-agent + ux-researcher-agent (Technology), advertising-paid-media-agent (Revenue, never spends/posts), knowledge-manager-agent (Knowledge) — 224 tests, initial training recorded, fleet now 158 agents, 14 teams, 8 departments.

## Sandbox

Controlled testing for the whole fleet: [`sandbox/`](../sandbox/README.md) — isolated runner, scenario battery (normal/missing/malformed/empty/secret-shaped/department defenses), per-agent behavior reports (how each works/thinks/defends/reacts) in `sandbox/reports/`. Latest run 2026-12-27: 158 agents, 1,476 scenarios, 1,383 pass / 0 fail / 93 not applicable; supervision full cycle 158/158 trained success, 0 lessons; public feed `sandbox/fleet-live.json` regenerated at 158 agents / 14 teams / 8 departments (anti-shrink guard passed).

## Org chart

Fleet categorized by professional staff/department: see [`ORG_CHART.md`](ORG_CHART.md).

## Agent job files (AGENT.md)

Every one of the 106 fleet agents has its own `agents/<name>/AGENT.md` (updated 2026-12-25): its job and specific duties front and center, how it works/thinks, what it must never do, when to hand off, data-source status (live/gated/supplied), learning wiring, and sandbox scenario results — written per agent from its code, README, and SYSTEM_PROMPT.md.
- `agents/zk-concepts-agent/` — learning wired ✅

Added 2026-12-25: Ten-Agent Trading Desk Team — desk-chief-agent (15 tests) , desk-scout-agent (14 tests) , desk-rug-agent (15 tests) , desk-whale-agent (13 tests) , desk-sniper-agent (14 tests) , desk-risk-agent (13 tests) , desk-exit-agent (13 tests) , desk-sentiment-agent (12 tests) , desk-signal-agent (13 tests) , desk-journal-agent (13 tests) — 135 tests, paper-first, Risk veto absolute, Sentiment analysis-only never posts, fresh pump.fun/Solana + DEX, fail-closed rug gate; initial training recorded locally, fleet now 132 agents, 13 teams.
- `agents/desk-chief-agent/` — learning wired ✅
- `agents/desk-scout-agent/` — learning wired ✅
- `agents/desk-rug-agent/` — learning wired ✅
- `agents/desk-whale-agent/` — learning wired ✅
- `agents/desk-sniper-agent/` — learning wired ✅
- `agents/desk-risk-agent/` — learning wired ✅
- `agents/desk-exit-agent/` — learning wired ✅
- `agents/desk-sentiment-agent/` — learning wired ✅
- `agents/desk-signal-agent/` — learning wired ✅
- `agents/desk-journal-agent/` — learning wired ✅

Added 2027-01-02: trader agents trained on maximum real historical data
(walk-forward OOS, costs in, stepped de-risk [[5,0.5],[10,0.25]] approved
by Erik, paper-only, bar win>=60%/expectancy>0/PF>=1.2/>=50 OOS) —
forex-trader-agent (trader-layer extension of forex-agent, SUB-BAR win
59.14%), crypto-trader-agent (extension of crypto-agent, SUB-BAR),
etf-trader-agent (dedicated ETF split from stocks-etf-agent, CLEARS BAR),
commodity-trader-agent (new, SUB-BAR); options-trader-agent trader layer
merged in place (extension, not counted again; underlying clears, chain
verdict at 50 forward closes). Fleet 158 -> 162 agents.
- `agents/forex-trader-agent/` — learning wired ✅
- `agents/crypto-trader-agent/` — learning wired ✅
- `agents/etf-trader-agent/` — learning wired ✅
- `agents/commodity-trader-agent/` — learning wired ✅
