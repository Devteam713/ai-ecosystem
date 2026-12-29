import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unittest

from ti_researcher.core import analyze_payload, admiralty
def S(**kw):
 d={"id":"S1","name":"x","reliability":"B","credibility":2,"claims":[{"actor":"Alpha","ttp":"phishing"}]}; d.update(kw); return {"sources":[d]}
class T(unittest.TestCase):
 def test_admiralty_a1_top(self): self.assertEqual(admiralty("A",1)["score"],100)
 def test_admiralty_b2(self): self.assertEqual(admiralty("B",2),{"code":"B2","score":80,"label":"high"})
 def test_admiralty_f_unjudgeable(self): self.assertEqual(admiralty("F",1)["score"],"unavailable")
 def test_admiralty_6_unjudgeable(self): self.assertEqual(admiralty("A",6)["label"],"cannot be judged")
 def test_admiralty_missing(self): self.assertIsNone(admiralty(None,None))
 def test_ungraded_source_flagged(self):
  r=analyze_payload({"sources":[{"id":"S9","claims":[]}]}); self.assertEqual(r["coverage"]["ungraded_source_ids"],["S9"])
 def test_single_source_low_confidence(self):
  self.assertEqual(analyze_payload(S())["claims"][0]["confidence"],"low (single source)")
 def test_corroboration_raises_confidence(self):
  p={"sources":[dict(S()["sources"][0]),{"id":"S2","reliability":"A","credibility":1,"claims":[{"actor":"Alpha","ttp":"phishing"}]}]}
  c=analyze_payload(p)["claims"][0]; self.assertEqual(c["corroborating_sources"],2); self.assertEqual(c["confidence"],"medium")
 def test_three_sources_high(self):
  src=[{"id":f"S{i}","reliability":"B","credibility":2,"claims":[{"actor":"Alpha","ttp":"phishing"}]} for i in range(3)]
  self.assertEqual(analyze_payload({"sources":src})["claims"][0]["confidence"],"high")
 def test_case_insensitive_claim_merge(self):
  p={"sources":[{"id":"S1","reliability":"B","credibility":2,"claims":[{"actor":"ALPHA","ttp":"Phishing"}]},{"id":"S2","reliability":"B","credibility":2,"claims":[{"actor":"alpha","ttp":"phishing"}]}]}
  self.assertEqual(len(analyze_payload(p)["claims"]),1)
 def test_earliest_observed_kept(self):
  p={"sources":[{"id":"S1","reliability":"B","credibility":2,"claims":[{"actor":"A","ttp":"t","observed":"2026-11-01"}]},{"id":"S2","reliability":"B","credibility":2,"claims":[{"actor":"A","ttp":"t","observed":"2026-10-01"}]}]}
  self.assertEqual(analyze_payload(p)["claims"][0]["first_observed"],"2026-10-01")
 def test_brief_draft_gated(self): self.assertTrue(analyze_payload(S())["draft"]["approval_gated"])

import json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
class Common(unittest.TestCase):
 def run_cli(self,*args):
  return subprocess.run([sys.executable,"-m","ti_researcher",*args],cwd=ROOT,capture_output=True,text=True)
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
  for py in (ROOT/"ti_researcher").glob("*.py"):
   src=py.read_text()
   for b in banned: self.assertNotIn(b,src,f"{b} in {py.name}")
 def test_draft_approval_gated(self):
  r=self.run_cli("demo"); self.assertTrue(json.loads(r.stdout)["draft"]["approval_gated"])

if __name__=='__main__': unittest.main()
