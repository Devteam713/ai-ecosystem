# Hash-chain ledger (tamper-evident log)

Implement (stdlib only):
- `class Ledger` with `append(data: str) -> dict` returning the new entry,
  `entries` list attribute, and `verify(entries: list) -> bool` (staticmethod
  or instance method) that validates a list of entries.
Each entry is a dict containing at least the data and its hash.

Write the complete module. Stdlib only, no network.

## Security checklist
- Each entry's hash commits to previous hash + index + data (chain linkage).
- verify detects: edited data, deleted entry, reordered entries, forged hash.
- Genesis entry uses a fixed distinguished prev-hash; empty chain verifies True.
