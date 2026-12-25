---
name: public-repo-audit
description: Audit a public (or about-to-be-public) GitHub repo for secrets, personal data, honest claims, and professionalism. Use before flipping visibility and periodically after.
---

# Public Repo Audit

## Checklist
1. Secrets: full tree + history spot-check — secret-shaped strings, .env files (only .env.example placeholders), keys/tokens/credential URIs/JWTs. Pattern hits in detector code/fixtures are not secrets; verify context. Never read/print secret values.
2. Personal data: phone, email, balances, addresses, family names, SSID/IP, local paths (`/home/...`), account posture in feeds/blockers, pricing/gate specifics in seeds. Generalize public blockers; private detail stays local.
3. Claims honesty: counts match folders/index exactly; synthetic labeled; live/gated/supplied labels accurate; no inflated capability, no passing CI badge while CI red.
4. Offensive surface: exploit/wormgpt naming or code; defensive boundaries visible in README/SECURITY.md.
5. Professional: README current, LICENSE, SECURITY.md, CONTRIBUTING, CHANGELOG, broken links, legacy dirs explained, repo description/topics.

## Rules
- Fix docs/labels/links by push. History rewrite, rotation, visibility change = Erik's decision; never rewrite history unasked. Note: history retains prior versions even after scrubbing HEAD.
- Verify unauthenticated fetch (raw URL 200, repo private:false) before claiming public.
- Report severity-ordered: clean areas, fixes pushed (commit), decisions needed.
