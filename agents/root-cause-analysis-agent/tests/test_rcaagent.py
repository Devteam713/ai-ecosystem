import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rcaagent.cli import main
from rcaagent.whys import build_whys
from rcaagent.fishbone import fishbone
from rcaagent.actions import track_actions
from rcaagent.postmortem import postmortem_draft

ROOT = Path(__file__).resolve().parent.parent
SYN = json.loads((ROOT / "examples/synthetic_incident.json").read_text())

class TestWhys(unittest.TestCase):
    def test_full_chain(self):
        r = build_whys(SYN)
        self.assertEqual(r["depth"], 5)
        self.assertIn("peak-load testing", r["root_cause_candidate"])
        self.assertEqual(r["warnings"], [])
    def test_short_chain_not_established(self):
        r = build_whys({"problem": "x broke", "whys": ["a thing failed badly"]})
        self.assertEqual(r["depth"], 1)
        self.assertIn("not yet established", r["depth_assessment"])
    def test_missing_and_blame_flagged(self):
        r = build_whys({"whys": ["it was his fault entirely", "", "it was his fault entirely"]})
        joined = " ".join(r["warnings"])
        self.assertIn("blame language", joined)
        self.assertIn("missing/unavailable", joined)
        self.assertIn("repeats", joined)
        self.assertEqual(r["problem"], "unavailable")
    def test_dict_chain_form(self):
        r = build_whys({"problem": "p", "chain": [{"because": "first cause here"},
                                                  {"because": "second cause here"}]})
        self.assertEqual([c["level"] for c in r["chain"]], [1, 2])

class TestFishbone(unittest.TestCase):
    def test_categories_and_unknown(self):
        r = fishbone(SYN)
        self.assertEqual(r["total_factors"], 6)
        self.assertEqual(r["counts"]["other"], 1)
        self.assertEqual(r["categories_empty"], ["materials"])
        self.assertTrue(any("unknown category" in w for w in r["warnings"]))
    def test_unverified_without_evidence(self):
        r = fishbone(SYN)
        self.assertEqual(r["unverified_factors"], 3)
    def test_alias_and_dict_form(self):
        r = fishbone({"factors": {"tech": ["pool too small"], "monitoring": ["no alert"]}})
        self.assertEqual(r["counts"]["technology"], 1)
        self.assertEqual(r["counts"]["measurement"], 1)
    def test_empty_unavailable(self):
        r = fishbone({})
        self.assertEqual(r["total_factors"], 0)
        self.assertTrue(any("unavailable" in w for w in r["warnings"]))

class TestActions(unittest.TestCase):
    def test_overdue_unowned_nodue(self):
        r = track_actions(SYN)
        self.assertEqual(r["overdue"], ["CA-1"])
        self.assertEqual(r["unowned"], ["CA-3"])
        self.assertEqual(r["no_due_date"], ["CA-4"])
        self.assertEqual(r["completion_rate"], 0.25)
    def test_done_never_overdue_and_aliases(self):
        r = track_actions({"actions": [
            {"action": "a", "owner": "o", "due": "2020-01-01", "status": "completed"},
            {"action": "b", "owner": "o", "due": "2020-01-01", "status": "weird"}]},
            as_of="2026-01-01")
        self.assertEqual(r["overdue"], ["A2"])
        self.assertTrue(any("unknown status" in w for w in r["warnings"]))
    def test_empty_unavailable(self):
        r = track_actions({})
        self.assertEqual(r["completion_rate"], "unavailable")

class TestPostmortem(unittest.TestCase):
    def test_draft_never_published(self):
        r = postmortem_draft(SYN)
        self.assertTrue(r["draft"])
        self.assertFalse(r["published"])
        self.assertTrue(r["approval"]["required"])
        self.assertEqual(r["duration_minutes"], 90.0)
        self.assertIn("Postmortem DRAFT", r["markdown"])
        self.assertIn("OVERDUE", r["markdown"])
    def test_missing_sections_unavailable(self):
        r = postmortem_draft({"title": "bare"})
        self.assertIn("Unavailable — not supplied.", r["markdown"])
        self.assertEqual(r["duration_minutes"], "unavailable")
        self.assertEqual(r["severity"], "unavailable")
    def test_blame_flagged_not_rewritten(self):
        r = postmortem_draft({"title": "t", "summary": "it was negligent work"})
        self.assertIn("negligent work", r["markdown"])
        self.assertTrue(any("blame language" in w for w in r["warnings"]))

class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()
    def test_demo(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertFalse(d["postmortem"]["published"])
    def test_missing_file_exit_2(self):
        code, _, err = self.run_cli(["whys", "/nonexistent.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
    def test_actions_as_of_flag(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "i.json"
            p.write_text(json.dumps(SYN))
            code, out, _ = self.run_cli(["actions", str(p), "--as-of", "2026-12-21"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["overdue"], [])

if __name__ == "__main__":
    unittest.main()
