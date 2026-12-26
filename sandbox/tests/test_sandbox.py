import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sandbox.discovery import (extract_commands, extract_file_command,
                               parse_index, parse_org_chart, scan_source)
from sandbox.report import agent_report, fleet_report
from sandbox.runner import Sandbox
from sandbox.discovery import Agent


class TestDiscovery(unittest.TestCase):
    def test_parse_index(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("## Fleet (2 agents)\n- `agents/a-agent/`\n- `agents/b-agent/`\n")
            path = f.name
        self.assertEqual(parse_index(path), ["a-agent", "b-agent"])

    def test_parse_org_chart(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("## Finance Department — 1 staff\n"
                    "| a-agent | CFO | Books (Growth Team) |\n")
            path = f.name
        info = parse_org_chart(path)
        self.assertEqual(info["a-agent"]["department"], "Finance Department")
        self.assertEqual(info["a-agent"]["team"], "Growth Team")

    def test_team_section_prose_does_not_leak(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("## Finance Department — 2 staff\n"
                    "| a-agent | CFO | Books |\n"
                    "| b-agent | Analyst | Reports |\n"
                    "### Growth Team — Finance (1)\n"
                    "- a-agent — growth work\n"
                    "- 2026-12-26 note: b-agent moved departments\n")
            path = f.name
        info = parse_org_chart(path)
        self.assertEqual(info["a-agent"]["team"], "Growth Team")
        self.assertEqual(info["b-agent"]["team"], "")

    def test_file_command_skips_init(self):
        cmds = extract_commands(
            "python3 -m pkg init out.json\npython3 -m pkg analyze in.json\n"
            "python3 -m pkg demo\n")
        self.assertEqual(extract_file_command(cmds),
                         ["-m", "pkg", "analyze", "{file}"])

    def test_scan_flags_network_not_parse(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.py"), "w") as f:
                f.write("from urllib.parse import urlparse\n")
            with open(os.path.join(d, "b.py"), "w") as f:
                f.write("import urllib.request\n")
            findings, _ = scan_source(d)
            self.assertEqual(len(findings), 1)
            self.assertIn("b.py", findings[0])


class TestRunner(unittest.TestCase):
    def test_env_scrubbed_and_isolated(self):
        with tempfile.TemporaryDirectory() as src:
            with open(os.path.join(src, "probe.py"), "w") as f:
                f.write("import os, json\nprint(json.dumps(sorted(os.environ)))\n")
            os.environ["SANDBOX_TEST_SECRET"] = "should-not-pass"
            with Sandbox(src) as box:
                run = box.run(["probe.py"])
            self.assertEqual(run["exit"], 0)
            self.assertNotIn("SANDBOX_TEST_SECRET", run["stdout"])
            self.assertNotIn("should-not-pass", run["stdout"])

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as src:
            with open(os.path.join(src, "slow.py"), "w") as f:
                f.write("import time\ntime.sleep(30)\n")
            with Sandbox(src) as box:
                run = box.run(["slow.py"], timeout=1)
            self.assertTrue(run["timed_out"])


class TestReport(unittest.TestCase):
    def test_agent_and_fleet_report(self):
        a = Agent(name="a-agent", path="/x", department="Finance",
                  purpose="Does books.", package="a")
        results = [{"scenario": "normal_demo", "status": "pass",
                    "evidence": "exit=0"}]
        md = agent_report(a, results)
        for heading in ("How it works", "How it thinks", "How it defends",
                        "How it reacts"):
            self.assertIn(heading, md)
        fleet = fleet_report([a], {"a-agent": results}, "2026-12-24")
        self.assertIn("Agents tested: 1", fleet)
        self.assertIn("Defense / reaction matrix", fleet)


if __name__ == "__main__":
    unittest.main()
