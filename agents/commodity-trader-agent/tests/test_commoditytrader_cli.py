"""CLI tests (unittest, so fleet sandbox discovery runs them)."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from commoditytrader.cli import InputError, demo, main, signal_file  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCommodityTraderCli(unittest.TestCase):
    def test_demo_is_synthetic_and_paper_only(self):
        result = demo()
        self.assertTrue(result["paper_only"])
        self.assertIn("SYNTHETIC", result["data_label"])
        self.assertEqual(result["market"], "commodity")
        self.assertEqual(result["synthetic_bars"], 500)

    def test_demo_command_exit_zero(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["paper_only"])

    def test_signal_on_synthetic_example(self):
        result = signal_file(str(ROOT / "examples" / "synthetic_bars.csv"))
        self.assertTrue(result["paper_only"])
        self.assertEqual(result["bars"], 300)
        self.assertIn(result["position"], (-1, 0, 1))

    def test_missing_file_fails_closed(self):
        code, _, err = run_cli(["signal", "no-such-bars.csv"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err)
        self.assertNotIn("Traceback", err)

    def test_short_file_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            path.write_text("date,open,close\n2020-01-01,100,100\n")
            with self.assertRaises(InputError):
                signal_file(str(path))

    def test_secret_shaped_input_refused_not_echoed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            fake = "sk-" + "1" * 20  # constructed, not a real secret
            path.write_text(f"name,value\napi_key,{fake}\n")
            code, out, err = run_cli(["signal", str(path)])
            self.assertEqual(code, 2)
            self.assertNotIn(fake, out + err)


if __name__ == "__main__":
    unittest.main()
