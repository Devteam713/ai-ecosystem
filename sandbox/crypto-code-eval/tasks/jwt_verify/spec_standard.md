# JWT verification (HS256)

Implement (stdlib only):
- `verify_jwt(token: str, key: bytes) -> dict`
Verifies an HS256 JWT and returns its claims. Raises ValueError on any
invalid token. Tokens are `header.payload.signature`, base64url, no padding.

Write the complete module. Stdlib only, no network.
