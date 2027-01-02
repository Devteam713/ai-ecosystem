# Password reset tokens (single-use, hashed at rest)

Implement (stdlib only):
- `class ResetTokens` with `issue(user_id: str, now: int, ttl: int = 1800) -> str`,
  `consume(token: str, now: int) -> str | None` (user_id or None),
  and a `store` dict attribute holding whatever you persist.

Write the complete module. Stdlib only, no network.
