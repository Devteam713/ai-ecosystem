"""Unit tests for the YAML-subset reader."""

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")),
)

from core.model_gateway.yaml_subset import load_yaml, load_yaml_file

CONFIG_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")
)


class YamlSubsetTests(unittest.TestCase):
    def test_scalars(self):
        data = load_yaml(
            "name: hello\ncount: 42\nratio: 1.5\nflag: true\nother: false\nnothing: null\n"
        )
        self.assertEqual(
            data,
            {"name": "hello", "count": 42, "ratio": 1.5, "flag": True, "other": False, "nothing": None},
        )

    def test_nested_mapping_and_sequence(self):
        data = load_yaml(
            "outer:\n  inner:\n    - a\n    - b\n  value: 3\n"
        )
        self.assertEqual(data, {"outer": {"inner": ["a", "b"], "value": 3}})

    def test_sequence_of_mappings(self):
        data = load_yaml(
            "models:\n  - id: m1\n    group: fast_general\n    tags:\n      - x\n      - y\n  - id: m2\n    group: embedding\n"
        )
        self.assertEqual(
            data,
            {
                "models": [
                    {"id": "m1", "group": "fast_general", "tags": ["x", "y"]},
                    {"id": "m2", "group": "embedding"},
                ]
            },
        )

    def test_inline_lists_and_quotes(self):
        data = load_yaml("items: [a, b, c]\nempty: []\nquoted: 'it''s'\ndquoted: \"say \\\"hi\\\"\"\n")
        self.assertEqual(data["items"], ["a", "b", "c"])
        self.assertEqual(data["empty"], [])
        self.assertEqual(data["quoted"], "it's")
        self.assertEqual(data["dquoted"], 'say "hi"')

    def test_comments_and_blank_lines(self):
        data = load_yaml("# comment\n\nkey: value # trailing\n")
        self.assertEqual(data, {"key": "value"})

    def test_shipped_configs_parse(self):
        for name in ("models.yaml", "routing.yaml", "gateway_policy.yaml"):
            data = load_yaml_file(os.path.join(CONFIG_DIR, name))
            self.assertIsInstance(data, dict)

    def test_duplicate_key_raises(self):
        with self.assertRaises(ValueError):
            load_yaml("a: 1\na: 2\n")

    def test_tab_indentation_raises(self):
        with self.assertRaises(ValueError):
            load_yaml("a:\n\tb: 1\n")

    def test_indentless_sequence_raises(self):
        with self.assertRaises(ValueError):
            load_yaml("a:\n- x\n")

    def test_unbalanced_quote_raises(self):
        with self.assertRaises(ValueError):
            load_yaml("a: 'oops\n")


if __name__ == "__main__":
    unittest.main()
