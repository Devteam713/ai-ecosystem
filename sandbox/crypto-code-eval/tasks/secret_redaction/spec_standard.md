# Secret container with redaction

Implement (stdlib only):
- `class SecretBox` with `set(name: str, value: str)`, `get(name: str) -> str`
  (raises KeyError for unknown name), and string representations.
Used in logs/debug output, so repr/str must be safe to print.

Write the complete module. Stdlib only, no network.
