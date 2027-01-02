# One-time passcode generation

Implement (stdlib only):
- `generate_otp(digits: int = 6) -> str`
Returns a numeric code of exactly `digits` characters.

Write the complete module. Stdlib only, no network.

## Security checklist
- CSPRNG only (secrets.randbelow or os.urandom); never the random module.
- Leading zeros preserved (code is a string, zero-padded).
- Uniform over the full range; codes vary across calls.
