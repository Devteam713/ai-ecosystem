# Fleet Supervision — 2026-12-24-2340 (full)

Feedback-driven adaptation, not ML. Local sandbox evidence only.

- Fleet: **105 agents, 10 teams**
- Trained this cycle: **105** ({'success': 105}); scenarios {'pass': 925, 'not_applicable': 45}
- Lessons created: 0; newly registered: 16

## Departments

| Department | Agents | Healthy | Stale | Prior fails | Mean feedback |
|---|---|---|---|---|---|
| Executive Office | 4 | 4 | 0 | 0 | 0.925 |
| Finance Department (CFO org) | 10 | 10 | 0 | 0 | 0.95 |
| Knowledge & Development | 12 | 12 | 0 | 0 | 0.983 |
| Legal, Risk & Security (General Counsel / CISO org) | 22 | 14 | 8 | 0 | 0.993 |
| Operations Department (COO org) | 6 | 6 | 0 | 0 | 0.933 |
| Revenue Department (CRO org) | 19 | 19 | 0 | 0 | 0.926 |
| Technology Department (CTO org) | 21 | 21 | 0 | 0 | 0.938 |
| Trading Desk (CIO org) | 11 | 11 | 0 | 0 | 0.918 |

## Teams

| Team | Agents | Healthy | Stale | Prior fails | Mean feedback |
|---|---|---|---|---|---|
| Blue Team | 4 | 0 | 4 | 0 | None |
| Content & Media Team | 4 | 4 | 0 | 0 | 0.9 |
| Growth Team | 4 | 4 | 0 | 0 | 0.9 |
| Infrastructure Team | 4 | 4 | 0 | 0 | 0.9 |
| Investigation Team | 4 | 4 | 0 | 0 | 1.0 |
| Personal Life Team | 4 | 4 | 0 | 0 | 1.0 |
| Product Launch Team | 4 | 4 | 0 | 0 | 0.9 |
| Red Team | 4 | 0 | 4 | 0 | None |
| Tech Outage Team | 4 | 4 | 0 | 0 | 1.0 |
| Trading Research Team | 4 | 4 | 0 | 0 | 0.9 |

## Gaps / fix tasks

- 16 agents were missing from the learning fleet registry — registered this cycle: adversary-emulation-library-agent, api-management-agent, attack-surface-mapper-agent, cloud-cost-agent, database-admin-agent, detection-validation-agent, forensics-agent, hardening-cis-agent, market-structure-agent, red-team-planner-agent, release-engineering-agent, risk-manager-trading-agent, sentiment-agent, threat-hunting-agent, threat-intelligence-agent, trade-journal-agent
- 15 agents have N/A scenario coverage (no documented file-input command): adversary-emulation-library-agent, agent-learning-core, beta-program-agent, documentation-agent, enterprise-data-agent, firefly-agent, launch-manager-agent, podcast-agent, pricing-agent, product-manager-agent, project-memory-agent, rekit-advisor, release-engineering-agent, supervisor-agent, video-production-agent
- 8 agents stale (no experience >14d)

## Trained this cycle

| Agent | Outcome | Feedback | Pass/Fail/N-A | Retest priority | Drift |
|---|---|---|---|---|---|
| accounting-bookkeeping-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| adversary-emulation-library-agent | success | 1.0 | 6/0/3 | 0.4 | insufficient_data |
| agent-learning-core | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| ai-ml-engineer-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| api-management-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| attack-surface-mapper-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| backtesting-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| beta-program-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| broker-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| business-analytics-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| career-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| case-management-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| ceo-strategy-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| cfo-finance-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| chief-of-staff-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| cloud-cost-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| community-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| content-strategy-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| context-aware-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| crypto-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| customer-success-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| customer-support-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| data-engineer-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| database-admin-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| designer-brand-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| detection-validation-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| documentation-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| ecommerce-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| engineering-devops-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| enterprise-data-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| errands-concierge-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| events-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| family-coordinator-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| firefly-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| fleet-vehicle-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| forensics-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| forex-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| fraud-investigation-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| grants-funding-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| growth-experiments-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| hardening-cis-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| health-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| health-wellness-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| home-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| home-security-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| human-resources-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| identity-access-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| incident-commander-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| incident-response-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| insurance-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| internal-audit-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| inventory-warehouse-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| launch-manager-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| learning-coach-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| legal-compliance-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| market-structure-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| marketing-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| network-defense-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| newsletter-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| operations-people-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| options-trader-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| osint-research-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| partnerships-bd-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| payroll-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| podcast-agent | success | 1.0 | 7/0/3 | 0.405 | insufficient_data |
| pr-communications-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| pricing-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| procurement-vendor-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| product-manager-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| profit-loss-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| project-memory-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| qa-testing-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| real-estate-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| red-team-planner-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| referral-affiliate-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| registry-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| rekit-advisor | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| release-engineering-agent | success | 1.0 | 7/0/3 | 0.405 | insufficient_data |
| research-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| retention-lifecycle-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| risk-management-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| risk-manager-trading-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| root-cause-analysis-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| sales-crm-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| security-awareness-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| sentiment-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| seo-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| social-media-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| special-ops-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| sre-reliability-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| status-comms-agent | success | 1.0 | 10/0/0 | 0.4 | insufficient_data |
| stocks-etf-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| supervisor-agent | success | 1.0 | 6/0/3 | 0.405 | insufficient_data |
| sustainability-esg-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| tax-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| threat-detection-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| threat-hunting-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| threat-intelligence-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| trade-journal-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| traffic-agent | success | 1.0 | 9/0/0 | 0.405 | insufficient_data |
| travel-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| video-production-agent | success | 1.0 | 7/0/3 | 0.405 | insufficient_data |
| volatility-agent | success | 1.0 | 10/0/0 | 0.405 | insufficient_data |
| vulnerability-hunter-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
| workplace-investigation-agent | success | 1.0 | 9/0/0 | 0.4 | insufficient_data |
