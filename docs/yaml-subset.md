# YAML subset supported by `core/model_gateway/yaml_subset.py`

The standard library has no YAML parser, so this repo ships a minimal
reader. **All shipped configs stay inside this subset.** If you need a
feature outside it, extend the reader and its tests first.

## Supported

- One document, top-level mapping.
- Mappings: `key: value` and `key:` followed by a more-indented block.
- Sequences: `- item` and `- key: value` (mapping as first item, with
  following keys indented to align with that first key).
- Nested mappings and sequences to any depth, with 2-space indentation.
- Scalars: plain strings, single-quoted strings, double-quoted strings
  (basic backslash escapes), integers, floats, `true`/`false`,
  `null`/`~`/empty (all become `None`).
- Inline empty list `[]`, inline empty dict `{}`, and inline lists of
  scalars: `[a, b, c]`.
- Full-line comments (`# ...`) and blank lines. Trailing comments after a
  value are stripped when they are separated by a space and a `#` (do not
  put `#` inside an unquoted value).

## NOT supported (do not use in shipped configs)

- Anchors, aliases, tags, multi-document files (`---`).
- Multi-line block scalars (`|`, `>`).
- Flow mappings (`{a: b}` with content) — only `{}` is supported.
- Complex keys, quoted keys containing `:` followed by a space.
- Tabs for indentation (use spaces only).
- Duplicate keys in one mapping (the reader raises).
- Sequence items at the same indent as their parent mapping key
  ("indentless sequences"). Always indent sequence items deeper than the
  key that owns them.

## Errors

The reader raises `ValueError` with a line number on: tab indentation,
bad indentation, duplicate keys, malformed `key: value` lines, unbalanced
quotes, or unsupported constructs. Config loaders convert this to a clear
startup error; they never silently accept a half-parsed config.
