import json
import tempfile
import unittest
from pathlib import Path

from agentmemory import MemoryError_, MemoryStore, run_eval, verify_local
from agentmemory.cli import main


class Base(unittest.TestCase):
    def setUp(self):
        self.s = MemoryStore(":memory:")
        self.s.add("Secrets never in chat",
                   "API keys and credentials go in host env only.",
                   scope="global", kind="standard", author="flint", authority=0.9)
        self.s.add("Deploy free tier", "Ship worker, verify health 200.",
                   scope="project:demo", kind="decision", author="flint")
        self.s.add("Alpha private", "alpha scratch pricing idea",
                   scope="agent:alpha", kind="episode", author="alpha")

    def tearDown(self):
        self.s.close()


class TestSilos(Base):
    def test_private_not_visible_to_other_agent(self):
        r = self.s.search("alpha scratch pricing", agent="beta", project="demo")
        self.assertNotIn("Alpha private", [x["title"] for x in r["results"]])

    def test_private_visible_to_owner(self):
        r = self.s.search("alpha scratch", agent="alpha", project="demo")
        self.assertIn("Alpha private", [x["title"] for x in r["results"]])

    def test_cannot_write_other_agents_private(self):
        with self.assertRaises(MemoryError_):
            self.s.add("x", "y body", scope="agent:alpha", author="beta")

    def test_promote_requires_approval(self):
        rid = self.s.search("alpha scratch", agent="alpha")["results"][0]["id"]
        out = self.s.promote(rid, "global", author="alpha")
        self.assertFalse(out["moved"]); self.assertIn("gate", out)
        out = self.s.promote(rid, "global", author="alpha", approved=True)
        self.assertTrue(out["moved"])
        r = self.s.search("alpha scratch", agent="beta")
        self.assertIn("Alpha private", [x["title"] for x in r["results"]])

    def test_feed_scoped_and_cursor(self):
        feed = self.s.feed(agent="beta", project="demo")
        scopes = {c["scope"] for c in feed["changes"]}
        self.assertNotIn("agent:alpha", scopes)
        again = self.s.feed(since=feed["next_since"], agent="beta",
                            project="demo")
        self.assertEqual(again["changes"], [])

    def test_handoff_accept_lands_private(self):
        h = self.s.handoff("alpha", "beta", "Context", "what alpha learned")
        with self.assertRaises(MemoryError_):
            self.s.accept_handoff(h["id"], agent="gamma")
        out = self.s.accept_handoff(h["id"], agent="beta")
        self.assertEqual(out["status"], "accepted")
        r = self.s.search("what alpha learned", agent="beta")
        self.assertTrue(any("Handoff" in x["title"] for x in r["results"]))
        r2 = self.s.search("what alpha learned", agent="gamma")
        self.assertFalse(any("Handoff" in x["title"] for x in r2["results"]))


class TestRetrievalGaps(Base):
    def test_search_breakdown_coverage(self):
        r = self.s.search("where do credentials go", agent="beta",
                          project="demo")
        self.assertEqual(r["results"][0]["title"], "Secrets never in chat")
        self.assertIn("tfidf", r["results"][0]["breakdown"])
        self.assertGreater(r["coverage"], 0.3)
        self.assertFalse(r["abstained"])

    def test_true_gap_abstains_with_uncovered(self):
        r = self.s.search("quantum teleportation lattice", agent="beta")
        self.assertTrue(r["abstained"])
        self.assertIn("quantum", r["uncovered_terms"])
        self.assertIn("capture", r["gap_note"])

    def test_gap_ledger_aggregates(self):
        self.s.search("quantum teleportation", agent="beta")
        self.s.search("quantum lattice", agent="gamma")
        ledger = self.s.gap_ledger()
        terms = dict(ledger["top_uncovered_terms"])
        self.assertGreaterEqual(terms.get("quantum", 0), 2)
        self.assertTrue(ledger["capture_suggestions"])

    def test_pack_budget_verdicts(self):
        small = self.s.pack("secrets deploy", budget=5, agent="beta",
                            project="demo")
        self.assertIn(small["verdict"], ("too_small", "right_sized"))
        self.assertTrue(small["budget_curve"])
        big = self.s.pack("secrets deploy", budget=4000, agent="beta",
                          project="demo")
        self.assertGreaterEqual(big["mass_captured"], small["mass_captured"])
        self.assertLessEqual(big["recommended_budget"], 4000)

    def test_synonym_expansion(self):
        r = self.s.search("ship release", agent="beta", project="demo")
        self.assertTrue(any("Deploy" in x["title"] for x in r["results"]))


class TestInfra(Base):
    def test_dedup(self):
        again = self.s.add("Secrets never in chat",
                           "API keys and credentials go in host env only.",
                           scope="global", kind="standard", author="flint")
        self.assertTrue(again["deduped"])
        self.assertEqual(self.s.stats()["records"], 3)

    def test_conflict_flagged_not_silent(self):
        out = self.s.add("Secrets never in chat",
                         "Totally different rule about secrets handling here.",
                         scope="global", kind="standard", author="beta")
        self.assertTrue(out["conflicts"])

    def test_supersede_excludes_old(self):
        old = self.s.search("deploy free", agent="beta",
                            project="demo")["results"][0]["id"]
        self.s.add("Deploy paid tier", "Ship worker on paid tier now.",
                   scope="project:demo", kind="decision", author="flint",
                   supersedes=old)
        titles = [x["title"] for x in self.s.search(
            "deploy tier", agent="beta", project="demo")["results"]]
        self.assertIn("Deploy paid tier", titles)
        self.assertNotIn("Deploy free tier", titles)

    def test_secret_refused(self):
        with self.assertRaises(MemoryError_):
            self.s.add("k", "api_key=supersecretvalue123", author="x")
        with self.assertRaises(MemoryError_):
            self.s.search("token=supersecretvalue123")

    def test_bundle_roundtrip_and_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "b.json"
            self.s.export_bundle(bundle)
            other = MemoryStore(":memory:")
            out = other.import_bundle(bundle)
            self.assertEqual(out["added"], 3)
            self.assertTrue(out["sha256_verified"])
            data = json.loads(bundle.read_text())
            data["payload"]["records"][0]["body"] = "tampered"
            bundle.write_text(json.dumps(data))
            with self.assertRaises(MemoryError_):
                other.import_bundle(bundle)
            other.close()

    def test_import_datapack_bridge(self):
        with tempfile.TemporaryDirectory() as td:
            dp = Path(td) / "datapack.json"
            dp.write_text(json.dumps({
                "project": "demo", "standards": [
                    {"title": "Real not simulated", "text": "No placeholders.",
                     "severity": "critical", "tags": ["quality"]}],
                "decisions": [], "lessons": [
                    {"title": "Empty search", "broke": "missed mail",
                     "fix": "explicit account", "guardrail": "say unverified"}],
                "conventions": []}))
            out = self.s.import_datapack(dp)
            self.assertEqual(out["added"], 2)
            self.assertEqual(out["scope"], "project:demo")

    def test_cost_and_stats_one_file(self):
        cost = self.s.cost(["secrets deploy"], agent="beta", project="demo")
        self.assertGreater(cost["full_dump_tokens_per_task"], 0)
        self.assertIn("saved_pct", cost)
        self.assertTrue(self.s.stats()["one_file"])

    def test_verify_local_stdlib_no_network(self):
        out = verify_local()
        self.assertTrue(out["stdlib_only"], out["violations"])
        self.assertEqual(out["network_modules"], [])


class TestEvalCli(unittest.TestCase):
    def test_eval_passes(self):
        out = run_eval()
        self.assertTrue(out["pass"], out)
        self.assertGreaterEqual(out["recall@3"], 0.8)
        self.assertFalse(out["silo_isolation"]["beta_sees_alpha_private"])

    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            db = str(Path(td) / "m.db")
            self.assertEqual(main(["--db", db, "init"]), 0)
            self.assertEqual(main(["--db", db, "add", "Rule one",
                                   "--body", "Always verify live state.",
                                   "--author", "flint"]), 0)
            self.assertEqual(main(["--db", db, "search", "verify live",
                                   "--agent", "beta"]), 0)
            self.assertEqual(main(["--db", db, "stats"]), 0)
            self.assertEqual(main(["eval"]), 0)
            self.assertEqual(main(["verify-local"]), 0)


if __name__ == "__main__":
    unittest.main()
