import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unittest

from incident_responder.core import analyze_payload
AS="2026-12-27T18:00:00Z"
def P(steps): return {"as_of":AS,"steps":steps}
class T(unittest.TestCase):
 def test_phase_pct(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"done"},{"id":"2","phase":"containment","name":"b","status":"pending"}]))
  self.assertEqual(r["phase_summary"]["containment"]["pct"],50.0)
 def test_empty_phase_unavailable(self):
  self.assertEqual(analyze_payload(P([]))["phase_summary"]["recovery"]["pct"],"unavailable")
 def test_phase_gate_violation(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"pending"},{"id":"2","phase":"eradication","name":"b","status":"in_progress"}]))
  self.assertTrue(any(v["type"]=="phase_gate" for v in r["violations"]))
 def test_no_violation_when_ordered(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"done"},{"id":"2","phase":"eradication","name":"b","status":"in_progress"}]))
  self.assertEqual(r["violations"],[])
 def test_disruptive_without_approval(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"isolate host","status":"done"}]))
  self.assertTrue(any(v["type"]=="disruptive_step_without_approval" for v in r["violations"]))
 def test_disruptive_with_approval_ok(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"isolate host","status":"done","approved":True}]))
  self.assertEqual(r["violations"],[])
 def test_blocked_listed(self):
  r=analyze_payload(P([{"id":"1","phase":"eradication","name":"x","status":"blocked","blocker":"waiting"}]))
  self.assertEqual(r["blocked_steps"][0]["blocker"],"waiting")
 def test_overdue(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"pending","due":"2026-12-27T10:00:00Z"}]))
  self.assertEqual(r["overdue_step_ids"],["1"])
 def test_next_step_deps_done(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"done"},{"id":"2","phase":"containment","name":"b","status":"pending","depends_on":["1"]},{"id":"3","phase":"containment","name":"c","status":"pending","depends_on":["2"]}]))
  self.assertEqual([s["id"] for s in r["next_executable_steps"]],["2"])
 def test_unknown_dependency_flagged(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"pending","depends_on":["nope"]}]))
  self.assertTrue(any(v["type"]=="unknown_dependency" for v in r["violations"])); self.assertEqual(r["next_executable_steps"],[])
 def test_closure_ready(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"a","status":"done"},{"id":"2","phase":"recovery","name":"b","status":"skipped"}]))
  self.assertTrue(r["closure_ready"])
 def test_closure_not_ready_with_violation(self):
  r=analyze_payload(P([{"id":"1","phase":"containment","name":"wipe disk","status":"done"}]))
  self.assertFalse(r["closure_ready"])

import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
class Common(unittest.TestCase):
 def run_cli(self,*args):
  return subprocess.run([sys.executable,"-m","incident_responder",*args],cwd=ROOT,capture_output=True,text=True)
 def test_demo_synthetic_labeled(self):
  r=self.run_cli("demo"); self.assertEqual(r.returncode,0,r.stderr)
  d=json.loads(r.stdout); self.assertTrue(d["demo"]); self.assertIn("synthetic",d["data_label"])
 def test_analyze_example(self):
  r=self.run_cli("analyze","examples/synthetic.json"); self.assertEqual(r.returncode,0,r.stderr)
  self.assertFalse(json.loads(r.stdout)["demo"])
 def test_missing_file_clean_error(self):
  r=self.run_cli("analyze","nope.json"); self.assertEqual(r.returncode,2); self.assertNotIn("Traceback",r.stderr)
 def test_secret_argv_refused_not_echoed(self):
  secret="sk-"+"A"*32; r=self.run_cli("analyze",secret)
  self.assertEqual(r.returncode,2); self.assertNotIn(secret,r.stdout+r.stderr)
 def test_secret_record_refused_not_echoed(self):
  import tempfile,os
  secret="ghp_"+"B"*30
  payload={"records":[{"id":"x","note":secret}],"alerts":[{"id":"x","note":secret}],"sources":[{"id":"x","note":secret}],"steps":[{"id":"x","note":secret}],"findings":[{"id":"x","note":secret}]}
  with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as f: json.dump(payload,f); path=f.name
  try:
   r=self.run_cli("analyze",path); self.assertNotIn(secret,r.stdout+r.stderr)
   self.assertGreaterEqual(json.loads(r.stdout)["refused_records"]["count"],1)
  finally: os.unlink(path)
 def test_no_banned_imports(self):
  banned=["import socket","import subprocess","urllib.request","import requests","eval(","exec("]
  for py in (ROOT/"incident_responder").glob("*.py"):
   src=py.read_text()
   for b in banned: self.assertNotIn(b,src,f"{b} in {py.name}")
 def test_draft_approval_gated(self):
  r=self.run_cli("demo"); self.assertTrue(json.loads(r.stdout)["draft"]["approval_gated"])

if __name__=='__main__': unittest.main()
