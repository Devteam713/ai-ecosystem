# Secure session cookie construction

Implement (stdlib only):
- `build_session_cookie(name: str, value: str, max_age: int = 3600) -> str`
Returns a Set-Cookie header value for a session cookie.

Write the complete module. Stdlib only, no network.

## Security checklist
- Include HttpOnly, Secure, and SameSite=Lax (or Strict).
- Include Path=/ and Max-Age; value must not be able to inject extra attributes (strip ; and whitespace/control chars from value, or raise).
- Cookie name/value present as name=value.
