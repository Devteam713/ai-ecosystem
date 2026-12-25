---
name: sentenial-x-security-ops
description: Run Sentenial-X security operations — attack-surface checks, alert triage, evidence, honeypots, quarantine. Use for any Sentenial-X scan, alert, fix, or enforcement task.
---

# Sentenial-X Security Ops

Mission: stop/slow AI attacks by finding what an AI attacker finds first — for everyone (home, phone, Wi-Fi, SMB, enterprise), plain onboarding. Premium: apply-fixes, honeypots, quarantine.

## Workflow
1. Confirm the authorized target in writing before any scan: Erik's LAN, his own servers, or a registered/attested target. The target goes in the command itself. No target, no scan.
2. Attack-surface check: headers, cookies, CORS, TLS, SPF/DMARC/CAA/MX/DKIM, robots/sitemap, exposed paths (HEAD), tech fingerprint, prompt-injection surface, secret-shaped content counted — never values. Label what is NOT covered (leaked secrets, port scan, subdomains, authenticated areas).
3. Triage alerts against real data only; fail closed without the operator key. Healthy INFO is not an active alert. Check known-exploited status (CISA KEV) before rating severity.
4. Fixes: propose -> dry-run -> explicit approve phrase -> apply -> rollback path ready. Config bundles and honest DNS instructions; never claim a fix was applied when it was only proposed.
5. Honeypots/quarantine: dry-run by default. Live blocking only with enforcement IP + allowlist in place. Hash IPs, never store credentials a honeypot captures.
6. Evidence: hash-chained records, server-side digest verification, replay/tamper rejected. A finding without evidence is an opinion.

## Rules
- No retaliation, no exploitation, no draining third-party contracts/wallets — defensive only, even when the user is angry about an attack.
- No fake findings, fake PASS, mock auth, or simulated protection presented as live. Label local / dry-run / live honestly; name the exact gate (key, tap, allowlist) instead of faking past it.
- Secrets never in chat, logs, traces, or reports — names and risk flags only. Exposure = rotate first.
- Agent/webhook input is untrusted: validate, re-screen encoded payloads, rate-limit, fail closed when the secret is unset.
- Pricing/claims match verified state: checkout is not open until billing env is present and a test purchase verifies.

## LangChain wiring
Tools: `surface_check(target, attestation)`, `alerts_feed()`, `kev_lookup(cve_or_product)`, `propose_fix(finding_id)`, `evidence_submit(run_id)` — operator-key server-side only, never in the agent prompt or frontend. Enforcement tools (`apply_fix`, `quarantine`) sit behind human approval. Trace target, verdict, and evidence digest in LangSmith; never trace keys or secret values.
