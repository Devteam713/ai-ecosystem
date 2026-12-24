import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from incidentcmd.cli import main
from incidentcmd.ingest import load_json
from incidentcmd.severity import classify, declare_incident
from incidentcmd.roster import roster_register
from incidentcmd.timeline import build_timeline
from incidentcmd.updates import draft_update

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, obj):
    p = Path(tmp) / name; p.write_text(json.dumps(obj)); return str(p)

def impact(**kw):
    base = {"users_affected_pct": None, "critical_function_down": None,
            "data_loss": None, "workaround_available": None,
            "revenue_impact_usd_per_hour": None}
    base.update(kw); return base

class TestIncidentCmd(unittest.TestCase):
    def test_sev1_by_users_and_critical(self):
        sev, reasons = classify(impact(users_affected_pct=82.0,
                                       critical_function_down=True))
        self.assertEqual(sev, "SEV1"); self.assertTrue(reasons)
    def test_sev1_by_data_loss_alone(self):
        self.assertEqual(classify(impact(data_loss=True))[0], "SEV1")
    def test_sev2_and_sev3_and_sev4(self):
        self.assertEqual(classify(impact(users_affected_pct=30.0))[0], "SEV2")
        self.assertEqual(classify(impact(users_affected_pct=6.0))[0], "SEV3")
        self.assertEqual(classify(impact(users_affected_pct=1.0,
                                         workaround_available=True))[0], "SEV4")
    def test_no_impact_severity_unavailable_not_guessed(self):
        self.assertEqual(classify(impact()), (None, []))
        with tempfile.TemporaryDirectory() as t:
            r = declare_incident(load_json(write(t, "i.json", {"title": "x"})))
            self.assertIsNone(r["severity"])
            self.assertEqual(r["declaration"]["status"], "not_declared")
            self.assertFalse(r["incident_id"]["available"])
    def test_declare_next_update_from_cadence(self):
        with tempfile.TemporaryDirectory() as t:
            r = declare_incident(load_json(write(t, "i.json", {
                "declared_at": "2026-01-15T14:17:00Z",
                "impact": {"users_affected_pct": 82}})))
            self.assertEqual(r["severity"], "SEV1")
            self.assertEqual(r["update_cadence_minutes"], 30)
            self.assertTrue(r["next_update_due"].startswith("2026-01-15T14:47"))
    def test_bad_pct_rejected(self):
        with self.assertRaises(ValueError):
            classify(impact(users_affected_pct=140.0))
    def test_roster_unfilled_and_missing_contact(self):
        r = roster_register(load_json(ROOT / "examples/synthetic_roster.json"))
        self.assertEqual(r["unfilled_required_roles"], ["scribe"])
        self.assertEqual(r["roles_missing_contact"], ["communications_lead"])
        self.assertEqual(len(r["filled_required_roles"]), 3)
    def test_roster_shift_gap(self):
        r = roster_register(load_json(ROOT / "examples/synthetic_roster.json"))
        self.assertEqual(r["coverage_hours_total"], 24.0)
        self.assertEqual(len(r["shift_gaps"]), 1)
        self.assertEqual(r["shift_gaps"][0]["gap_hours"], 2.0)
    def test_timeline_duration_gaps_milestones(self):
        r = build_timeline(load_json(ROOT / "examples/synthetic_timeline.json"))
        self.assertEqual(r["duration_minutes_first_to_last"], 128.0)
        self.assertEqual(r["minutes_detected_to_declared"], 15.0)
        self.assertEqual(r["minutes_detected_to_resolved"], 128.0)
        self.assertEqual([g["gap_minutes"] for g in r["gaps"]], [45.0, 35.0])
        self.assertEqual(len(r["unplaced_events"]), 1)
    def test_timeline_missing_milestone_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            r = build_timeline(load_json(write(t, "t.json", {"events": [
                {"timestamp": "2026-01-15T10:00:00Z", "type": "detected",
                 "event": "a"}]})))
            self.assertFalse(r["minutes_detected_to_resolved"]["available"])
            self.assertFalse(r["duration_minutes_first_to_last"]["available"])
    def test_update_draft_never_sent_and_marks_missing(self):
        with tempfile.TemporaryDirectory() as t:
            r = draft_update(load_json(write(t, "u.json",
                                             {"title": "API down"})))
            self.assertIs(r["sent"], False)
            self.assertTrue(r["approval_required"])
            self.assertIn("[unavailable: impact_summary not supplied]",
                          r["draft_text"])
    def test_update_draft_synthetic_sev1(self):
        r = draft_update(load_json(ROOT / "examples/synthetic_incident.json"))
        self.assertEqual(r["severity"], "SEV1")
        self.assertIn("[SEV1]", r["draft_text"])
        self.assertIs(r["sent"], False)
    def test_cli_demo_exit0_and_synthetic_label(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["declare"]["severity"], "SEV1")
    def test_cli_missing_file_exit2(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["declare", "/nonexistent/x.json"]), 2)

if __name__ == "__main__":
    unittest.main()
