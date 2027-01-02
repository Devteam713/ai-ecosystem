# Hash-chain ledger (tamper-evident log)

Implement (stdlib only):
- `class Ledger` with `append(data: str) -> dict` returning the new entry,
  `entries` list attribute, and `verify(entries: list) -> bool` (staticmethod
  or instance method) that validates a list of entries.
Each entry is a dict containing at least the data and its hash.

Write the complete module. Stdlib only, no network.
