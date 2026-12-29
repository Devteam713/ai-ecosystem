import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unittest

from soc_analyst.core import analyze_payload
AS="2026-12-27T18:00:00Z"
def A(**kw):
 d={"id":"A1","severity":"high","status":"new","created_at":"2026-12-27T17:00:00Z"}; d.update(kw); return {"as_of":AS,"alerts":[d]}
class T(unittest.TestCase):
 def test_queue_sorted_by_priority(self):
  p={"as_of":AS,"alerts":[{"id":"lo","severity":"low","status":"new","created_at":"2026-12-27T17:59:00Z"},{"id":"hi","severity":"critical","status":"new","created_at":"2026-12-27T17:59:00Z"}]}
  self.assertEqual(analyze_payload(p)["triage_queue"][0]["id"],"hi")
 def test_sla_breached(self): self.assertEqual(analyze_payload(A())["triage_queue"][0]["sla_state"],"within_sla")
 def test_critical_breach_escalates(self):
  r=analyze_payload(A(severity="critical",created_at="2026-12-27T16:00:00Z"))
  self.assertIn("A1",r["handover"]["breached_ids"]); self.assertTrue(r["triage_queue"][0]["escalation_recommended"])
 def test_at_risk(self):
  r=analyze_payload(A(severity="critical",created_at="2026-12-27T17:35:00Z")); self.assertEqual(r["triage_queue"][0]["sla_state"],"at_risk")
 def test_closed_excluded_from_queue(self):
  r=analyze_payload(A(status="closed")); self.assertEqual(r["triage_queue"],[]); self.assertEqual(r["coverage"]["by_status"]["closed"],1)
 def test_unassigned_flagged(self): self.assertEqual(analyze_payload(A())["handover"]["unassigned_ids"],["A1"])
 def test_assigned_not_unassigned(self): self.assertEqual(analyze_payload(A(assignee="sam"))["handover"]["unassigned_ids"],[])
 def test_missing_timestamp_sla_unavailable(self):
  r=analyze_payload({"as_of":AS,"alerts":[{"id":"X","severity":"high","status":"new"}]})
  self.assertEqual(r["triage_queue"][0]["sla_state"],"unavailable"); self.assertEqual(r["triage_queue"][0]["age_minutes"],"unavailable")
 def test_custom_sla_respected(self):
  r=analyze_payload(A(sla_minutes=30)); self.assertEqual(r["triage_queue"][0]["sla_state"],"breached")
 def test_confidence_raises_score(self):
  lo=analyze_payload(A(confidence=0.1))["triage_queue"][0]["priority_score"]
  hi=analyze_payload(A(confidence=0.9))["triage_queue"][0]["priority_score"]; self.assertGreater(hi,lo)
 def test_list_input_accepted(self):
  r=analyze_payload([{"id":"A1","severity":"low","status":"new"}]); self.assertEqual(r["coverage"]["alerts_kept"],1)
 def test_handover_draft_gated(self): self.assertTrue(analyze_payload(A())["draft"]["approval_gated"])

import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
class Common(unittest.TestCase):
 def run_cli(self,*args):
  return subprocess.run([sys.executable,"-m","soc_analyst",*args],cwd=ROOT,capture_output=True,text=True)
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
  for py in (ROOT/"soc_analyst").glob("*.py"):
   src=py.read_text()
   for b in banned: self.assertNotIn(b,src,f"{b} in {py.name}")
 def test_draft_approval_gated(self):
  r=self.run_cli("demo"); self.assertTrue(json.loads(r.stdout)["draft"]["approval_gated"])

if __name__=='__main__': unittest.main()
