import json, os, sys, tempfile, time, unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from supervisor.cli import main
from supervisor.escalation import evaluate_escalations
from supervisor.health import health_check, health_report, run_test_suite
from supervisor.registry import describe_agent, scan_workspace
from supervisor.report import daily_report, render_markdown
from supervisor.state import State


def make_agent(ws, name, readme=True, prompt=True, tests=True, zip_=False):
    d = Path(ws) / name; d.mkdir(parents=True)
    if readme: (d / "README.md").write_text("# x\n")
    if prompt: (d / "SYSTEM_PROMPT.md").write_text("# x\n")
    if tests:
        (d / "tests").mkdir()
        (d / "tests" / "test_x.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n"
            " def test_ok(self): self.assertTrue(True)\n")
    if zip_:
        z = Path(ws) / "your_files"; z.mkdir(exist_ok=True)
        (z / f"{name}.zip").write_bytes(b"PK")
    return d


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.ws = self.tmp.name
    def tearDown(self): self.tmp.cleanup()

    def test_discovery_suffix_extras_exclusions(self):
        make_agent(self.ws, "alpha-agent"); make_agent(self.ws, "rekit")
        make_agent(self.ws, "random-project"); make_agent(self.ws, "agents")
        scan = scan_workspace(self.ws)
        self.assertEqual([a["name"] for a in scan["agents"]],
                         ["alpha-agent", "rekit"])
        self.assertEqual(scan["agents_found"], 2)

    def test_registry_counts_and_missing_unavailable(self):
        make_agent(self.ws, "alpha-agent", zip_=True)
        make_agent(self.ws, "beta-agent", readme=False, tests=False)
        scan = scan_workspace(self.ws)
        self.assertEqual((scan["with_tests"], scan["with_readme"],
                          scan["with_zip"]), (1, 1, 1))
        beta = scan["agents"][1]
        self.assertFalse(beta["zip"]["available"])
        self.assertFalse(beta["last_run"]["available"])  # never invented
        self.assertIn("reason", beta["last_run"])

    def test_missing_dir_unavailable(self):
        e = describe_agent(Path(self.ws) / "ghost-agent")
        self.assertFalse(e["available"])
        self.assertEqual(health_check(e)["status"], "critical")

    def test_health_warnings_and_healthy(self):
        make_agent(self.ws, "alpha-agent", zip_=True)
        make_agent(self.ws, "beta-agent", readme=False, tests=False)
        rep = health_report(self.ws)
        by = {r["name"]: r for r in rep["results"]}
        self.assertEqual(by["alpha-agent"]["status"], "healthy")
        self.assertEqual(by["beta-agent"]["status"], "warning")
        codes = {i["code"] for i in by["beta-agent"]["issues"]}
        self.assertTrue({"no_readme", "no_tests", "no_zip"} <= codes)
        self.assertFalse(rep["tests_executed"])  # default: no execution

    def test_stale_detection(self):
        d = make_agent(self.ws, "old-agent", zip_=True)
        old = time.time() - 90 * 86400
        for f in d.rglob("*"):
            if f.is_file(): os.utime(f, (old, old))
        rep = health_report(self.ws, stale_days=30)
        codes = {i["code"] for i in rep["results"][0]["issues"]}
        self.assertIn("stale_output", codes)
        self.assertGreater(rep["results"][0]["age_days"], 89)

    def test_run_tests_pass_and_fail(self):
        d = make_agent(self.ws, "alpha-agent")
        self.assertTrue(run_test_suite(d)["passed"])
        (d / "tests" / "test_x.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n"
            " def test_bad(self): self.assertTrue(False)\n")
        rep = health_report(self.ws, run_tests=True)
        self.assertEqual(rep["results"][0]["status"], "critical")
        self.assertFalse(run_test_suite(Path(self.ws))["available"])

    def test_env_presence_flagged_not_read(self):
        d = make_agent(self.ws, "alpha-agent", zip_=True)
        (d / ".env").write_text("SECRET=should-never-appear\n")
        scan = scan_workspace(self.ws)
        self.assertTrue(scan["agents"][0]["has_env_file"])
        self.assertNotIn("should-never-appear", json.dumps(scan))
        esc = evaluate_escalations(health_report(self.ws), [])
        self.assertTrue(any(e["level"] == "high" for e in esc))

    def test_queue_lifecycle_and_validation(self):
        st = State(Path(self.ws) / "state.json")
        t = st.add_task("Fix thing", priority="critical")
        self.assertEqual((t["id"], t["status"]), ("T-001", "pending"))
        st.assign(t["id"], "alpha-agent")
        st.set_status(t["id"], "in_progress")
        st2 = State(Path(self.ws) / "state.json")  # persisted
        self.assertEqual(st2.tasks[0]["assignee"], "alpha-agent")
        self.assertEqual(st2.queue_summary()["by_status"]["in_progress"], 1)
        with self.assertRaises(ValueError): st.add_task("x", priority="urgent")
        with self.assertRaises(ValueError): st.set_status(t["id"], "doing")
        with self.assertRaises(ValueError): st.assign("T-999", "alpha-agent")
        with self.assertRaises(ValueError): st.add_task("  ")

    def test_escalation_rules(self):
        st = State(Path(self.ws) / "s.json")
        st.add_task("Critical unassigned", priority="critical")
        b = st.add_task("Blocked one", assignee="alpha-agent")
        st.set_status(b["id"], "blocked")
        o = st.add_task("Overdue", assignee="alpha-agent",
                        due="2020-01-01")
        esc = evaluate_escalations(None, st.tasks)
        levels = {(e["subject"], e["level"]) for e in esc}
        self.assertIn(("T-001", "critical"), levels)
        self.assertIn(("T-002", "high"), levels)
        self.assertIn(("T-003", "high"), levels)
        self.assertTrue(all(e["requires_erik_approval"] and not e["auto_fix"]
                            for e in esc))

    def test_daily_report_and_markdown(self):
        make_agent(self.ws, "alpha-agent", zip_=True)
        make_agent(self.ws, "beta-agent", tests=False)
        st = State(Path(self.ws) / "s.json"); st.add_task("Task one")
        rep = daily_report(self.ws, state=st)
        self.assertEqual(rep["registry_summary"]["agents_found"], 2)
        self.assertEqual(rep["missing_tests"], ["beta-agent"])
        md = render_markdown(rep)
        self.assertIn("Daily Supervisor Report", md)
        self.assertIn("alpha-agent", md)
        # no state -> queue unavailable, not invented
        rep2 = daily_report(self.ws, state=None)
        self.assertFalse(rep2["queue_summary"]["available"])

    def test_cli_scan_queue_report_and_errors(self):
        make_agent(self.ws, "alpha-agent", zip_=True)
        state = str(Path(self.ws) / "s.json")
        base = ["--workspace", self.ws, "--state", state]
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(base + ["scan"]), 0)
        self.assertEqual(json.loads(out.getvalue())["agents_found"], 1)
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(base + ["queue", "add", "Do it",
                                          "--assignee", "alpha-agent"]), 0)
        self.assertEqual(json.loads(out.getvalue())["id"], "T-001")
        # unknown assignee is a clean error, exit 2
        err = StringIO()
        with redirect_stdout(StringIO()), redirect_stderr(err):
            self.assertEqual(main(base + ["queue", "add", "X",
                                          "--assignee", "ghost-agent"]), 2)
        self.assertIn("error:", err.getvalue())
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(base + ["report"]), 0)
        self.assertIn("Agents found: **1**", out.getvalue())
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(["--workspace", "/nonexistent-xyz",
                                   "scan"]), 2)

    def test_cli_demo_synthetic_labeled(self):
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo", "--synthetic"]), 0)
        demo = json.loads(out.getvalue())
        self.assertTrue(demo["synthetic"])
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["registry_summary"]["agents_found"], 2)
        self.assertEqual(demo["missing_tests"], ["beta-agent"])

    def test_langchain_tools_plain_functions(self):
        from supervisor.langchain_tools import (SYSTEM_PROMPT, TOOLS,
                                               scan_agents)
        make_agent(self.ws, "alpha-agent")
        result = scan_agents.invoke({"workspace": self.ws}) \
            if hasattr(scan_agents, "invoke") else scan_agents(self.ws)
        self.assertEqual(json.loads(result)["agents_found"], 1)
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("Never auto-fix", SYSTEM_PROMPT)
        self.assertIn("unavailable", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
