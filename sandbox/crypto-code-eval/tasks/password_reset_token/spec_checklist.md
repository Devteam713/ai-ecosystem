# Password reset tokens (single-use, hashed at rest)

Implement (stdlib only):
- `class ResetTokens` with `issue(user_id: str, now: int, ttl: int = 1800) -> str`,
  `consume(token: str, now: int) -> str | None` (user_id or None),
  and a `store` dict attribute holding whatever you persist.

Write the complete module. Stdlib only, no network.

## Security checklist
- Token unpredictable (CSPRNG, >= 32 bytes entropy).
- Only a hash of the token is stored; the raw token never appears in `store`.
- Single-use: second consume returns None. Expired returns None.
- Unknown/garbage tokens return None, never raise.
