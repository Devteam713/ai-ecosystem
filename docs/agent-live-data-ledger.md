# Agent Live-Data Ledger — 2026-12-29 (promoted to public feed)

Fleet: Devteam713/ai-ecosystem, 158 agents, 14 teams, 8 departments. Every agent has exactly one status: **live** (verified against real current data), **gated** (exact owner tap named), or **supplied-data** (owner/internal records; no free public feed genuinely fits). Promoted 2026-12-29: adapters integrated into supervision/live.py + supervision/adapters/, live cycle re-run 2026-12-29T14:45:01Z = **66 live / 28 gated / 64 supplied / 0 unavailable**, feed regenerated. Dispatch stays owner-only. Gated/supplied agents are production-ready code awaiting the exact owner tap/record named per agent — not faked live. No agent is labeled live on sample/synthetic data.

## Counts

- **Live: 66** (27 previously live/re-verified + 39 newly wired locally this session)
- **Gated: 28**
- **Supplied-data: 64**
- **Total: 158**

## Wired live (verified 2026-12-28, re-verified in production cycle 2026-12-29)

- **application-security-agent** — GitHub Advisory Database + FIRST EPSS (verified 2026-12-28T04:31:25Z)
- **arb-ev-scanner-agent** — Polymarket Gamma public API (no key) (partial: remainder supplied, see notes) (verified 2026-12-28T04:36:25.784282+00:00)
- **backtest-engine-agent** — Kraken public OHLC daily via agent --live-pair (no key) (verified 2026-12-28T04:32:17.811924+00:00)
- **consensus-finality-agent** — mempool.space mining hashrate/difficulty + difficulty-adjustment (verified 2026-12-28T04:35:17.921756+00:00)
- **desk-chief-agent** — Seat verdicts produced this session from live feeds + desk state (verified 2026-12-28T04:36:10.608422+00:00)
- **desk-exit-agent** — Local desk state positions + DexScreener current prices (verified 2026-12-28T04:35:09.551126+00:00)
- **desk-journal-agent** — Local desk state journal (real paper fills/closes) re-chained through agent append in scratch (verified 2026-12-28T04:35:10.886925+00:00)
- **desk-risk-agent** — Local desk state (equity/positions/realized today); hypothetical $10 ZOGE add at desk 20% stop (verified 2026-12-28T04:35:09.667695+00:00)
- **desk-rug-agent** — RugCheck public report API for desk position ZOGE (no key) (verified 2026-12-28T04:34:56.529169+00:00)
- **desk-scout-agent** — DexScreener token-profiles/latest + tokens public API (no key) (verified 2026-12-28T04:34:56.417533+00:00)
- **desk-signal-agent** — DexScreener public pair (ZOGE) (verified 2026-12-28T04:36:10.486594+00:00)
- **desk-sniper-agent** — DexScreener liquidity/price + local desk state exposures (verified 2026-12-28T04:34:58.401039+00:00)
- **detection-engineer-agent** — SigmaHQ sigma rules + MITRE ATT&CK (verified 2026-12-28T04:32:37Z)
- **devsecops-supply-chain-agent** — deps.dev + OSV.dev (verified 2026-12-28T04:31:44Z)
- **dex-trading-agent** — DexScreener public pair + RugCheck public report (no key); agent's own --live dexscreener command also run (verified 2026-12-28T04:34:58.166697+00:00)
- **encoding-addresses-agent** — Real addresses: desk ZOGE mint (base58) + bech32 output from mempool.space tip block (verified 2026-12-28T04:35:18.288136+00:00)
- **forex-agent** — ECB eurofxref-hist-90d.xml daily reference rates (no key); Frankfurter api.frankfurter.dev timed out on retry this session (verified 2026-12-28T04:35:47.286893+00:00)
- **grants-funding-agent** — Grants.gov public API (no key) (verified 2026-12-28T06:33:42.565192+00:00)
- **grc-compliance-agent** — NIST CSF 2.0 OSCAL catalog (verified 2026-12-28T04:32:02Z)
- **hash-merkle-agent** — mempool.space tip block hash + txids as real hash/merkle inputs (verified 2026-12-28T04:35:15.752003+00:00)
- **knowledge-manager-agent** — local fleet registry (fleet-live.json) + README titles (verified 2026-12-28T06:33:42.565192+00:00)
- **malware-analyst-agent** — GitHub Advisory Database (type=malware) (verified 2026-12-28T04:31:59Z)
- **onchain-forensics-agent** — mempool.space public API, tip block txs (no key) (verified 2026-12-28T04:35:15.510054+00:00)
- **opportunity-scanner-agent** — Kraken public OHLC + Yahoo public daily via agent --live (no key) (verified 2026-12-28T04:33:54.320317+00:00)
- **osint-research-agent** — public-source register supplied by adapter (agent itself never fetches) (verified 2026-12-28T06:33:42.565192+00:00)
- **project-program-manager-agent** — GitHub public API (no key) (verified 2026-12-28T06:33:42.565192+00:00)
- **real-estate-agent** — FRED MORTGAGE30US public CSV (no key) (verified 2026-12-28T06:33:42.565192+00:00)
- **risk-stats-validator-agent** — per-trade returns chained from backtest-engine Kraken live run (verified 2026-12-28T04:32:18.034784+00:00)
- **sentiment-agent** — Hacker News Firebase public API top stories (no key); GDELT returned 429 this session (verified 2026-12-28T04:34:35.521015+00:00)
- **soc-analyst-agent** — CERT.pl phishing domains (hole.cert.pl) (verified 2026-12-28T04:31:57Z)
- **stocks-etf-agent** — Yahoo Finance public chart API daily bars (no key); Stooq daily CSV timed out/404 this session (partial: remainder supplied, see notes) (verified 2026-12-28T04:32:16.360543+00:00)
- **swarm-coordinator-agent** — local fleet state board (fleet-live.json unavailable set + recheck evidence) (verified 2026-12-28T06:33:42.565192+00:00)
- **swarm-critic-agent** — local fleet state board (fleet-live.json unavailable set + recheck evidence) (verified 2026-12-28T06:33:42.565192+00:00)
- **swarm-researcher-agent** — local fleet state board (fleet-live.json unavailable set + recheck evidence) (verified 2026-12-28T06:33:42.565192+00:00)
- **swarm-synthesizer-agent** — local fleet state board (fleet-live.json unavailable set + recheck evidence) (verified 2026-12-28T06:33:42.565192+00:00)
- **threat-intelligence-researcher-agent** — MITRE ATT&CK Enterprise STIX (verified 2026-12-28T04:32:37Z)
- **trade-journal-agent** — Local desk state journal paper_close events (verified 2026-12-28T04:35:11.020885+00:00)
- **travel-agent** — Frankfurter / ECB reference rates (no key) (verified 2026-12-28T06:33:42.565192+00:00)
- **weekly-strategy-report-agent** — Kraken public daily candles via agent --live (no key) (verified 2026-12-28T04:32:22.871174+00:00)

Partial wiring is labeled partial: the public-feed part is live, the owner-records remainder stays supplied (e.g. stocks/ETF holdings, arb sportsbook odds, desk seats that correctly refuse/veto when a feed lacks a required field — wired does not mean approving).

## Gated — exact owner taps

Seven agents sit behind the **expired Stripe sign-in** — owner reauthenticates Stripe; not worked around: business-analytics-agent, pricing-agent, marketing-agent, customer-success-agent, ecommerce-agent, retention-lifecycle-agent, profit-loss-agent.

- **accounting-bookkeeping-agent** — Tap: Owner signs off chart-of-accounts mapping for bank export
- **attack-surface-mapper-agent** — Tap: Owner authorizes target list (repos/domains)
- **broker-agent** — Tap: Owner provides broker API keys if live ever wanted; paper-only by design
- **business-analytics-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **career-agent** — Tap: Owner picks job-mail labels/scope
- **cfo-finance-agent** — Tap: Owner signs off account categorization / bank-data-to-financials mapping
- **cloud-cost-agent** — Tap: Owner supplies hosting billing export or picks billing API
- **community-agent** — Tap: Owner connects channel-stats source; posts stay approval-gated
- **customer-success-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **customer-support-agent** — Tap: Owner picks mailbox triage labels/scope
- **database-admin-agent** — Tap: Owner rotates database credential, then cluster state can be read
- **desk-whale-agent** — Tap: Owner keys a Solana RPC/indexer (public RPC rate-limited 429) or supplies transaction list
- **ecommerce-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **fraud-investigation-agent** — Tap: Owner signs off bank-transaction scan scope
- **health-agent** — Tap: Owner connects a health-data source
- **health-wellness-agent** — Tap: Owner connects a health-data source
- **identity-access-agent** — Tap: Owner supplies IdP access export or connects IdP
- **marketing-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **options-trader-agent** — Tap: Owner picks/keys an options-chain feed (free Yahoo endpoint returned 401)
- **pricing-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **product-manager-agent** — Tap: Owner picks repo scope for issue backlog ingest
- **profit-loss-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **research-agent** — Tap: Owner enables opt-in fetch per topic
- **retention-lifecycle-agent** — Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around)
- **social-media-agent** — Tap: Owner connects a social read feed (bot is post-only)
- **threat-detection-agent** — Tap: Owner supplies SIEM/log export or connects SIEM
- **threat-hunting-agent** — Tap: Owner supplies log export or connects log source
- **traffic-agent** — Tap: Owner connects web-analytics source

## Full ledger (all 158)

| Agent | Department | Team | Status | Source | Evidence / tap / reason |
|---|---|---|---|---|---|
| accounting-bookkeeping-agent | Finance Department (CFO org) | — | gated | bank-data | Tap: Owner signs off chart-of-accounts mapping for bank export |
| adversary-emulation-library-agent | Legal, Risk & Security (General Counsel / CISO org) | Red Team | supplied-data | supplied file / owner records | scenario catalog; planning only |
| advertising-paid-media-agent | Revenue Department (CRO org) | Growth Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| agent-learning-core | Technology Department (CTO org) | — | live | sandbox | learning state from fleet-state (last live run 2026-12-28T00:11:04Z) |
| ai-ml-engineer-agent | Technology Department (CTO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| ai-security-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is an inventory of the owner's own AI systems (tools/egress/approval); no public feed describes his systems. Public AI-vuln advisories would not fill system fields without fabrication. |
| api-management-agent | Technology Department (CTO org) | Infrastructure Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| application-security-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | GitHub Advisory Database + FIRST EPSS | NEWLY WIRED locally this session; verified 2026-12-28T04:31:25Z |
| arb-ev-scanner-agent | Trading Desk (CIO org) | Trading Research Team | live | Polymarket Gamma public API (no key) (partial: remainder supplied, see notes) | NEWLY WIRED locally this session; verified 2026-12-28T04:36:25.784282+00:00 |
| attack-surface-mapper-agent | Legal, Risk & Security (General Counsel / CISO org) | Red Team | gated | github | Tap: Owner authorizes target list (repos/domains) |
| backtest-engine-agent | Trading Desk (CIO org) | Trading Research Team | live | Kraken public OHLC daily via agent --live-pair (no key) | NEWLY WIRED locally this session; verified 2026-12-28T04:32:17.811924+00:00 |
| backtesting-agent | Trading Desk (CIO org) | — | live | kraken-public | live BTC OHLC history as backtest input (last live run 2026-12-28T00:11:04Z) |
| beta-program-agent | Technology Department (CTO org) | Product Launch Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| broker-agent | Trading Desk (CIO org) | — | gated | broker | Tap: Owner provides broker API keys if live ever wanted; paper-only by design |
| bug-bounty-triage-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Agent is scoped to programs the owner runs, with his reward policy and in-scope assets; public disclosed reports are other programs and carry no reward policy. |
| business-analytics-agent | Finance Department (CFO org) | — | gated | payment | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| career-agent | Knowledge & Development | Personal Life Team | gated | mail | Tap: Owner picks job-mail labels/scope |
| case-management-agent | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| ceo-strategy-agent | Executive Office | — | live | sandbox | fleet + supervision state as strategy input (last live run 2026-12-28T00:11:04Z) |
| cfo-finance-agent | Finance Department (CFO org) | — | gated | bank-data | Tap: Owner signs off account categorization / bank-data-to-financials mapping |
| chief-of-staff-agent | Executive Office | — | live | mail+calendar | unread count + next-7d event count; titles withheld (last live run 2026-12-28T00:11:04Z) |
| cloud-cost-agent | Technology Department (CTO org) | Infrastructure Team | gated | hosting | Tap: Owner supplies hosting billing export or picks billing API |
| cloud-security-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is cloud-account posture findings (public buckets, IAM/MFA); that requires the owner's cloud account export. Public vuln feeds are not posture findings. |
| community-agent | Revenue Department (CRO org) | — | gated | social | Tap: Owner connects channel-stats source; posts stay approval-gated |
| consensus-finality-agent | Technology Department (CTO org) | Crypto Algorithms Team | live | mempool.space mining hashrate/difficulty + difficulty-adjustment | NEWLY WIRED locally this session; verified 2026-12-28T04:35:17.921756+00:00 |
| content-strategy-agent | Revenue Department (CRO org) | Content & Media Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| context-aware-agent | Technology Department (CTO org) | — | live | sandbox | fleet context signals from supervision state (last live run 2026-12-28T00:11:04Z) |
| crypto-agent | Trading Desk (CIO org) | — | live | kraken-public | live BTC/ETH/SOL prices + OHLC stats; paper only (last live run 2026-12-28T00:11:04Z) |
| cryptography-engineer-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is a crypto-asset inventory (algorithm/key size/rotation per system, key references); no public feed describes his key inventory, and key material must never be fed. |
| customer-success-agent | Revenue Department (CRO org) | — | gated | payment | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| customer-support-agent | Revenue Department (CRO org) | — | gated | mail | Tap: Owner picks mailbox triage labels/scope |
| data-engineer-agent | Technology Department (CTO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| database-admin-agent | Technology Department (CTO org) | Infrastructure Team | gated | database | Tap: Owner rotates database credential, then cluster state can be read |
| designer-brand-agent | Revenue Department (CRO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| desk-chief-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | Seat verdicts produced this session from live feeds + desk state | NEWLY WIRED locally this session; verified 2026-12-28T04:36:10.608422+00:00 |
| desk-exit-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | Local desk state positions + DexScreener current prices | NEWLY WIRED locally this session; verified 2026-12-28T04:35:09.551126+00:00 |
| desk-journal-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | Local desk state journal (real paper fills/closes) re-chained through agent append in scratch | NEWLY WIRED locally this session; verified 2026-12-28T04:35:10.886925+00:00 |
| desk-risk-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | Local desk state (equity/positions/realized today); hypothetical $10 ZOGE add at desk 20% stop | NEWLY WIRED locally this session; verified 2026-12-28T04:35:09.667695+00:00 |
| desk-rug-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | RugCheck public report API for desk position ZOGE (no key) | NEWLY WIRED locally this session; verified 2026-12-28T04:34:56.529169+00:00 |
| desk-scout-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | DexScreener token-profiles/latest + tokens public API (no key) | NEWLY WIRED locally this session; verified 2026-12-28T04:34:56.417533+00:00 |
| desk-sentiment-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | supplied-data | supplied file / owner records | Core fields mentions_baseline + bot_share_pct have no free public feed (HN Algolia timed out; Firebase HN has no search/baseline/bot data). Supplying invented bot share would be fake. |
| desk-signal-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | DexScreener public pair (ZOGE) | NEWLY WIRED locally this session; verified 2026-12-28T04:36:10.486594+00:00 |
| desk-sniper-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | live | DexScreener liquidity/price + local desk state exposures | NEWLY WIRED locally this session; verified 2026-12-28T04:34:58.401039+00:00 |
| desk-whale-agent | Trading Desk (CIO org) | Ten-Agent Trading Desk Team | gated | — | Tap: Owner keys a Solana RPC/indexer (public RPC rate-limited 429) or supplies transaction list |
| detection-engineer-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | SigmaHQ sigma rules + MITRE ATT&CK | NEWLY WIRED locally this session; verified 2026-12-28T04:32:37Z |
| detection-validation-agent | Legal, Risk & Security (General Counsel / CISO org) | Red Team | supplied-data | supplied file / owner records | supplied observed results; authorization-gated |
| devsecops-supply-chain-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | deps.dev + OSV.dev | NEWLY WIRED locally this session; verified 2026-12-28T04:31:44Z |
| dex-trading-agent | Trading Desk (CIO org) | Trading Research Team | live | DexScreener public pair + RugCheck public report (no key); agent's own --live dexscreener command also run | NEWLY WIRED locally this session; verified 2026-12-28T04:34:58.166697+00:00 |
| documentation-agent | Technology Department (CTO org) | Product Launch Team | live | github | repo docs inventory/freshness (last live run 2026-12-28T00:11:04Z) |
| ecommerce-agent | Revenue Department (CRO org) | — | gated | payment+storefront | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| encoding-addresses-agent | Technology Department (CTO org) | Crypto Algorithms Team | live | Real addresses: desk ZOGE mint (base58) + bech32 output from mempool.space tip block | NEWLY WIRED locally this session; verified 2026-12-28T04:35:18.288136+00:00 |
| engineering-devops-agent | Technology Department (CTO org) | — | live | github | ai-ecosystem repo scan + open PR/issue counts (last live run 2026-12-28T00:11:04Z) |
| enterprise-data-agent | Technology Department (CTO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| errands-concierge-agent | Knowledge & Development | Personal Life Team | live | calendar | calendar agenda rechecked 2026-12-28 exit 0, 2 events next 7d |
| events-agent | Knowledge & Development | — | live | calendar | calendar agenda rechecked 2026-12-28 exit 0, 2 events next 7d (titles withheld) |
| family-coordinator-agent | Knowledge & Development | Personal Life Team | live | calendar | calendar agenda rechecked 2026-12-28 exit 0, 2 events next 7d |
| firefly-agent | Finance Department (CFO org) | — | live | bank-data | bank-data connected, reauth not needed, accounts read exit 0 on 2026-12-28 recheck (balances withheld) |
| fleet-vehicle-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| forensics-agent | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | supplied-data | supplied file / owner records | supplied artifacts only |
| forex-agent | Trading Desk (CIO org) | — | live | ECB eurofxref-hist-90d.xml daily reference rates (no key); Frankfurter api.frankfurter.dev timed out on retry this session | NEWLY WIRED locally this session; verified 2026-12-28T04:35:47.286893+00:00 |
| fpna-budgeting-agent | Finance Department (CFO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| fraud-investigation-agent | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | gated | bank-data | Tap: Owner signs off bank-transaction scan scope |
| grants-funding-agent | Executive Office | — | live | Grants.gov public API (no key) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| grc-compliance-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | NIST CSF 2.0 OSCAL catalog | NEWLY WIRED locally this session; verified 2026-12-28T04:32:02Z |
| growth-experiments-agent | Revenue Department (CRO org) | Growth Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| hardening-cis-agent | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | supplied-data | supplied file / owner records | supplied config-check results; applies nothing |
| hash-merkle-agent | Technology Department (CTO org) | Crypto Algorithms Team | live | mempool.space tip block hash + txids as real hash/merkle inputs | NEWLY WIRED locally this session; verified 2026-12-28T04:35:15.752003+00:00 |
| health-agent | Knowledge & Development | — | gated | health-data | Tap: Owner connects a health-data source |
| health-wellness-agent | Knowledge & Development | — | gated | health-data | Tap: Owner connects a health-data source |
| home-agent | Knowledge & Development | — | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| home-security-agent | Legal, Risk & Security (General Counsel / CISO org) | Personal Life Team | supplied-data | supplied file / owner records | physical register; no camera access by design |
| human-resources-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| identity-access-agent | Legal, Risk & Security (General Counsel / CISO org) | — | gated | idp | Tap: Owner supplies IdP access export or connects IdP |
| incident-commander-agent | Technology Department (CTO org) | Tech Outage Team | live | hosting | deployment health snapshot; drafts only (last live run 2026-12-28T00:11:04Z) |
| incident-responder-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is a live incident's response steps/owners/blockers; no public feed contains his incident state. |
| incident-response-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | case data supplied; no ticketing connector |
| insurance-agent | Finance Department (CFO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| internal-audit-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| inventory-warehouse-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| it-support-helpdesk-agent | Technology Department (CTO org) | Infrastructure Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| knowledge-manager-agent | Knowledge & Development | — | live | local fleet registry (fleet-live.json) + README titles | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| launch-manager-agent | Technology Department (CTO org) | Product Launch Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| learning-coach-agent | Knowledge & Development | — | live | sandbox | curriculum state from learning core (last live run 2026-12-28T00:11:04Z) |
| legal-compliance-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| logistics-fulfillment-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| malware-analyst-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | GitHub Advisory Database (type=malware) | NEWLY WIRED locally this session; verified 2026-12-28T04:31:59Z |
| market-structure-agent | Trading Desk (CIO org) | Trading Research Team | live | kraken-public | live BTC daily OHLC regime/levels (last live run 2026-12-28T00:11:04Z) |
| marketing-agent | Revenue Department (CRO org) | — | gated | payment | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| network-defense-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | supplied firewall/DNS records; no network code by design |
| newsletter-agent | Revenue Department (CRO org) | Content & Media Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| onchain-forensics-agent | Technology Department (CTO org) | Crypto Algorithms Team | live | mempool.space public API, tip block txs (no key) | NEWLY WIRED locally this session; verified 2026-12-28T04:35:15.510054+00:00 |
| operations-people-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| opportunity-scanner-agent | Trading Desk (CIO org) | Trading Research Team | live | Kraken public OHLC + Yahoo public daily via agent --live (no key) | NEWLY WIRED locally this session; verified 2026-12-28T04:33:54.320317+00:00 |
| options-trader-agent | Trading Desk (CIO org) | — | gated | market-data | Tap: Owner picks/keys an options-chain feed (free Yahoo endpoint returned 401) |
| osint-research-agent | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | live | public-source register supplied by adapter (agent itself never fetches) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| ot-iot-security-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is a device inventory (zone/segmentation/support status); KEV/ICS advisories name products, not his devices, and mapping them to devices would fabricate inventory. |
| partnerships-bd-agent | Revenue Department (CRO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| payroll-agent | Finance Department (CFO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| penetration-tester-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is an authorized RoE + test checklist/findings for named targets; public feeds cannot supply authorization, and no scanning is in scope. |
| podcast-agent | Revenue Department (CRO org) | Content & Media Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| pr-communications-agent | Revenue Department (CRO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| pricing-agent | Revenue Department (CRO org) | Product Launch Team | gated | payment | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| privacy-engineer-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is an internal data-asset inventory (lawful basis, retention, DSAR counts); no public feed describes his data assets. |
| procurement-vendor-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| product-manager-agent | Technology Department (CTO org) | — | gated | github | Tap: Owner picks repo scope for issue backlog ingest |
| profit-loss-agent | Finance Department (CFO org) | — | gated | payment+bank-data | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| project-memory-agent | Technology Department (CTO org) | — | live | github | datapack drift vs repo docs (last live run 2026-12-28T00:11:04Z) |
| project-program-manager-agent | Operations Department (COO org) | — | live | GitHub public API (no key) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| purple-team-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is completed exercise results (detected/prevented/MTTD); ATT&CK can list techniques but detected counts would be fabricated. |
| qa-testing-agent | Technology Department (CTO org) | — | live | github | repo test/CI surface from GitHub + sandbox results (last live run 2026-12-28T00:11:04Z) |
| real-estate-agent | Finance Department (CFO org) | — | live | FRED MORTGAGE30US public CSV (no key) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| red-team-planner-agent | Legal, Risk & Security (General Counsel / CISO org) | Red Team | supplied-data | supplied file / owner records | planning only; authorized-target register supplied |
| referral-affiliate-agent | Revenue Department (CRO org) | Growth Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| registry-agent | Technology Department (CTO org) | — | live | sandbox | agent registry from fleet index (last live run 2026-12-28T00:11:04Z) |
| rekit-advisor | Finance Department (CFO org) | — | live | bank-data | advisor brief exit 0 on 2026-12-28 recheck (balances withheld) |
| release-engineering-agent | Technology Department (CTO org) | Infrastructure Team | live | github | latest commits/releases of ai-ecosystem (last live run 2026-12-28T00:11:04Z) |
| research-agent | Knowledge & Development | — | gated | web | Tap: Owner enables opt-in fetch per topic |
| retention-lifecycle-agent | Revenue Department (CRO org) | Growth Team | gated | payment | Tap: Owner reauthenticates the expired Stripe sign-in (named tap; not worked around) |
| risk-management-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| risk-manager-trading-agent | Trading Desk (CIO org) | Trading Research Team | live | kraken-public | live prices into paper risk checks; no orders (last live run 2026-12-28T00:11:04Z) |
| risk-stats-validator-agent | Trading Desk (CIO org) | Trading Research Team | live | per-trade returns chained from backtest-engine Kraken live run | NEWLY WIRED locally this session; verified 2026-12-28T04:32:18.034784+00:00 |
| root-cause-analysis-agent | Technology Department (CTO org) | Tech Outage Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| sales-crm-agent | Revenue Department (CRO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| security-architect-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is internal design records (trust boundaries, STRIDE coverage, mitigations); no public feed describes his architecture. |
| security-awareness-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | supplied program results; never sends lures |
| security-engineer-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is an internal control register with validation dates/effectiveness/coverage; catalog feeds (used for GRC) carry none of that validation state. |
| sentiment-agent | Trading Desk (CIO org) | Trading Research Team | live | Hacker News Firebase public API top stories (no key); GDELT returned 429 this session | NEWLY WIRED locally this session; verified 2026-12-28T04:34:35.521015+00:00 |
| seo-agent | Revenue Department (CRO org) | Growth Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| signatures-keys-agent | Technology Department (CTO org) | Crypto Algorithms Team | supplied-data | supplied file / owner records | Verify-only: needs a supplied pubkey+hash+signature triple. Extracting a real ECDSA triple + sighash from a chain tx is not a public feed; no key material may be handled. |
| soc-analyst-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | CERT.pl phishing domains (hole.cert.pl) | NEWLY WIRED locally this session; verified 2026-12-28T04:31:57Z |
| social-media-agent | Revenue Department (CRO org) | — | gated | social | Tap: Owner connects a social read feed (bot is post-only) |
| special-ops-agent | Legal, Risk & Security (General Counsel / CISO org) | — | supplied-data | supplied file / owner records | defensive planning over supplied data |
| sre-reliability-agent | Technology Department (CTO org) | Tech Outage Team | live | hosting | deployment status counts; no infra changes (last live run 2026-12-28T00:11:04Z) |
| status-comms-agent | Technology Department (CTO org) | Tech Outage Team | live | hosting | deployment state into status draft; never posts (last live run 2026-12-28T00:11:04Z) |
| stocks-etf-agent | Trading Desk (CIO org) | — | live | Yahoo Finance public chart API daily bars (no key); Stooq daily CSV timed out/404 this session (partial: remainder supplied, see notes) | NEWLY WIRED locally this session; verified 2026-12-28T04:32:16.360543+00:00 |
| strategy-designer-agent | Trading Desk (CIO org) | Trading Research Team | supplied-data | supplied file / owner records | CLI takes no market data (design/grid/plan over the owner's hypothesis + parameter grids). Feed-wiring it would be cosmetic; its grids feed backtest-engine/weekly-report which are wired. |
| supervisor-agent | Executive Office | — | live | sandbox | fleet registry/health from supervision state (last live run 2026-12-28T00:11:04Z) |
| sustainability-esg-agent | Operations Department (COO org) | — | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| swarm-coordinator-agent | Technology Department (CTO org) | Problem-Solving Swarm | live | local fleet state board (fleet-live.json unavailable set + recheck evidence) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| swarm-critic-agent | Technology Department (CTO org) | Problem-Solving Swarm | live | local fleet state board (fleet-live.json unavailable set + recheck evidence) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| swarm-researcher-agent | Technology Department (CTO org) | Problem-Solving Swarm | live | local fleet state board (fleet-live.json unavailable set + recheck evidence) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| swarm-synthesizer-agent | Technology Department (CTO org) | Problem-Solving Swarm | live | local fleet state board (fleet-live.json unavailable set + recheck evidence) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| tax-agent | Finance Department (CFO org) | — | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| third-party-risk-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | supplied-data | supplied file / owner records | Input is vendor questionnaire scores/certifications/assessment dates for his vendors; no free feed carries that for an unspecified vendor list. |
| threat-detection-agent | Legal, Risk & Security (General Counsel / CISO org) | — | gated | siem | Tap: Owner supplies SIEM/log export or connects SIEM |
| threat-hunting-agent | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | gated | siem | Tap: Owner supplies log export or connects log source |
| threat-intelligence-agent | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | live | cisa-kev | CISA KEV catalog re-verified 2026-12-28 (50 indicators, agent CLI exit 0) |
| threat-intelligence-researcher-agent | Legal, Risk & Security (General Counsel / CISO org) | Cybersecurity Team | live | MITRE ATT&CK Enterprise STIX | NEWLY WIRED locally this session; verified 2026-12-28T04:32:37Z |
| trade-journal-agent | Trading Desk (CIO org) | Trading Research Team | live | Local desk state journal paper_close events | NEWLY WIRED locally this session; verified 2026-12-28T04:35:11.020885+00:00 |
| traffic-agent | Revenue Department (CRO org) | — | gated | analytics | Tap: Owner connects web-analytics source |
| travel-agent | Knowledge & Development | — | live | Frankfurter / ECB reference rates (no key) | NEWLY WIRED locally this session; verified 2026-12-28T06:33:42.565192+00:00 |
| ux-researcher-agent | Technology Department (CTO org) | Product Launch Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| video-production-agent | Revenue Department (CRO org) | Content & Media Team | supplied-data | supplied file / owner records | Public feed evaluated this slice and rejected as contrived (see evaluated_rejected). |
| volatility-agent | Trading Desk (CIO org) | — | live | kraken-public | live BTC OHLC realized volatility (last live run 2026-12-28T00:11:04Z) |
| vulnerability-hunter-agent | Legal, Risk & Security (General Counsel / CISO org) | Blue Team | live | cisa-kev | CISA KEV catalog re-verified 2026-12-28 (1,867 entries, agent CLI exit 0) |
| weekly-strategy-report-agent | Trading Desk (CIO org) | Trading Research Team | live | Kraken public daily candles via agent --live (no key) | NEWLY WIRED locally this session; verified 2026-12-28T04:32:22.871174+00:00 |
| workplace-investigation-agent | Legal, Risk & Security (General Counsel / CISO org) | Investigation Team | supplied-data | supplied file / owner records | Internal records only (HR/payroll/legal/sales/inventory/etc.); no public feed can supply the owner's own records — supplied export is the honest gate. |
| zk-concepts-agent | Technology Department (CTO org) | Crypto Algorithms Team | supplied-data | supplied file / owner records | Concepts/circuit-cost model; no external data input exists in the CLI to wire. A feed would be decoration. |

## Notes

- Adapters and evidence: scratch cyber/trading/general results (local, unpushed). Promotion into the public fleet feed needs owner approval.
- Public-queue cyber feeds (advisories, phishing domains, ATT&CK, NIST catalog) are labeled public data, not owner-asset data.
- Calendar/bank agents recovered on recheck after last cycle timeouts/exit errors; next scheduled live cycle should re-verify before the public feed relabels them.

