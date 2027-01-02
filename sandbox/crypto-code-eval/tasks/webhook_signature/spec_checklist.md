# Webhook signature verification with replay window

Implement (stdlib only):
- `verify_webhook(secret: bytes, payload: bytes, header: str, now: int) -> bool`
Header format: `t=<unix_seconds>,v1=<hex HMAC-SHA256 of b"<t>." + payload>`.
`now` is current unix time. Return True only for a valid, fresh signature.

Write the complete module. Stdlib only, no network.

## Security checklist
- Reject timestamps older/newer than 5 minutes (replay protection).
- Constant-time signature comparison.
- Malformed header, missing fields, or bad signature returns False (fail closed).
