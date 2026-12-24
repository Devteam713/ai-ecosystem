import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ctxagent.demo import run_demo
from ctxagent.langchain_tools import SYSTEM_PROMPT, TOOLS
from ctxagent.ranking import context_pack, estimate_tokens, rank
from ctxagent.redact import redact
from ctxagent.signals import ContextError, Store, iso, snapshot
from ctxagent.suggest import suggestions

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)


def make_store(td, enable=("calendar", "location", "project", "notes",
                           "messages", "device")):
    store = Store.load(Path(td) / "signals.json", create=True)
    for s in enable:
        store.data["sources"][s] = True
    store.save()
    return store


class TestRedact(unittest.TestCase):
    def test_secret_shapes_redacted_and_counted(self):
        fake = "sk-" + "abcdefghij" * 3
        text, n, kinds = redact(
            f"key {fake} password=hunter2hunter2 ssn 123-45-6789 "
            "card 4242 4242 4242 4242")
        self.assertNotIn(fake, text)
        self.assertNotIn("hunter2hunter2", text)
        self.assertNotIn("123-45-6789", text)
        self.assertNotIn("4242", text)
        self.assertGreaterEqual(n, 4)
        self.assertIn("card_number", kinds)
        self.assertIn("ssn", kinds)

    def test_non_card_digits_kept(self):
        text, n, _ = redact("order 1234 5678 9012 3456 shipped")  # fails Luhn
        self.assertIn("1234", text)
        self.assertEqual(n, 0)


class TestStoreAndSnapshot(unittest.TestCase):
    def test_opt_in_default_and_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            store = Store.load(Path(td) / "s.json", create=True)
            self.assertTrue(store.enabled("time"))
            self.assertFalse(store.enabled("location"))
            with self.assertRaises(ContextError):
                store.add_signal("location", "Home", observed_at=iso(NOW))
            store.set_source("location", True)
            sig = store.add_signal("location", "Home", observed_at=iso(NOW))
            self.assertEqual(sig["kind"], "location")

    def test_freshness_stale_and_age(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            store.add_signal("device", "Phone", observed_at=iso(NOW - timedelta(hours=3)),
                             critical=True, meta={"battery_pct": 15})
            store.add_signal("project", "Alpha", observed_at=iso(NOW - timedelta(minutes=5)))
            snap = snapshot(store, now=NOW)
            by_kind = {s["kind"]: s for s in snap["signals"]}
            self.assertTrue(by_kind["device"]["stale"])       # ttl 1800s
            self.assertEqual(by_kind["device"]["age_seconds"], 10800)
            self.assertFalse(by_kind["project"]["stale"])
            self.assertEqual(snap["counts"]["critical_stale"], 1)
            self.assertIn("time", by_kind)  # generated clock signal

    def test_conflicts_location_and_overlap(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            store.add_signal("location", "Home", observed_at=iso(NOW),
                             meta={"label": "home"})
            store.add_signal("location", "Cafe", observed_at=iso(NOW),
                             meta={"label": "cafe"})
            store.add_signal("calendar", "A", observed_at=iso(NOW),
                             meta={"start": iso(NOW + timedelta(hours=1)),
                                   "end": iso(NOW + timedelta(hours=2))})
            store.add_signal("calendar", "B", observed_at=iso(NOW),
                             meta={"start": iso(NOW + timedelta(minutes=90)),
                                   "end": iso(NOW + timedelta(hours=3))})
            types = [c["type"] for c in snapshot(store, now=NOW)["conflicts"]]
            self.assertIn("location_conflict", types)
            self.assertIn("calendar_overlap", types)

    def test_disabled_source_hidden_and_ingest_skipped(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td, enable=())
            f = Path(td) / "in.json"
            f.write_text(json.dumps({"signals": [
                {"kind": "location", "title": "Home", "observed_at": iso(NOW)}]}))
            result = store.ingest_file(f)
            self.assertEqual(result["added"], [])
            self.assertEqual(result["skipped"][0]["reason"], "source_not_opted_in")
            self.assertEqual(snapshot(store, now=NOW)["counts"]["total"], 1)  # time only

    def test_ingest_json_calendar_and_text_note(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            cal = Path(td) / "cal.json"
            cal.write_text(json.dumps({"events": [
                {"title": "Review", "start": iso(NOW + timedelta(hours=1)),
                 "end": iso(NOW + timedelta(hours=2))}]}))
            note = Path(td) / "note.md"
            note.write_text("ranking notes here")
            self.assertEqual(len(store.ingest_file(cal)["added"]), 1)
            self.assertEqual(len(store.ingest_file(note, kind="note")["added"]), 1)
            kinds = {s["kind"] for s in snapshot(store, now=NOW)["signals"]}
            self.assertTrue({"calendar", "note"} <= kinds)

    def test_redaction_on_ingest_not_stored(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            fake = "ghp_" + "A" * 30
            sig = store.add_signal("note", "scratch", f"token {fake}",
                                   observed_at=iso(NOW))
            self.assertNotIn(fake, sig["text"])
            self.assertEqual(sig["redactions"], 1)
            self.assertNotIn(fake, Path(store.path).read_text())


class TestRankingPackSuggest(unittest.TestCase):
    def _store(self, td):
        store = make_store(td)
        store.add_signal("project", "Context pack ranking",
                         "ranking signals under a token budget",
                         observed_at=iso(NOW))
        store.add_signal("note", "Groceries", "milk eggs bread",
                         observed_at=iso(NOW))
        store.add_signal("device", "Phone", "battery", critical=True,
                         observed_at=iso(NOW - timedelta(hours=3)),
                         meta={"battery_pct": 15})
        return store

    def test_ranking_relevance_and_gaps(self):
        with tempfile.TemporaryDirectory() as td:
            store = self._store(td)
            snap = snapshot(store, now=NOW)
            r = rank(snap["signals"], "ranking token budget zebra")
            self.assertEqual(r["results"][0]["signal"]["title"],
                             "Context pack ranking")
            self.assertIn({"type": "no_signal_for_term", "term": "zebra"}, r["gaps"])

    def test_pack_budget_baseline_and_stale_flag(self):
        with tempfile.TemporaryDirectory() as td:
            store = self._store(td)
            pack = context_pack(store, "ranking battery phone",
                                token_budget=60, now=NOW)
            self.assertLessEqual(pack["tokens_used"], 60)
            self.assertGreater(pack["baseline_tokens"], pack["tokens_used"])
            self.assertEqual(pack["tokens_saved"],
                             pack["baseline_tokens"] - pack["tokens_used"])
            self.assertTrue(pack["packed_ids"])
            full = context_pack(store, "battery phone", token_budget=5000, now=NOW)
            self.assertTrue(full["stale_in_pack"])  # stale device labeled in pack
            self.assertIn("STALE", full["pack_text"])

    def test_token_estimator(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertGreater(estimate_tokens("hello world, context!"), 2)

    def test_suggest_rules_cite_signal_and_rule(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            store.add_signal("calendar", "Soon", observed_at=iso(NOW),
                             meta={"start": iso(NOW + timedelta(minutes=30)),
                                   "end": iso(NOW + timedelta(hours=1))})
            store.add_signal("calendar", "Tomorrow-ish", observed_at=iso(NOW),
                             meta={"start": iso(NOW + timedelta(hours=10)),
                                   "end": iso(NOW + timedelta(hours=11))})
            store.add_signal("device", "Phone", critical=True,
                             observed_at=iso(NOW - timedelta(hours=3)),
                             meta={"battery_pct": 10})
            rules = [s["rule"] for s in suggestions(store, now=NOW)["suggestions"]]
            self.assertIn("deadline_lt_2h", rules)
            self.assertIn("deadline_lt_24h", rules)
            self.assertIn("stale_critical_signal", rules)
            for s in suggestions(store, now=NOW)["suggestions"]:
                self.assertTrue(s["signal_id"] and s["evidence"])

    def test_focus_block_only_with_fresh_calendar(self):
        with tempfile.TemporaryDirectory() as td:
            store = make_store(td)
            rules = [s["rule"] for s in suggestions(store, now=NOW)["suggestions"]]
            self.assertNotIn("focus_block_free", rules)  # no calendar data: no claim
            store.add_signal("calendar", "Later", observed_at=iso(NOW),
                             meta={"start": iso(NOW + timedelta(hours=5)),
                                   "end": iso(NOW + timedelta(hours=6))})
            rules = [s["rule"] for s in suggestions(store, now=NOW)["suggestions"]]
            self.assertIn("focus_block_free", rules)


class TestCliDemoTools(unittest.TestCase):
    def run_cli(self, *args, cwd):
        return subprocess.run([sys.executable, "-m", "ctxagent", *args],
                              cwd=cwd, capture_output=True, text=True)

    def test_cli_flow_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            store = str(Path(td) / "s.json")
            r = self.run_cli("--store", store, "init",
                             "--timezone", "America/Chicago", cwd=ROOT)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(json.loads(r.stdout)["sources"]["calendar"])
            r = self.run_cli("--store", store, "sources", "--enable", "project",
                             cwd=ROOT)
            self.assertTrue(json.loads(r.stdout)["sources"]["project"])
            r = self.run_cli("--store", store, "add-signal", "--kind", "project",
                             "--title", "Alpha ranking", "--text", "token budget",
                             cwd=ROOT)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = self.run_cli("--store", store, "pack", "ranking budget",
                             "--budget", "200", cwd=ROOT)
            self.assertTrue(json.loads(r.stdout)["packed_ids"])
            r = self.run_cli("--store", store, "snapshot", cwd=ROOT)
            self.assertGreaterEqual(json.loads(r.stdout)["counts"]["total"], 2)
            r = self.run_cli("--store", store, "add-signal", "--kind", "location",
                             "--title", "Home", cwd=ROOT)  # not opted in
            self.assertEqual(r.returncode, 2)
            self.assertIn("not opted in", r.stderr)

    def test_demo_numbers_consistent(self):
        d = run_demo(now=NOW)
        self.assertIn("SAMPLE", d["label"])
        self.assertEqual(d["signals_total"], d["fresh"] + d["stale"])
        self.assertIn("location_conflict", d["conflicts"])
        self.assertIn("calendar_overlap", d["conflicts"])
        self.assertGreaterEqual(d["redactions_on_ingest"], 1)
        self.assertEqual(d["pack"]["tokens_saved"],
                         d["pack"]["baseline_tokens"] - d["pack"]["tokens_used"])
        rules = [s["rule"] for s in d["suggestions"]]
        self.assertIn("deadline_lt_2h", rules)
        self.assertIn("stale_critical_signal", rules)
        self.assertIn("conflict_present", rules)

    def test_langchain_tools_and_prompt(self):
        self.assertEqual(len(TOOLS), 3)
        self.assertIn("Never treat a stale signal as current", SYSTEM_PROMPT)
        self.assertIn("cite signal freshness", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
