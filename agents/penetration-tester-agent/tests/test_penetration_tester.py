import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unittest

from penetration_tester.core import analyze_payload
BASE={"as_of":"2026-12-27","roe":{"authorized":True,"scope":["app.example.com"],"approver":"Erik","window_start":"2026-12-20","window_end":"2027-01-10"},"checklist":[],"findings":[]}
class T(unittest.TestCase):
 def test_gate_proceed(self): self.assertEqual(analyze_payload(BASE)["roe_gate"]["verdict"],"proceed")
 def test_missing_roe_blocked(self): self.assertEqual(analyze_payload({})["roe_gate"]["verdict"],"blocked")
 def test_unauthorized_blocked(self):
  p=dict(BASE,roe=dict(BASE["roe"],authorized=False)); self.assertIn("authorization_not_granted",analyze_payload(p)["roe_gate"]["reasons"])
 def test_expired_window_blocked(self):
  p=dict(BASE,roe=dict(BASE["roe"],window_end="2026-12-01")); self.assertIn("window_expired",analyze_payload(p)["roe_gate"]["reasons"])
 def test_missing_scope_blocked(self):
  p=dict(BASE,roe=dict(BASE["roe"],scope=[])); self.assertEqual(analyze_payload(p)["roe_gate"]["verdict"],"blocked")
 def test_completion_excludes_na(self):
  p=dict(BASE,checklist=[{"id":"1","status":"done","evidence_ref":"e"},{"id":"2","status":"pending"},{"id":"3","status":"not_applicable"}])
  self.assertEqual(analyze_payload(p)["checklist"]["completion_pct"],50.0)
 def test_done_without_evidence_flagged(self):
  p=dict(BASE,checklist=[{"id":"C9","status":"done"}]); self.assertEqual(analyze_payload(p)["checklist"]["done_without_evidence_ref"],["C9"])
 def test_out_of_scope_finding_blocks(self):
  p=dict(BASE,findings=[{"id":"F9","severity":"high","target":"other.example.org","status":"validated"}])
  r=analyze_payload(p); self.assertEqual(r["roe_gate"]["verdict"],"blocked"); self.assertEqual(r["findings"]["out_of_scope_ids"],["F9"])
 def test_subdomain_in_scope(self):
  p=dict(BASE,findings=[{"id":"F1","severity":"low","target":"api.app.example.com","status":"validated"}])
  self.assertEqual(analyze_payload(p)["findings"]["validated_risk_score"],5)
 def test_retest_queue(self):
  p=dict(BASE,findings=[{"id":"F2","severity":"low","target":"app.example.com","status":"fix_claimed"}])
  self.assertEqual(len(analyze_payload(p)["findings"]["retest_queue"]),1)
 def test_unvalidated_not_scored(self):
  p=dict(BASE,findings=[{"id":"F3","severity":"critical","target":"app.example.com","status":"open"}])
  self.assertEqual(analyze_payload(p)["findings"]["validated_risk_score"],0)
 def test_offensive_field_refused(self):
  p=dict(BASE,findings=[{"id":"F4","severity":"high","target":"app.example.com","status":"validated","payload":"x"}])
  r=analyze_payload(p); self.assertEqual(r["findings"]["total"],0); self.assertIn("offensive_content_field",r["refused_records"]["categories"])

import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
class Common(unittest.TestCase):
 def run_cli(self,*args):
  return subprocess.run([sys.executable,"-m","penetration_tester",*args],cwd=ROOT,capture_output=True,text=True)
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
  for py in (ROOT/"penetration_tester").glob("*.py"):
   src=py.read_text()
   for b in banned: self.assertNotIn(b,src,f"{b} in {py.name}")
 def test_draft_approval_gated(self):
  r=self.run_cli("demo"); self.assertTrue(json.loads(r.stdout)["draft"]["approval_gated"])

if __name__=='__main__': unittest.main()
