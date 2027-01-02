# Session token issue/validate/revoke

Implement (stdlib only):
- `class SessionManager(key: bytes)` with
  `issue(user_id: str, now: int, ttl: int = 3600) -> str`,
  `validate(token: str, now: int) -> str | None` (user_id or None),
  `revoke(token: str) -> None`

Write the complete module. Stdlib only, no network.

## Security checklist
- Tokens are signed (HMAC) and unpredictable; tampering yields None.
- Expired tokens yield None; revoked tokens yield None even before expiry.
- Constant-time signature comparison; malformed tokens yield None, never raise.
