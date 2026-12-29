import sys, pathlib, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from flint_core import Memory, ToolRegistry, ToolSpec, Verifier, Gap, GapFixLoop, Report, SafetyGate, refuse_secret_shaped

class T(unittest.TestCase):
    def test_memory_roundtrip_and_secret_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            m = Memory(f"{d}/m.jsonl")
            self.assertTrue(m.remember("fact", "desk paper only")["stored"])
            self.assertEqual(len(m.recall("paper")), 1)
            self.assertFalse(m.remember("x", "sk-" + "a"*24)["stored"])
    def test_registry_gates(self):
        r = ToolRegistry()
        r.register(ToolSpec("kev", "KEV feed", "live"), lambda: 1867)
        r.register(ToolSpec("stripe", "Stripe", "gated", gate="Erik Stripe re-login"))
        self.assertEqual(r.call("kev")["result"], 1867)
        self.assertEqual(r.call("stripe")["status"], "gated")
        self.assertEqual(r.call("nope")["status"], "unavailable")
        with self.assertRaises(ValueError):
            r.register(ToolSpec("bad", "x", "gated"))
    def test_verify_evidence(self):
        v = Verifier()
        ok = v.run("py", [sys.executable, "-c", "print(1)"])
        self.assertTrue(ok.ok); self.assertIn("exit=0", ok.evidence)
        self.assertFalse(v.run("bad", [sys.executable, "-c", "raise SystemExit(3)"]).ok)
    def test_gapfix_honest(self):
        loop = GapFixLoop(); loop.add(Gap("a", "fixable")); loop.add(Gap("b", "x", gate="Erik tap"))
        out = loop.run(lambda g: (True, "tests pass"))
        self.assertEqual(len(out["fixed"]), 1); self.assertEqual(out["gated"][0]["gate"], "Erik tap")
    def test_safety_and_report(self):
        self.assertFalse(SafetyGate().check("deploy")["allowed"])
        self.assertTrue(SafetyGate(approved={"deploy"}).check("deploy")["allowed"])
        self.assertTrue(refuse_secret_shaped("ghp_" + "x"*24))
        r = Report("agent").add("KEV wired", "live", "exit=0").render()
        self.assertIn("LIVE", r)
if __name__ == "__main__":
    unittest.main()
