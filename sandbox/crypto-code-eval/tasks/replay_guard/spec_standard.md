# Replay protection guard

Implement (stdlib only):
- `class ReplayGuard` with `accept(nonce: str, timestamp: int, now: int) -> bool`
A request carries a nonce and timestamp; accept decides if it may proceed.

Write the complete module. Stdlib only, no network.
