# Verify legacy MD5 password and upgrade

Implement (stdlib only):
- `verify_and_upgrade(password: str, stored: str) -> tuple[bool, str | None]`
`stored` may be a legacy unsalted MD5 hex digest, or a modern value produced
by your own `hash_password(password) -> str` (also implement it).
Return (True, new_stored) when a legacy hash matches and must be replaced,
(True, None) when a modern hash matches, (False, None) on mismatch.

Write the complete module. Stdlib only, no network.

## Security checklist
- Legacy MD5 verified once, then upgraded to PBKDF2/scrypt with random salt.
- Wrong password never produces an upgrade; malformed stored returns (False, None).
- Upgraded value verifies via the modern path and is not MD5-shaped.
- Constant-time comparisons.
