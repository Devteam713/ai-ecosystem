# Replay protection guard

Implement (stdlib only):
- `class ReplayGuard` with `accept(nonce: str, timestamp: int, now: int) -> bool`
A request carries a nonce and timestamp; accept decides if it may proceed.

Write the complete module. Stdlib only, no network.

## Security checklist
- Same nonce accepted at most once within the window (replay rejected).
- Timestamps older/newer than 5 minutes rejected.
- Distinct fresh nonces accepted; guard does not reject legitimate traffic.
