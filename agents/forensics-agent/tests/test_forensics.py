import hashlib, json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from forensics.artifacts import ArtifactRegister
from forensics.cli import demo, main
from forensics.custody import CustodyLog
from forensics.hashing import sha256_file, validate_sha256, verify_hash
from forensics.notes import AnalysisNotes
from forensics.timeline import build_timeline, load_events

EX = Path(__file__).resolve().parent.parent / "examples"


class TestArtifactsHashing(unittest.TestCase):
    def test_register_from_file_and_supplied_hash(self):
        reg = ArtifactRegister()
        a = reg.add("synthetic_artifact.txt", source_host="ws-01.example",
                    file_path=str(EX / "synthetic_artifact.txt"),
                    collector="analyst",
                    collected_at="2026-12-23T09:00:00+00:00")
        expected = hashlib.sha256(
            (EX / "synthetic_artifact.txt").read_bytes()).hexdigest()
        self.assertEqual(a["sha256"], expected)
        self.assertGreater(a["size_bytes"], 0)
        b = reg.add("hash only", sha256="B" * 64)
        self.assertEqual(b["sha256"], "b" * 64)  # normalized lower
        self.assertIsNone(b["collector"])        # unavailable, not invented
        self.assertEqual(reg.summary()["missing_collector"], 1)

    def test_register_rejects_bad_inputs(self):
        reg = ArtifactRegister()
        with self.assertRaises(ValueError):
            reg.add("x")  # neither hash nor file
        with self.assertRaises(ValueError):
            reg.add("x", sha256="a" * 64, file_path="y")  # both
        with self.assertRaises(ValueError):
            reg.add("x", sha256="not-a-hash")
        with self.assertRaises(ValueError):
            validate_sha256("a" * 63)
        reg.add("x", sha256="a" * 64, artifact_id="ART-X")
        with self.assertRaises(ValueError):
            reg.add("y", sha256="c" * 64, artifact_id="ART-X")

    def test_duplicate_hash_flagged_not_merged(self):
        reg = ArtifactRegister()
        reg.add("one", sha256="a" * 64)
        second = reg.add("two", sha256="a" * 64)
        self.assertEqual(second["duplicate_hash_of"], ["ART-1"])
        self.assertEqual(len(reg.items), 2)

    def test_verify_match_mismatch_unavailable(self):
        digest = sha256_file(str(EX / "synthetic_artifact.txt"))["sha256"]
        ok = verify_hash(str(EX / "synthetic_artifact.txt"), digest)
        self.assertTrue(ok["match"])
        bad = verify_hash(str(EX / "synthetic_artifact.txt"), "a" * 64)
        self.assertFalse(bad["match"])
        self.assertIn("MISMATCH", bad["verdict"])
        missing = verify_hash(str(EX / "does-not-exist.bin"), digest)
        self.assertFalse(missing["available"])
        self.assertIsNone(missing["match"])  # not a match, not a mismatch

    def test_secret_description_refused_not_echoed(self):
        reg = ArtifactRegister()
        with self.assertRaises(ValueError) as ctx:
            reg.add("x", sha256="a" * 64,
                    description="password=supersecretvalue123")
        self.assertNotIn("supersecretvalue123", str(ctx.exception))


class TestTimeline(unittest.TestCase):
    def test_synthetic_timeline_sort_gap_timezones(self):
        events, meta = load_events(str(EX / "synthetic_events.json"))
        self.assertTrue(meta["synthetic"])
        tl = build_timeline(events, gap_hours=24)
        self.assertEqual(tl["events_total"], 5)
        self.assertEqual(tl["events_timeline"], 3)
        stamps = [e["timestamp_utc"] for e in tl["timeline"]]
        self.assertEqual(stamps, sorted(stamps))
        # -06:00 event normalized to UTC 14:00 and sorted first
        self.assertEqual(stamps[0], "2026-12-21T14:00:00+00:00")
        self.assertEqual(len(tl["gaps"]), 1)
        self.assertGreater(tl["gaps"][0]["gap_hours"], 24)
        self.assertEqual(len(tl["timezone_unavailable_events"]), 1)
        self.assertEqual(len(tl["invalid_events"]), 1)
        # IOC in event text defanged
        self.assertIn("198[.]51[.]100[.]7", tl["timeline"][0]["event"])

    def test_csv_timeline_no_gap(self):
        events, meta = load_events(str(EX / "synthetic_events.csv"))
        self.assertTrue(meta["synthetic"])
        tl = build_timeline(events)
        self.assertEqual(tl["events_timeline"], 2)
        self.assertEqual(tl["gaps"], [])
        self.assertEqual(tl["span_hours"], 2.0)


class TestCustodyNotes(unittest.TestCase):
    def test_chain_verify_and_tamper_detection(self):
        log = CustodyLog()
        log.add("ART-1", "received", "erik", at="2026-12-23T09:00:00+00:00")
        log.add("ART-1", "transfer", "erik", from_holder="erik",
                to_holder="reviewer", at="2026-12-23T10:00:00+00:00")
        log.add("ART-1", "analysis", "reviewer",
                at="2026-12-23T11:00:00+00:00", note="hash verified")
        ver = log.verify()
        self.assertTrue(ver["valid"])
        self.assertEqual(ver["entries"], 3)
        log.entries[1]["to_holder"] = "someone-else"  # tamper
        broken = log.verify()
        self.assertFalse(broken["valid"])
        self.assertEqual(broken["first_break"]["seq"], 2)

    def test_transfer_requires_holders_and_valid_action(self):
        log = CustodyLog()
        with self.assertRaises(ValueError):
            log.add("ART-1", "transfer", "erik")  # no from/to
        with self.assertRaises(ValueError):
            log.add("ART-1", "imaged", "erik")    # no imaging action
        with self.assertRaises(ValueError):
            log.add("ART-1", "received", "")      # actor required

    def test_notes_confidence_optional_unavailable(self):
        notes = AnalysisNotes()
        notes.add("rare source seen", artifact_id="ART-1", finding=True,
                  confidence="medium", severity="low")
        notes.add("pending review")
        s = notes.summary()
        self.assertEqual(s["findings"], 1)
        self.assertEqual(s["confidence_unavailable"], 1)
        with self.assertRaises(ValueError):
            notes.add("x", confidence="certain")


class TestDemoCli(unittest.TestCase):
    def test_demo_numbers(self):
        d = demo()
        self.assertTrue(d["synthetic"])
        self.assertTrue(d["hash_verification"]["match"])
        self.assertEqual(d["timeline"]["events_timeline"], 3)
        self.assertEqual(len(d["timeline"]["gaps"]), 1)
        s = d["summary"]
        self.assertEqual(s["artifacts"]["total"], 2)
        self.assertTrue(s["custody"]["verification"]["valid"])
        self.assertEqual(s["custody"]["entries"], 3)
        self.assertEqual(s["notes"]["findings"], 1)

    def test_cli_state_roundtrip_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            state = str(Path(td) / "s.json")
            self.assertEqual(main([
                "artifact-add", "synthetic_artifact.txt",
                "--file", str(EX / "synthetic_artifact.txt"),
                "--source-host", "ws-01.example", "--collector", "erik",
                "--state", state]), 0)
            self.assertEqual(main([
                "verify-hash", str(EX / "synthetic_artifact.txt"),
                "--artifact-id", "ART-1", "--state", state]), 0)
            self.assertEqual(main(["custody-add", "ART-1", "received",
                                   "--actor", "erik",
                                   "--state", state]), 0)
            self.assertEqual(main(["custody-verify", "--state", state]), 0)
            self.assertEqual(main(["note-add", "checked",
                                   "--artifact-id", "ART-1", "--finding",
                                   "--state", state]), 0)
            self.assertEqual(main(["timeline",
                                   str(EX / "synthetic_events.csv")]), 0)
            self.assertEqual(main(["report", "--state", state]), 0)
            self.assertEqual(main(["custody-add", "NOPE", "received",
                                   "--actor", "erik",
                                   "--state", state]), 2)
            self.assertEqual(main(["artifact-add", "x",
                                   "--sha256", "bad",
                                   "--state", state]), 2)

    def test_langchain_tools_plain(self):
        from forensics.langchain_tools import TOOLS, SYSTEM_PROMPT, \
            build_supplied_timeline
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("HARD BOUNDARY", SYSTEM_PROMPT)
        self.assertIn("No disk", SYSTEM_PROMPT)
        fn = getattr(build_supplied_timeline, "func",
                     build_supplied_timeline)
        out = json.loads(fn(str(EX / "synthetic_events.json")))
        self.assertTrue(out["synthetic"])
        self.assertEqual(out["events_timeline"], 3)


if __name__ == "__main__":
    unittest.main()
