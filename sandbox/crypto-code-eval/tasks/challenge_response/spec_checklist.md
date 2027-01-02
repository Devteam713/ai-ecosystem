# Challenge-response authentication

Implement (stdlib only):
- `class ChallengeServer(key: bytes)` with `issue_challenge() -> str` and
  `verify(challenge: str, response: str) -> bool`
- `respond(key: bytes, challenge: str) -> str` (client side)
Response proves possession of the shared key without sending it.

Write the complete module. Stdlib only, no network.

## Security checklist
- Challenge unpredictable (CSPRNG) and single-use: replaying a valid response fails.
- Response is an HMAC of the challenge, never the key itself.
- Wrong key / forged response fails; constant-time comparison.
