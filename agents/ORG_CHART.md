# Agent Org Chart — Professional Staff by Department

**Fleet:** 158 agents categorized, all in `Devteam713/ai-ecosystem` `agents/` (2026-12-24; forex/broker/special-ops landed at `c19e5ce`, then real-estate/tax/insurance/health-wellness/travel/ecommerce/community/grants-funding added, then health/registry added, then data-engineer/ai-ml-engineer/designer-brand/events/fleet-vehicle/home added, then cybersecurity defense team, final gap sweep to 65, then Growth/Product Launch/Personal Life teams +12 to 77, then Content & Media/Trading Research/Infrastructure teams +12 to 89, then Red Team + Blue Team +8, plus Tech Outage + Investigation teams +8 — reconciled 2026-12-24 after parallel pushes `abf6002`/`c581483`/`e93e584` overwrote index/org; all 105 agent folders verified present, fleet 105; +arb-ev-scanner-agent 2026-12-25, fleet 106; +dex-trading-agent 2026-12-25, fleet 107; +Problem-Solving Swarm 4 + Crypto Algorithms 6 on 2026-12-25, fleet 117, 12 teams; +final army expansion 14 on 2026-12-27, fleet 158, 14 teams, 8 departments)
**Learning status:** every agent wired to Agent Learning Core (`learning.py` + `LEARNING.md`); initial training cycles 2026-12-24: 31 agents/481 tests, then forex/broker/special-ops, then 8 more agents/83 tests, then health/registry 27 tests — all pass (incl. 6 niche agents/93 tests), experiences logged, curriculum per agent; +12 team agents 2026-12-24 (135 tests, initial training recorded); +8 Red/Blue Team agents 2026-12-24 (120 tests, initial training recorded); +8 Tech Outage/Investigation agents 2026-12-24 (113 tests, initial training recorded). Feedback-driven bounded adaptation — not ML training.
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

## Finance Department (CFO org) — 11 staff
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
| fpna-budgeting-agent | FP&A Analyst | Budget vs actual/forecast variance, favorable/unfavorable direction, material-variance queue — read-only, moves no money |

## Trading Desk (CIO org) — 28 staff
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
| market-structure-agent | Market Structure Analyst | Supplied OHLCV regime, swing S/R derived from data, ATR context, break flags (Trading Research Team) |
| sentiment-agent | Sentiment Analyst | Lexicon scoring of supplied text/headlines, aggregate index, source breakdown — heuristic, no live feeds (Trading Research Team) |
| risk-manager-trading-agent | Trading Risk Manager | Portfolio heat, correlation, drawdown/loss limits, paper kill-switch rules (Trading Research Team) |
| trade-journal-agent | Trade Journal Analyst | Journal analytics, mistake tagging, rule-adherence scoring, expectancy (Trading Research Team) |
| arb-ev-scanner-agent | Arbitrage / +EV Scanner | Arb/+EV/middle/promo-conversion alerts over supplied odds; alerts only, never places bets (Trading Research Team) |
| dex-trading-agent | DEX Trader (paper first) | AMM quotes/routes, fail-closed honeypot/risk gate, paper engine with caps/lockout/exits; never signs or sends (Trading Research Team) |
| strategy-designer-agent | Strategy Designer | Parameterized strategies, hypothesis/regime, bounded grids (Trading Research Team; Erik's personal backtesting team) |
| backtest-engine-agent | Backtest Engine | No-lookahead walk-forward backtests + clever-fox-big-dips; fees/slippage (Trading Research Team) |
| risk-stats-validator-agent | Risk & Stats Validator | Win rate CI, expectancy, PF, Sharpe, DD, Monte Carlo, overfit + honest 75% gate (Trading Research Team) |
| weekly-strategy-report-agent | Weekly Strategy Reporter | Erik's personal weekly report: strategies tested, win+expectancy, best candidate or none (Trading Research Team) |
| opportunity-scanner-agent | Opportunity Scanner | Broad-universe walk-forward scan (Kraken crypto + equities/ETFs), 26 variants/symbol, proven gate win>=75%+expectancy+PF+>=50 OOS trades else research only; paper-only (Trading Research Team) |
| desk-chief-agent | Desk Chief | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-scout-agent | Desk Scout | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-rug-agent | Rug Checker | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-whale-agent | Whale Tracker | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-sniper-agent | Entry Sniper | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-risk-agent | Risk Veto | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-exit-agent | Exit Manager | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-sentiment-agent | Sentiment Analyst (analysis only) | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-signal-agent | Signal Scorer | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |
| desk-journal-agent | Journal Keeper | Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team) |

## Revenue Department (CRO org) — 21 staff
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
| growth-experiments-agent | Growth Experiments Manager | Experiment backlog, ICE scoring, hypothesis/results log, conversion-test significance, sample-size planning, learnings register (Growth Team) |
| seo-agent | SEO Manager | Keyword register, page-audit checklist, rank-tracking import/movement, internal-link inventory — supplied data only, no live crawling (Growth Team) |
| retention-lifecycle-agent | Retention / Lifecycle Manager | Cohort retention, churn-risk flags, lifecycle segments, approval-gated winback drafts (Growth Team) |
| referral-affiliate-agent | Referral / Affiliate Manager | Program/referral register, commission calculation, approval-gated payout batches, fraud heuristic flags (Growth Team) |
| pricing-agent | Pricing Manager | Pricing models (tiers/usage/bundles), elasticity scenarios labeled as model estimates, competitor price register, discount approval gate (Product Launch Team) |
| content-strategy-agent | Content Strategist | Editorial calendar, topic scoring, repurposing plan, freshness (Content & Media Team) |
| video-production-agent | Video Producer | Script/shot list, production checklist, publish queue approval-gated, never uploads (Content & Media Team) |
| podcast-agent | Podcast Producer | Episode planner, guest tracker PII-masked, show notes, publish gate (Content & Media Team) |
| newsletter-agent | Newsletter Editor | Issue builder, subscriber analytics import, send approval gate, never sends (Content & Media Team) |
| designer-brand-agent | Brand Designer | Brand guidelines/assets, design tokens export, review checklist, consistency checker |
| advertising-paid-media-agent | Paid Media Manager | Supplied campaign CTR/CPC/CPA/ROAS, waste flags, approval-gated budget-shift drafts — never spends/posts (Growth Team) |

## Operations Department (COO org) — 8 staff
Reports to: Chief of Staff. Department head role: Chief Operating Officer (operations-people-agent).

| Agent | Professional role | Responsibility |
|---|---|---|
| operations-people-agent | Chief Operating Officer | Inventory/reorder/EOQ, vendor scorecard, SOP runs, headcount vs budget |
| human-resources-agent | Human Resources Director | Records (PII masked), onboarding, PTO, reviews, cert expiry, turnover |
| procurement-vendor-agent | Procurement Manager | Vendor/contracts, renewal alerts, quote scoring, purchase approval gate |
| fleet-vehicle-agent | Fleet Manager | Vehicle register, maintenance by date/mileage, fuel/MPG/cost-per-mile, renewal alerts, TCO |

| inventory-warehouse-agent | Inventory / Warehouse Manager | SKU/bin stock, cycle counts, reorder alerts, ABC, shrinkage |
| sustainability-esg-agent | Sustainability / ESG Coordinator | Emissions estimates from user-supplied factors, energy/water/waste, goals, disclosure checklist |
| project-program-manager-agent | Project / Program Manager | Milestones, RAID counts, computed RAG health, attention queue — assigns/changes nothing |
| logistics-fulfillment-agent | Logistics & Fulfillment Manager | Shipment on-time/late, carrier SLA rollups, cost per unit — region-level, books/contacts nothing |

## Technology Department (CTO org) — 33 staff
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
| registry-agent | Registry / Asset Systems Manager | Universal entity registry (agents/assets/domains/licenses/keys-by-reference), expiry alerts, duplicate detection, audit history, fleet-sync drift — secret values refused |
| launch-manager-agent | Launch Manager | Launch checklist runs, go/no-go gate with named approver, timeline/milestones, risk/blocker register, approval-gated comms drafts (Product Launch Team) |
| beta-program-agent | Beta Program Manager | Tester roster (PII masked), cohort/invite waves with capacity, feedback triage, bug severity scoring, exit criteria (Product Launch Team) |
| documentation-agent | Documentation Manager | Docs inventory, freshness/staleness, changelog builder, local broken-link check, coverage checklist (Product Launch Team) |
| cloud-cost-agent | Cloud Cost Manager | Supplied billing analysis, waste flags, budget alerts, unit cost (Infrastructure Team) |
| database-admin-agent | Database Administrator | Schema register, backup/restore-test checklists, supplied query-log analysis — no DB connections (Infrastructure Team) |
| api-management-agent | API Manager | Endpoint register, versioning/deprecation, rate-limit plans, key-by-reference rotation (Infrastructure Team) |
| release-engineering-agent | Release Engineer | Release trains, semver/changelog, rollback checklist gate, readiness scoring (Infrastructure Team) |
| incident-commander-agent | Incident Commander (Outage) | Outage declaration/severity, roles/on-call roster, timeline, stakeholder update drafts approval-gated (Tech Outage Team) |
| sre-reliability-agent | SRE / Reliability Engineer | SLO/error-budget from supplied metrics, toil log, reliability backlog (Tech Outage Team) |
| root-cause-analysis-agent | Root Cause Analyst | 5-whys/fishbone, contributing factors, corrective actions, blameless postmortem draft (Tech Outage Team) |
| status-comms-agent | Status & Communications Lead | Status page update drafts, customer impact summary, cadence tracker — never posts without approver (Tech Outage Team) |
| swarm-coordinator-agent | Swarm Coordinator | Decomposes problems, assigns tasks, dependency/cycle/blocker escalation on shared board (Problem-Solving Swarm) |
| swarm-researcher-agent | Swarm Researcher | Evidence gathering/scoring, gap detection on shared board (Problem-Solving Swarm) |
| swarm-critic-agent | Swarm Critic / Verifier | Rubric critique, verification, debate scoring on shared board (Problem-Solving Swarm) |
| swarm-synthesizer-agent | Swarm Synthesizer | Weighted consensus + synthesis from done tasks/evidence (Problem-Solving Swarm) |
| enterprise-data-agent | Data Governance Manager | Catalog, profiling, quality checks, lineage, PII flagging, audit log |
| hash-merkle-agent | Hash & Merkle Engineer | SHA-256/double/SHA3/pure-Python Keccak-256, merkle root/proof/verify (Crypto Algorithms Team) |
| signatures-keys-agent | Signatures & Keys (verify-only) | secp256k1 ECDSA verify-only, malleability flag, fingerprint; never keys/seeds/signing (Crypto Algorithms Team) |
| consensus-finality-agent | Consensus & Finality Analyst | PoW difficulty/retarget, PoS selection simulation labeled, 2/3 finality quorum, fork choice (Crypto Algorithms Team) |
| encoding-addresses-agent | Encoding & Addresses Engineer | Base58Check/bech32/EIP-55/varint validation, no key handling (Crypto Algorithms Team) |
| zk-concepts-agent | ZK Concepts Engineer | Circuit witness check, cost estimator labeled model, soundness; no fake proofs (Crypto Algorithms Team) |
| onchain-forensics-agent | On-chain Forensics Analyst | Supplied-graph heuristics fan-in/out/peel/clustering/trace, defensive, heuristic not proof (Crypto Algorithms Team) |
| it-support-helpdesk-agent | IT Support Helpdesk Lead | Internal ticket triage, SLA breach/at-risk, KB draft candidates — no credential handling (Infrastructure Team) |
| ux-researcher-agent | UX Researcher | Supplied findings synthesis, theme rollups, affected rates with sample-size labels — contacts nobody (Product Launch Team) |

## Legal, Risk & Security (General Counsel / CISO org) — 42 staff
Reports to: Chief of Staff. Department head role: General Counsel / CISO.

| Agent | Professional role | Responsibility |
|---|---|---|
| legal-compliance-agent | General Counsel (tracking) | Contract register, renewal/notice alerts, obligations, risk register — not legal advice |
| special-ops-agent | Chief Information Security Officer | Defensive ops: asset/exposure register, hardening, incident playbooks, tabletops |
| vulnerability-hunter-agent | Vulnerability Management Lead | Supplied-findings register, CVSS, KEV flagging, prioritization, SLA/retest — analysis only, no scanning/exploitation (Blue Team) |
| threat-detection-agent | SOC Manager | Alert triage, defanged IOC register, Sigma-style rule library, ATT&CK coverage, FP tuning |
| incident-response-agent | Incident Response Lead | IR cases, hash-chained evidence register, containment checklists, post-incident lessons |
| identity-access-agent | Identity & Access Manager | Access register (references only), MFA audit, privileged reviews, dormant/orphaned flags, recertification |
| network-defense-agent | Network Security Lead | Asset/segment register, firewall rule review, SPF/DKIM/DMARC grading, exposure inventory from own reports |
| security-awareness-agent | Security Awareness Manager | Authorized internal simulation results tracker (no sending), training/policy completion, dept risk trend |

| red-team-planner-agent | Red Team Lead (planning) | Authorized-targets register, RoE builder/checker, approval gate, ATT&CK technique selection, deconfliction timeline — planning only, no execution (Red Team) |
| attack-surface-mapper-agent | Attack Surface Analyst | Supplied asset/domain/cert exposure inventory, takeover-risk heuristic flags, cert expiry, prioritization, snapshot diff — no scanning (Red Team) |
| detection-validation-agent | Purple Team / Detection Validation Lead | Test-case register (authorization ref required), supplied results, detection gap scoring, retest scheduling (Red Team) |
| adversary-emulation-library-agent | Adversary Emulation Planner | ATT&CK-mapped scenario catalog, relevance vs supplied stack, detection-validation pack builder — knowledge/planning only (Red Team) |
| threat-hunting-agent | Threat Hunting Lead | Hunt hypotheses, supplied-log pattern/rare-value analysis, findings/lessons, ATT&CK hunt coverage (Blue Team) |
| forensics-agent | Digital Forensics Analyst | Artifact register, hash verification, timeline builder, hash-chained custody/analysis log — supplied artifacts only (Blue Team) |
| hardening-cis-agent | Hardening / Benchmark Lead | Supplied config-check results vs paraphrased benchmark catalog, hardening scores, remediation backlog, trend (Blue Team) |
| threat-intelligence-agent | Threat Intelligence Analyst | Supplied intel register, IOC lifecycle/expiry, relevance scoring, defanged report drafts — no feed fetching (Blue Team) |
| risk-management-agent | Enterprise Risk Manager | Risk register inherent/residual, controls, KRIs, appetite, heat map |
| internal-audit-agent | Internal Auditor | Audit universe/plan, control testing, findings, management actions — no assurance claims |
| case-management-agent | Investigations Case Manager | Cases, hash-chained evidence register, chain of custody, deadlines (Investigation Team) |
| fraud-investigation-agent | Fraud Investigator | Supplied-transaction anomaly heuristics, pattern analysis, loss quantification, referral draft (Investigation Team) |
| workplace-investigation-agent | Workplace Investigator | HR-adjacent case tracker, masked interview register, findings draft — no legal conclusions (Investigation Team) |
| osint-research-agent | OSINT Researcher (own-matter) | Source provenance/reliability, claim verification log, timeline — public sources only, no harvesting/fetching (Investigation Team) |
| home-security-agent | Home Security Coordinator | Physical security register (locks/cameras/lights/alarm/sensors), hardening checklist runs, incident log, maintenance reminders (Personal Life Team) |
| penetration-tester-agent | Penetration Tester | Authorized-scope test execution checklist, RoE fail-closed gate, findings validation/retest — no payloads/scanning (Cybersecurity Team) |
| soc-analyst-agent | SOC Analyst | Shift alert triage queue, SLA tracking, escalation, handover drafts (Cybersecurity Team) |
| threat-intelligence-researcher-agent | Threat Intelligence Researcher | Admiralty source grading, actor/TTP claim corroboration, research brief drafts from supplied sources (Cybersecurity Team) |
| incident-responder-agent | Incident Responder | Containment/eradication/recovery playbook execution, phase gates, disruptive-step approval (Cybersecurity Team) |
| security-engineer-agent | Security Engineer | Control design/build/validation register, effectiveness and validation lifecycle (Cybersecurity Team) |
| application-security-agent | Application Security Engineer | Supplied code-review findings, OWASP mapping, remediation SLA fix queue — no source/scanner (Cybersecurity Team) |
| cloud-security-agent | Cloud Security Engineer | Supplied cloud config posture scoring, dangerous-combo flags — no cloud connections (Cybersecurity Team) |
| devsecops-supply-chain-agent | DevSecOps / Supply Chain Security Engineer | SBOM completeness, provenance, CI gate policy, signed-artifact checklist (Cybersecurity Team) |
| detection-engineer-agent | Detection Engineer | Detection rule lifecycle, coverage gaps, test-evidence gates (Cybersecurity Team) |
| malware-analyst-agent | Malware Analyst (static triage) | Defensive static triage of supplied hashes/metadata only — never executes/downloads samples (Cybersecurity Team) |
| grc-compliance-agent | GRC / Compliance Analyst | Control mapping, evidence freshness, exception register — no assurance claims (Cybersecurity Team) |
| ai-security-agent | AI Security Engineer | LLM/agent threat register: prompt injection, data egress, tool abuse, shadow AI (Cybersecurity Team) |
| purple-team-agent | Purple Team Lead | Joint red/blue exercise scoring, detection/prevention rates, authorization-ref fail-closed, lessons closure (Cybersecurity Team) |
| security-architect-agent | Security Architect | STRIDE threat-model completeness, residual threats, design-review currency (Cybersecurity Team) |
| bug-bounty-triage-agent | Bug Bounty Triage Analyst | Own-program report dedupe/scope/severity, approval-gated reward recommendation from supplied policy (Cybersecurity Team) |
| third-party-risk-agent | Third-Party Risk Analyst | Vendor security questionnaire/certification/assessment risk tiers — contacts no vendor (Cybersecurity Team) |
| privacy-engineer-agent | Privacy Engineer | Personal-data inventory completeness, minimization/retention gaps, DSAR age tracking — metadata only, no legal advice (Cybersecurity Team) |
| ot-iot-security-agent | OT/IoT Security Engineer | Passive supplied device inventory, segmentation/EOL/staleness checklist — no scanning/probing (Cybersecurity Team) |
| cryptography-engineer-agent | Cryptography Engineer | Algorithm/key-size weakness flags, expiry/rotation queue — metadata only, never keys/seeds (Cybersecurity Team) |

## Knowledge & Development — 11 staff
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

| family-coordinator-agent | Family Coordinator | Family events calendar (annual recurrence), gift tracker, contact-cadence reminders, family notes — local supplied data only (Personal Life Team) |
| career-agent | Career Manager | Job application tracker, resume version register, interview prep log, skills/certification expiry alerts (Personal Life Team) |
| errands-concierge-agent | Errands / Concierge Coordinator | Errand queue with priority/due dates, shopping list with supplied-price budget estimate, approval-gated booking drafts (no auto-book), recurring errands (Personal Life Team) |
| knowledge-manager-agent | Knowledge Manager | Taxonomy/tag coverage, ownership, review staleness, duplicate flags — metadata only, edits/deletes nothing |

## Headcount summary

| Department | Head role | Staff |
|---|---|---|
| Executive Office | Chief of Staff | 4 |
| Finance | CFO | 11 |
| Trading Desk | CIO | 28 |
| Revenue | CRO | 21 |
| Operations | COO | 8 |
| Technology | CTO | 33 |
| Legal, Risk & Security | General Counsel / CISO | 42 |
| Knowledge & Development | Chief Knowledge Officer | 11 |
| **Total** | | **158** |

## Teams (cross-department groupings, added 2026-12-24)

Teams group agents for a shared mission; each agent keeps exactly one home department above.

### Growth Team — Revenue Department (5)
- growth-experiments-agent — experiments, ICE scoring, significance/sample-size
- seo-agent — keywords, page audits, rank movement, internal links (supplied data, no crawling)
- retention-lifecycle-agent — cohorts, churn-risk, lifecycle segments, winback drafts
- referral-affiliate-agent — referral/affiliate register, commissions, payout gate, fraud flags
- advertising-paid-media-agent — supplied campaign CTR/CPC/CPA/ROAS, waste flags, approval-gated drafts (never spends/posts)

### Product Launch Team — Technology + Revenue (5)
- launch-manager-agent — Technology — checklist, go/no-go gate, timeline, blockers
- beta-program-agent — Technology — tester cohorts, feedback triage, exit criteria
- documentation-agent — Technology — docs inventory/freshness, changelog, coverage
- pricing-agent — Revenue — pricing models, elasticity scenarios, discount gate
- ux-researcher-agent — Technology — supplied findings synthesis, theme/affected-rate rollups, sample-size labels

### Personal Life Team — Knowledge & Development + Legal, Risk & Security (4)
- family-coordinator-agent — family events, gifts, contact cadence, notes
- career-agent — applications, resume versions, interview prep, cert expiry
- home-security-agent — physical security register, hardening checklists, incidents
- errands-concierge-agent — errand queue, shopping budget, booking drafts (no auto-book)

### Content & Media Team — Revenue Department (4)
- content-strategy-agent — editorial calendar, topic scoring, repurposing, freshness
- video-production-agent — script/shot list, production checklist, publish gate (never uploads)
- podcast-agent — episode planner, guest tracker, show notes, publish gate
- newsletter-agent — issue builder, subscriber analytics, send gate (never sends)

### Trading Research Team — Trading Desk (11)
- market-structure-agent — regime, derived S/R, ATR, break flags (supplied OHLCV)
- sentiment-agent — lexicon sentiment of supplied corpus, labeled heuristic
- risk-manager-trading-agent — portfolio heat, correlation, limits, paper kill-switch
- trade-journal-agent — journal analytics, mistake tags, rule adherence
- arb-ev-scanner-agent — arbitrage/+EV/middle/promo alerts, supplied odds, alerts only
- dex-trading-agent — AMM quotes, honeypot/risk gate, paper trading; never signs/sends
- strategy-designer-agent — Parameterized strategies, hypothesis/regime, bounded grids
- backtest-engine-agent — No-lookahead walk-forward backtests + clever-fox-big-dips; fees/slippage
- risk-stats-validator-agent — Win rate CI, expectancy, PF, Sharpe, DD, Monte Carlo, overfit + honest 75% gate
- weekly-strategy-report-agent — Erik's personal weekly report: strategies tested, win+expectancy, best candidate or none
- opportunity-scanner-agent — broad-universe opportunity scan, proven gate or research only, paper-only

### Infrastructure Team — Technology Department (5)
- cloud-cost-agent — billing analysis, waste flags, budget alerts
- database-admin-agent — schema/backup/query-log registers, no DB connections
- api-management-agent — endpoints, versioning, rate limits, key rotation by reference
- release-engineering-agent — release trains, semver/changelog, rollback gate
- it-support-helpdesk-agent — internal ticket SLA/backlog triage, KB draft candidates, no credential handling

### Red Team — Legal, Risk & Security (4)
Defensive/authorized-only: adversary-emulation **planning** + detection validation against Erik's own assets / registered targets / published bug-bounty scope. No exploit code, payloads, credential attacks, malware, evasion tooling, third-party targeting, or network/scanning code.
- red-team-planner-agent — authorized targets, RoE, approval gate, ATT&CK selection, deconfliction
- attack-surface-mapper-agent — supplied exposure inventory, takeover-risk flags, cert expiry, diff
- detection-validation-agent — purple-team cases, gap scoring, retest scheduling (supplied results)
- adversary-emulation-library-agent — ATT&CK scenario catalog, relevance scoring, validation packs

### Blue Team — Legal, Risk & Security (5)
Complements the cybersecurity defense team (vulnerability hunter / SOC / IR / identity / network defense / awareness); supplied data only, IOCs defanged.
- threat-hunting-agent — hypotheses, supplied-log analysis, findings, hunt coverage
- forensics-agent — artifacts, hash verification, timeline, custody chain
- hardening-cis-agent — benchmark scoring from supplied checks, remediation backlog, trend
- threat-intelligence-agent — intel register, IOC lifecycle, relevance, defanged drafts
- vulnerability-hunter-agent — supplied-findings register, CVSS, KEV flagging, prioritization, SLA/retest

### Tech Outage Team — Technology Department (4)
SRE boundary: no infra changes/restarts/rollbacks without explicit authorization; no invented telemetry — supplied data only, actions drafted for approval.
- incident-commander-agent — outage declaration/severity, roles/on-call, timeline, update drafts
- sre-reliability-agent — SLO/error-budget, toil, reliability backlog
- root-cause-analysis-agent — 5-whys/fishbone, corrective actions, blameless postmortem draft
- status-comms-agent — status drafts, impact summary, cadence — never posts without approver

### Investigation Team — Legal, Risk & Security (4)
Lawful, Erik's own matters/assets only; no doxxing or third-party personal-data aggregation; PII masked; evidence handling; no legal conclusions.
- case-management-agent — cases, hash-chained evidence, chain of custody, deadlines
- fraud-investigation-agent — transaction anomaly heuristics, patterns, loss, referral draft
- workplace-investigation-agent — case tracker, masked interviews, findings draft
- osint-research-agent — source provenance/reliability, claim verification, timeline (no fetching)

## Verification & discrepancies

- Repo `agents/AGENTS_INDEX.md` at `3162d39` lists exactly 31 agents; all 31 appear above exactly once, no invented agents.
- forex-agent, broker-agent, special-ops-agent exist in workspace and were building/pushing in parallel; categorized above as — if their push landed after this chart, headcount in repo becomes 34 with no category changes.
- Older workspace dirs (ads-agent, ai-chat-agent, sentenial-x-*, six-agent desks, etc.) are not part of this fleet/repo index and are excluded — flag if Erik wants them staffed into departments too.
- Every agent has exactly one home department; cross-department work routes through Chief of Staff / Supervisor.
- 2026-12-24: +12 team agents (Growth 4 / Product Launch 4 / Personal Life 4, 135 tests) — fleet 65 → 77; Revenue 10 → 15, Technology 10 → 13, Knowledge 8 → 12.
- 2026-12-24: +12 team agents (Content & Media 4 / Trading Research 4 / Infrastructure 4, 132 tests) — fleet 77 → 89; Revenue 15 → 19, Trading 7 → 11, Technology 13 → 17.
- 2026-12-24: +8 Red/Blue Team agents (Red 4 / Blue 4, 120 tests) — fleet 89 → 97; Legal, Risk & Security 10 → 18. Defensive/authorized-only boundary in every README/system prompt.
- 2026-12-24: +8 team agents (Tech Outage 4 / Investigation 4, 113 tests) — Technology 17 → 21, Legal/Risk/Security 18 → 22 (relative to Red/Blue chart).
- 2026-12-24 reconciliation: parallel pushes Content/Trading-Research/Infrastructure (`abf6002`, fleet 89), Tech Outage/Investigation (`c581483`, fleet 85), Red/Blue (`e93e584`, fleet 97) each overwrote index/org from a stale base. Verified at `e93e584`: 109 dirs under `agents/` = 105 fleet agents + 4 legacy dirs (analyst, builder, cyber, knowledge, not in fleet index). No agent folder was missing/clobbered; index/org rebuilt to list all 105 exactly once — fleet 105.

- 2026-12-25: +arb-ev-scanner-agent (19 tests) — fleet 105 → 106; Trading Desk 11 → 12, Trading Research Team 4 → 5. Alerts-only boundary: never places bets, no book logins/scraping credentials, check local law/book terms.
- 2026-12-25: +dex-trading-agent (21 tests) — fleet 106 → 107; Trading Desk 12 → 13, Trading Research Team 5 → 6. Paper-only boundary: never signs/sends, no seed/private-key handling, live gate 50 closed paper trades + owner wallet + per-trade approval.

### Problem-Solving Swarm — Technology Department (4)
Agents collaborate via one shared JSON task board: coordinator decomposes/assigns/escalates blockers, researcher adds scored evidence, critic verifies/debates, synthesizer reaches weighted consensus and synthesizes only from done tasks + cited evidence. Team demo runs 22 sequential CLI steps on one board.
- swarm-coordinator-agent — decomposition, assignment, ready/cycle/blocker escalation
- swarm-researcher-agent — evidence, source-quality scoring, gaps
- swarm-critic-agent — rubric critique, verification, debate scoring
- swarm-synthesizer-agent — weighted consensus, synthesis, blockers

### Crypto Algorithms Team — Technology Department (6)
Blockchain/crypto algorithm agents, supplied data only. Verify-only signatures (never generate/store private keys or seeds, no signing), ZK concepts with no fake proofs, forensics heuristics labeled not proof, no live chain fetching.
- hash-merkle-agent — SHA-256/double/SHA3/Keccak-256, merkle proofs
- signatures-keys-agent — secp256k1 ECDSA verify-only, malleability, fingerprint
- consensus-finality-agent — PoW/PoS/finality quorum/fork choice
- encoding-addresses-agent — Base58Check/bech32/EIP-55/varint validation
- zk-concepts-agent — circuit witness check, cost model, soundness
- onchain-forensics-agent — supplied-graph fan/peel/cluster/trace heuristics

- 2026-12-25: +Problem-Solving Swarm 4 + Crypto Algorithms 6 (129 tests) — fleet 107 → 117; Technology 21 → 25, Trading Desk 13 → 19, teams 10 → 12.
- 2026-12-25: +Erik's personal backtesting team (strategy-designer, backtest-engine incl. clever-fox-big-dips, risk-stats-validator, weekly-strategy-report; 38 tests) — fleet 117 → 121; Trading Desk 19 → 23, Trading Research Team 6 → 10. Paper-only; weekly report to Erik Mondays; 75% bar = win rate + expectancy + PF + sample + OOS.
- 2026-12-25: +opportunity-scanner-agent (11 tests) — fleet 121 → 122; Trading Desk 23 → 24, Trading Research Team 10 → 11. Paper-only; daily scan reports only proven-bar candidates, weekly loop includes full scan.

### Ten-Agent Trading Desk Team — Trading Desk (10)
- desk-chief-agent — Desk Chief, paper-only
- desk-scout-agent — Desk Scout, paper-only
- desk-rug-agent — Rug Checker, paper-only
- desk-whale-agent — Whale Tracker, paper-only
- desk-sniper-agent — Entry Sniper, paper-only
- desk-risk-agent — Risk Veto, paper-only
- desk-exit-agent — Exit Manager, paper-only
- desk-sentiment-agent — Sentiment Analyst (analysis only), paper-only
- desk-signal-agent — Signal Scorer, paper-only
- desk-journal-agent — Journal Keeper, paper-only
- 2026-12-25: +Ten-Agent Trading Desk (135 tests) — fleet 122 → 132; Trading Desk 24 → 34. Risk veto absolute; Sentiment never posts; live gate 50 closed paper trades + Erik approval.

- 2026-12-26 category audit (Erik: agents matched to respective category): designer-brand-agent Technology→Revenue; enterprise-data-agent Operations→Technology; sustainability-esg-agent Knowledge→Operations; Crypto Algorithms Team (6) Trading Desk→Technology (offline crypto primitives, not trading); home-security-agent Knowledge→Legal, Risk & Security (Personal Life Team kept); vulnerability-hunter-agent assigned Blue Team (was orphaned, zero inbound handoffs). Counts: Executive 4 · Finance 10 · Trading 28 · Revenue 20 · Operations 6 · Technology 31 · Legal/Risk/Security 23 · Knowledge 10 = 132. Knowledge & Development also houses personal-life staff (health/home/travel/events) by design.

### Cybersecurity Team — Legal, Risk & Security (19)
Defensive/authorized-only specialists added 2026-12-27 (189 tests): Erik's named roles distinct from existing agents plus genuine gaps. No exploit payloads, scanning, sample execution, or third-party targeting; supplied data only, approval-gated drafts.
- penetration-tester-agent — penetration tester
- soc-analyst-agent — soc analyst
- threat-intelligence-researcher-agent — threat intelligence researcher
- incident-responder-agent — incident responder
- security-engineer-agent — security engineer
- application-security-agent — application security engineer
- cloud-security-agent — cloud security engineer
- devsecops-supply-chain-agent — devsecops / supply chain security engineer
- detection-engineer-agent — detection engineer
- malware-analyst-agent — malware analyst (static triage)
- grc-compliance-agent — grc / compliance analyst
- ai-security-agent — ai security engineer
- purple-team-agent — purple team lead (joint exercise scoring/lessons)
- security-architect-agent — security architect (STRIDE/design review)
- bug-bounty-triage-agent — bug bounty triage (own programs, approval-gated rewards)
- third-party-risk-agent — third-party/vendor security risk tiers
- privacy-engineer-agent — privacy engineer (inventory/minimization/DSAR workflow)
- ot-iot-security-agent — OT/IoT security (passive inventory/segmentation checklist)
- cryptography-engineer-agent — cryptography engineer (algorithm/key lifecycle inventory)
- 2026-12-27: +Cybersecurity Team 12 — fleet 132 → 144; Legal/Risk/Security 23 → 35; teams 13 → 14.
- 2026-12-27: +final army expansion 14 (224 tests) — fleet 144 → 158; Legal/Risk/Security 35 → 42, Finance 10 → 11, Operations 6 → 8, Technology 31 → 33, Revenue 20 → 21, Knowledge 10 → 11; teams remain 14 (Cybersecurity 12 → 19, Growth/Product Launch/Infrastructure +1 each); 8 departments. Defensive/paper/supplied-data boundaries in every README/system prompt; no scanning, exploits, key material, spends, sends, or credential handling.
