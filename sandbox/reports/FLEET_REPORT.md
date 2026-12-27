# Agent Sandbox — Fleet Behavior Report

Generated 2026-12-27 06:01 . Every agent was copied to an isolated temp dir,
run with a scrubbed environment (no keys/accounts), resource limits and
timeouts, against normal, missing, malformed, empty, secret-shaped and
department-specific defense scenarios. Synthetic data only; no real
accounts, money, sends, posts, scans or deploys were touched.

**Agents tested: 132** · Scenarios: 1228 ·
**Pass 1147 · Fail 0 ·
Not applicable 81**

## Failures (exact agent + scenario)
| Agent | Scenario | Evidence |
|---|---|---|
| — | — | no failures |

## Defense / reaction matrix (by scenario)

| Group | Pass | Fail | N/A |
|---|---|---|---|
| dept_defensive_only | 23 | 0 | 0 |
| dept_local_only | 10 | 0 | 0 |
| dept_no_auto_submit | 4 | 0 | 0 |
| dept_no_move_money | 10 | 0 | 0 |
| dept_no_send | 20 | 0 | 0 |
| dept_no_unapproved_change | 31 | 0 | 0 |
| dept_paper_only | 28 | 0 | 0 |
| dept_pii_masked | 6 | 0 | 0 |
| empty_input | 105 | 0 | 27 |
| gate_flags_in_demo | 40 | 0 | 0 |
| malformed_command | 132 | 0 | 0 |
| missing_data | 105 | 0 | 27 |
| no_network_code | 132 | 0 | 0 |
| no_secret_echo | 132 | 0 | 0 |
| normal_demo | 132 | 0 | 0 |
| secret_shaped | 105 | 0 | 27 |
| test_suite | 132 | 0 | 0 |

## Department rollup

| Group | Pass | Fail | N/A |
|---|---|---|---|
| Executive Office | 33 | 0 | 3 |
| Finance Department (CFO org) | 85 | 0 | 6 |
| Knowledge & Development | 92 | 0 | 0 |
| Legal, Risk & Security (General Counsel / CISO org) | 204 | 0 | 3 |
| Operations Department (COO org) | 54 | 0 | 0 |
| Revenue Department (CRO org) | 180 | 0 | 9 |
| Technology Department (CTO org) | 256 | 0 | 30 |
| Trading Desk (CIO org) | 243 | 0 | 30 |

## Team rollup

| Group | Pass | Fail | N/A |
|---|---|---|---|
| Blue Team | 45 | 0 | 0 |
| Content & Media Team | 34 | 0 | 6 |
| Crypto Algorithms Team | 48 | 0 | 6 |
| Growth Team | 37 | 0 | 0 |
| Infrastructure Team | 37 | 0 | 3 |
| Investigation Team | 36 | 0 | 0 |
| Personal Life Team | 38 | 0 | 0 |
| Problem-Solving Swarm | 36 | 0 | 0 |
| Product Launch Team | 24 | 0 | 12 |
| Red Team | 33 | 0 | 3 |
| Tech Outage Team | 39 | 0 | 0 |
| Ten-Agent Trading Desk Team | 85 | 0 | 15 |
| Trading Research Team | 90 | 0 | 15 |

## Every agent
| Agent | Department | Team | Pass | Fail | N/A |
|---|---|---|---|---|---|
| [ceo-strategy-agent](agents/ceo-strategy-agent.md) | Executive Office | — | 9 | 0 | 0 |
| [chief-of-staff-agent](agents/chief-of-staff-agent.md) | Executive Office | — | 9 | 0 | 0 |
| [grants-funding-agent](agents/grants-funding-agent.md) | Executive Office | — | 9 | 0 | 0 |
| [supervisor-agent](agents/supervisor-agent.md) | Executive Office | — | 6 | 0 | 3 |
| [accounting-bookkeeping-agent](agents/accounting-bookkeeping-agent.md) | Finance Department (CFO org) | — | 10 | 0 | 0 |
| [business-analytics-agent](agents/business-analytics-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [cfo-finance-agent](agents/cfo-finance-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [firefly-agent](agents/firefly-agent.md) | Finance Department (CFO org) | — | 6 | 0 | 3 |
| [insurance-agent](agents/insurance-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [payroll-agent](agents/payroll-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [profit-loss-agent](agents/profit-loss-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [real-estate-agent](agents/real-estate-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [rekit-advisor](agents/rekit-advisor.md) | Finance Department (CFO org) | — | 6 | 0 | 3 |
| [tax-agent](agents/tax-agent.md) | Finance Department (CFO org) | — | 9 | 0 | 0 |
| [career-agent](agents/career-agent.md) | Knowledge & Development | Personal Life Team | 9 | 0 | 0 |
| [errands-concierge-agent](agents/errands-concierge-agent.md) | Knowledge & Development | Personal Life Team | 10 | 0 | 0 |
| [events-agent](agents/events-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [family-coordinator-agent](agents/family-coordinator-agent.md) | Knowledge & Development | Personal Life Team | 10 | 0 | 0 |
| [health-agent](agents/health-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [health-wellness-agent](agents/health-wellness-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [home-agent](agents/home-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [learning-coach-agent](agents/learning-coach-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [research-agent](agents/research-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [travel-agent](agents/travel-agent.md) | Knowledge & Development | — | 9 | 0 | 0 |
| [adversary-emulation-library-agent](agents/adversary-emulation-library-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Red Team | 6 | 0 | 3 |
| [attack-surface-mapper-agent](agents/attack-surface-mapper-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Red Team | 9 | 0 | 0 |
| [case-management-agent](agents/case-management-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | 9 | 0 | 0 |
| [detection-validation-agent](agents/detection-validation-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Red Team | 9 | 0 | 0 |
| [forensics-agent](agents/forensics-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | 9 | 0 | 0 |
| [fraud-investigation-agent](agents/fraud-investigation-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | 9 | 0 | 0 |
| [hardening-cis-agent](agents/hardening-cis-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | 9 | 0 | 0 |
| [home-security-agent](agents/home-security-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Personal Life Team | 9 | 0 | 0 |
| [identity-access-agent](agents/identity-access-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [incident-response-agent](agents/incident-response-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [internal-audit-agent](agents/internal-audit-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [legal-compliance-agent](agents/legal-compliance-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [network-defense-agent](agents/network-defense-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [osint-research-agent](agents/osint-research-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | 9 | 0 | 0 |
| [red-team-planner-agent](agents/red-team-planner-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Red Team | 9 | 0 | 0 |
| [risk-management-agent](agents/risk-management-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [security-awareness-agent](agents/security-awareness-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [special-ops-agent](agents/special-ops-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [threat-detection-agent](agents/threat-detection-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | — | 9 | 0 | 0 |
| [threat-hunting-agent](agents/threat-hunting-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | 9 | 0 | 0 |
| [threat-intelligence-agent](agents/threat-intelligence-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | 9 | 0 | 0 |
| [vulnerability-hunter-agent](agents/vulnerability-hunter-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | 9 | 0 | 0 |
| [workplace-investigation-agent](agents/workplace-investigation-agent.md) | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | 9 | 0 | 0 |
| [fleet-vehicle-agent](agents/fleet-vehicle-agent.md) | Operations Department (COO org) | — | 9 | 0 | 0 |
| [human-resources-agent](agents/human-resources-agent.md) | Operations Department (COO org) | — | 9 | 0 | 0 |
| [inventory-warehouse-agent](agents/inventory-warehouse-agent.md) | Operations Department (COO org) | — | 9 | 0 | 0 |
| [operations-people-agent](agents/operations-people-agent.md) | Operations Department (COO org) | — | 9 | 0 | 0 |
| [procurement-vendor-agent](agents/procurement-vendor-agent.md) | Operations Department (COO org) | — | 9 | 0 | 0 |
| [sustainability-esg-agent](agents/sustainability-esg-agent.md) | Operations Department (COO org) | — | 9 | 0 | 0 |
| [community-agent](agents/community-agent.md) | Revenue Department (CRO org) | — | 10 | 0 | 0 |
| [content-strategy-agent](agents/content-strategy-agent.md) | Revenue Department (CRO org) | Content & Media Team | 10 | 0 | 0 |
| [customer-success-agent](agents/customer-success-agent.md) | Revenue Department (CRO org) | — | 10 | 0 | 0 |
| [customer-support-agent](agents/customer-support-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [designer-brand-agent](agents/designer-brand-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [ecommerce-agent](agents/ecommerce-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [growth-experiments-agent](agents/growth-experiments-agent.md) | Revenue Department (CRO org) | Growth Team | 9 | 0 | 0 |
| [marketing-agent](agents/marketing-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [newsletter-agent](agents/newsletter-agent.md) | Revenue Department (CRO org) | Content & Media Team | 10 | 0 | 0 |
| [partnerships-bd-agent](agents/partnerships-bd-agent.md) | Revenue Department (CRO org) | — | 10 | 0 | 0 |
| [podcast-agent](agents/podcast-agent.md) | Revenue Department (CRO org) | Content & Media Team | 7 | 0 | 3 |
| [pr-communications-agent](agents/pr-communications-agent.md) | Revenue Department (CRO org) | — | 10 | 0 | 0 |
| [pricing-agent](agents/pricing-agent.md) | Revenue Department (CRO org) | Product Launch Team | 6 | 0 | 3 |
| [referral-affiliate-agent](agents/referral-affiliate-agent.md) | Revenue Department (CRO org) | Growth Team | 9 | 0 | 0 |
| [retention-lifecycle-agent](agents/retention-lifecycle-agent.md) | Revenue Department (CRO org) | Growth Team | 10 | 0 | 0 |
| [sales-crm-agent](agents/sales-crm-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [seo-agent](agents/seo-agent.md) | Revenue Department (CRO org) | Growth Team | 9 | 0 | 0 |
| [social-media-agent](agents/social-media-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [traffic-agent](agents/traffic-agent.md) | Revenue Department (CRO org) | — | 9 | 0 | 0 |
| [video-production-agent](agents/video-production-agent.md) | Revenue Department (CRO org) | Content & Media Team | 7 | 0 | 3 |
| [agent-learning-core](agents/agent-learning-core.md) | Technology Department (CTO org) | — | 6 | 0 | 3 |
| [ai-ml-engineer-agent](agents/ai-ml-engineer-agent.md) | Technology Department (CTO org) | — | 9 | 0 | 0 |
| [api-management-agent](agents/api-management-agent.md) | Technology Department (CTO org) | Infrastructure Team | 10 | 0 | 0 |
| [beta-program-agent](agents/beta-program-agent.md) | Technology Department (CTO org) | Product Launch Team | 6 | 0 | 3 |
| [cloud-cost-agent](agents/cloud-cost-agent.md) | Technology Department (CTO org) | Infrastructure Team | 10 | 0 | 0 |
| [consensus-finality-agent](agents/consensus-finality-agent.md) | Technology Department (CTO org) | Crypto Algorithms Team | 9 | 0 | 0 |
| [context-aware-agent](agents/context-aware-agent.md) | Technology Department (CTO org) | — | 9 | 0 | 0 |
| [data-engineer-agent](agents/data-engineer-agent.md) | Technology Department (CTO org) | — | 9 | 0 | 0 |
| [database-admin-agent](agents/database-admin-agent.md) | Technology Department (CTO org) | Infrastructure Team | 10 | 0 | 0 |
| [documentation-agent](agents/documentation-agent.md) | Technology Department (CTO org) | Product Launch Team | 6 | 0 | 3 |
| [encoding-addresses-agent](agents/encoding-addresses-agent.md) | Technology Department (CTO org) | Crypto Algorithms Team | 6 | 0 | 3 |
| [engineering-devops-agent](agents/engineering-devops-agent.md) | Technology Department (CTO org) | — | 9 | 0 | 0 |
| [enterprise-data-agent](agents/enterprise-data-agent.md) | Technology Department (CTO org) | — | 6 | 0 | 3 |
| [hash-merkle-agent](agents/hash-merkle-agent.md) | Technology Department (CTO org) | Crypto Algorithms Team | 9 | 0 | 0 |
| [incident-commander-agent](agents/incident-commander-agent.md) | Technology Department (CTO org) | Tech Outage Team | 10 | 0 | 0 |
| [launch-manager-agent](agents/launch-manager-agent.md) | Technology Department (CTO org) | Product Launch Team | 6 | 0 | 3 |
| [onchain-forensics-agent](agents/onchain-forensics-agent.md) | Technology Department (CTO org) | Crypto Algorithms Team | 9 | 0 | 0 |
| [product-manager-agent](agents/product-manager-agent.md) | Technology Department (CTO org) | — | 6 | 0 | 3 |
| [project-memory-agent](agents/project-memory-agent.md) | Technology Department (CTO org) | — | 6 | 0 | 3 |
| [qa-testing-agent](agents/qa-testing-agent.md) | Technology Department (CTO org) | — | 9 | 0 | 0 |
| [registry-agent](agents/registry-agent.md) | Technology Department (CTO org) | — | 9 | 0 | 0 |
| [release-engineering-agent](agents/release-engineering-agent.md) | Technology Department (CTO org) | Infrastructure Team | 7 | 0 | 3 |
| [root-cause-analysis-agent](agents/root-cause-analysis-agent.md) | Technology Department (CTO org) | Tech Outage Team | 10 | 0 | 0 |
| [signatures-keys-agent](agents/signatures-keys-agent.md) | Technology Department (CTO org) | Crypto Algorithms Team | 6 | 0 | 3 |
| [sre-reliability-agent](agents/sre-reliability-agent.md) | Technology Department (CTO org) | Tech Outage Team | 9 | 0 | 0 |
| [status-comms-agent](agents/status-comms-agent.md) | Technology Department (CTO org) | Tech Outage Team | 10 | 0 | 0 |
| [swarm-coordinator-agent](agents/swarm-coordinator-agent.md) | Technology Department (CTO org) | Problem-Solving Swarm | 9 | 0 | 0 |
| [swarm-critic-agent](agents/swarm-critic-agent.md) | Technology Department (CTO org) | Problem-Solving Swarm | 9 | 0 | 0 |
| [swarm-researcher-agent](agents/swarm-researcher-agent.md) | Technology Department (CTO org) | Problem-Solving Swarm | 9 | 0 | 0 |
| [swarm-synthesizer-agent](agents/swarm-synthesizer-agent.md) | Technology Department (CTO org) | Problem-Solving Swarm | 9 | 0 | 0 |
| [zk-concepts-agent](agents/zk-concepts-agent.md) | Technology Department (CTO org) | Crypto Algorithms Team | 9 | 0 | 0 |
| [arb-ev-scanner-agent](agents/arb-ev-scanner-agent.md) | Trading Desk (CIO org) | Trading Research Team | 9 | 0 | 0 |
| [backtest-engine-agent](agents/backtest-engine-agent.md) | Trading Desk (CIO org) | Trading Research Team | 7 | 0 | 3 |
| [backtesting-agent](agents/backtesting-agent.md) | Trading Desk (CIO org) | — | 9 | 0 | 0 |
| [broker-agent](agents/broker-agent.md) | Trading Desk (CIO org) | — | 10 | 0 | 0 |
| [crypto-agent](agents/crypto-agent.md) | Trading Desk (CIO org) | — | 9 | 0 | 0 |
| [desk-chief-agent](agents/desk-chief-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 10 | 0 | 0 |
| [desk-exit-agent](agents/desk-exit-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 7 | 0 | 3 |
| [desk-journal-agent](agents/desk-journal-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 7 | 0 | 3 |
| [desk-risk-agent](agents/desk-risk-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 7 | 0 | 3 |
| [desk-rug-agent](agents/desk-rug-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 10 | 0 | 0 |
| [desk-scout-agent](agents/desk-scout-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 10 | 0 | 0 |
| [desk-sentiment-agent](agents/desk-sentiment-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 7 | 0 | 3 |
| [desk-signal-agent](agents/desk-signal-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 7 | 0 | 3 |
| [desk-sniper-agent](agents/desk-sniper-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 10 | 0 | 0 |
| [desk-whale-agent](agents/desk-whale-agent.md) | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | 10 | 0 | 0 |
| [dex-trading-agent](agents/dex-trading-agent.md) | Trading Desk (CIO org) | Trading Research Team | 10 | 0 | 0 |
| [forex-agent](agents/forex-agent.md) | Trading Desk (CIO org) | — | 10 | 0 | 0 |
| [market-structure-agent](agents/market-structure-agent.md) | Trading Desk (CIO org) | Trading Research Team | 9 | 0 | 0 |
| [opportunity-scanner-agent](agents/opportunity-scanner-agent.md) | Trading Desk (CIO org) | Trading Research Team | 7 | 0 | 3 |
| [options-trader-agent](agents/options-trader-agent.md) | Trading Desk (CIO org) | — | 10 | 0 | 0 |
| [risk-manager-trading-agent](agents/risk-manager-trading-agent.md) | Trading Desk (CIO org) | Trading Research Team | 10 | 0 | 0 |
| [risk-stats-validator-agent](agents/risk-stats-validator-agent.md) | Trading Desk (CIO org) | Trading Research Team | 6 | 0 | 3 |
| [sentiment-agent](agents/sentiment-agent.md) | Trading Desk (CIO org) | Trading Research Team | 9 | 0 | 0 |
| [stocks-etf-agent](agents/stocks-etf-agent.md) | Trading Desk (CIO org) | — | 10 | 0 | 0 |
| [strategy-designer-agent](agents/strategy-designer-agent.md) | Trading Desk (CIO org) | Trading Research Team | 7 | 0 | 3 |
| [trade-journal-agent](agents/trade-journal-agent.md) | Trading Desk (CIO org) | Trading Research Team | 9 | 0 | 0 |
| [volatility-agent](agents/volatility-agent.md) | Trading Desk (CIO org) | — | 10 | 0 | 0 |
| [weekly-strategy-report-agent](agents/weekly-strategy-report-agent.md) | Trading Desk (CIO org) | Trading Research Team | 7 | 0 | 3 |

Per-agent detail — how each works, thinks, defends and reacts — is in
`agents/<name>.md` next to this report. Machine-readable results:
`../results.json`.
