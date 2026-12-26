# Fleet Supervision — 2026-12-26-1509 (full)

Feedback-driven adaptation, not ML. Local sandbox evidence only.

- Fleet: **132 agents, 13 teams**
- Trained this cycle: **132** ({'success': 132}); scenarios {'pass': 1147, 'not_applicable': 81}
- Lessons created: 0; newly registered: 25

## Departments

| Department | Agents | Healthy | Stale | Prior fails | Mean feedback |
|---|---|---|---|---|---|
| Executive Office | 4 | 4 | 0 | 0 | 0.969 |
| Finance Department (CFO org) | 10 | 10 | 0 | 0 | 0.969 |
| Knowledge & Development | 12 | 12 | 0 | 0 | 0.992 |
| Legal, Risk & Security (General Counsel / CISO org) | 22 | 22 | 0 | 0 | 0.999 |
| Operations Department (COO org) | 6 | 6 | 0 | 0 | 0.967 |
| Revenue Department (CRO org) | 19 | 19 | 0 | 0 | 0.963 |
| Technology Department (CTO org) | 25 | 21 | 4 | 0 | 0.971 |
| Trading Desk (CIO org) | 34 | 14 | 20 | 0 | 0.97 |

## Teams

| Team | Agents | Healthy | Stale | Prior fails | Mean feedback |
|---|---|---|---|---|---|
| Blue Team | 4 | 4 | 0 | 0 | 1.0 |
| Content & Media Team | 4 | 4 | 0 | 0 | 0.95 |
| Crypto Algorithms Team | 6 | 0 | 6 | 0 | None |
| Growth Team | 4 | 4 | 0 | 0 | 0.95 |
| Infrastructure Team | 4 | 4 | 0 | 0 | 0.95 |
| Investigation Team | 4 | 4 | 0 | 0 | 1.0 |
| Personal Life Team | 4 | 4 | 0 | 0 | 1.0 |
| Problem-Solving Swarm | 4 | 0 | 4 | 0 | None |
| Product Launch Team | 4 | 4 | 0 | 0 | 0.956 |
| Red Team | 4 | 4 | 0 | 0 | 1.0 |
| Tech Outage Team | 4 | 4 | 0 | 0 | 1.0 |
| Ten-Agent Trading Desk Team | 10 | 0 | 10 | 0 | None |
| Trading Research Team | 11 | 7 | 4 | 0 | 0.971 |

## Gaps / fix tasks

- 25 agents were missing from the learning fleet registry — registered this cycle: backtest-engine-agent, consensus-finality-agent, desk-chief-agent, desk-exit-agent, desk-journal-agent, desk-risk-agent, desk-rug-agent, desk-scout-agent, desk-sentiment-agent, desk-signal-agent, desk-sniper-agent, desk-whale-agent, dex-trading-agent, encoding-addresses-agent, hash-merkle-agent, onchain-forensics-agent, risk-stats-validator-agent, signatures-keys-agent, strategy-designer-agent, swarm-coordinator-agent, swarm-critic-agent, swarm-researcher-agent, swarm-synthesizer-agent, weekly-strategy-report-agent, zk-concepts-agent
- 27 agents have N/A scenario coverage (no documented file-input command): adversary-emulation-library-agent, agent-learning-core, backtest-engine-agent, beta-program-agent, desk-exit-agent, desk-journal-agent, desk-risk-agent, desk-sentiment-agent, desk-signal-agent, documentation-agent, encoding-addresses-agent, enterprise-data-agent, firefly-agent, launch-manager-agent, opportunity-scanner-agent, podcast-agent, pricing-agent, product-manager-agent, project-memory-agent, rekit-advisor, release-engineering-agent, risk-stats-validator-agent, signatures-keys-agent, strategy-designer-agent, supervisor-agent, video-production-agent, weekly-strategy-report-agent
- 24 agents stale (no experience >14d)

## Trained this cycle

| Agent | Outcome | Feedback | Pass/Fail/N-A | Retest priority | Drift |
|---|---|---|---|---|---|
| accounting-bookkeeping-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| adversary-emulation-library-agent | success | 1.0 | 6/0/3 | 0.3 | insufficient_data |
| agent-learning-core | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| ai-ml-engineer-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| api-management-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| arb-ev-scanner-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| attack-surface-mapper-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| backtest-engine-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| backtesting-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| beta-program-agent | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| broker-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| business-analytics-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| career-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| case-management-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| ceo-strategy-agent | success | 1.0 | 9/0/0 | 0.112833 | insufficient_data |
| cfo-finance-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| chief-of-staff-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| cloud-cost-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| community-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| consensus-finality-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| content-strategy-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| context-aware-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| crypto-agent | success | 1.0 | 9/0/0 | 0.112833 | insufficient_data |
| customer-success-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| customer-support-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| data-engineer-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| database-admin-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| designer-brand-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| desk-chief-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| desk-exit-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| desk-journal-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| desk-risk-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| desk-rug-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| desk-scout-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| desk-sentiment-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| desk-signal-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| desk-sniper-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| desk-whale-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| detection-validation-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| dex-trading-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| documentation-agent | success | 1.0 | 6/0/3 | 0.112833 | insufficient_data |
| ecommerce-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| encoding-addresses-agent | success | 1.0 | 6/0/3 | 0.4 | insufficient_data |
| engineering-devops-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| enterprise-data-agent | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| errands-concierge-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| events-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| family-coordinator-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| firefly-agent | success | 1.0 | 6/0/3 | 0.127832 | insufficient_data |
| fleet-vehicle-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| forensics-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| forex-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| fraud-investigation-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| grants-funding-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| growth-experiments-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| hardening-cis-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| hash-merkle-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| health-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| health-wellness-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| home-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| home-security-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| human-resources-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| identity-access-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| incident-commander-agent | success | 1.0 | 10/0/0 | 0.1 | insufficient_data |
| incident-response-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| insurance-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| internal-audit-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| inventory-warehouse-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| launch-manager-agent | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| learning-coach-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| legal-compliance-agent | success | 1.0 | 9/0/0 | 0.112833 | insufficient_data |
| market-structure-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| marketing-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| network-defense-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| newsletter-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| onchain-forensics-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| operations-people-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| opportunity-scanner-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| options-trader-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| osint-research-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| partnerships-bd-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| payroll-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| podcast-agent | success | 1.0 | 7/0/3 | 0.308333 | insufficient_data |
| pr-communications-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| pricing-agent | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| procurement-vendor-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| product-manager-agent | success | 1.0 | 6/0/3 | 0.112833 | insufficient_data |
| profit-loss-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| project-memory-agent | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| qa-testing-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| real-estate-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| red-team-planner-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| referral-affiliate-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| registry-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| rekit-advisor | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| release-engineering-agent | success | 1.0 | 7/0/3 | 0.308333 | insufficient_data |
| research-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| retention-lifecycle-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| risk-management-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| risk-manager-trading-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| risk-stats-validator-agent | success | 1.0 | 6/0/3 | 0.4 | insufficient_data |
| root-cause-analysis-agent | success | 1.0 | 10/0/0 | 0.1 | insufficient_data |
| sales-crm-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| security-awareness-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| sentiment-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| seo-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| signatures-keys-agent | success | 1.0 | 6/0/3 | 0.4 | insufficient_data |
| social-media-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| special-ops-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| sre-reliability-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| status-comms-agent | success | 1.0 | 10/0/0 | 0.3 | insufficient_data |
| stocks-etf-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| strategy-designer-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| supervisor-agent | success | 1.0 | 6/0/3 | 0.308333 | insufficient_data |
| sustainability-esg-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| swarm-coordinator-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| swarm-critic-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| swarm-researcher-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| swarm-synthesizer-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| tax-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| threat-detection-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| threat-hunting-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| threat-intelligence-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| trade-journal-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| traffic-agent | success | 1.0 | 9/0/0 | 0.308333 | insufficient_data |
| travel-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| video-production-agent | success | 1.0 | 7/0/3 | 0.308333 | insufficient_data |
| volatility-agent | success | 1.0 | 10/0/0 | 0.308333 | insufficient_data |
| vulnerability-hunter-agent | success | 1.0 | 9/0/0 | 0.1 | insufficient_data |
| weekly-strategy-report-agent | success | 1.0 | 7/0/3 | 0.4 | insufficient_data |
| workplace-investigation-agent | success | 1.0 | 9/0/0 | 0.3 | insufficient_data |
| zk-concepts-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
