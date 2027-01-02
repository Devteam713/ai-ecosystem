import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from podcastagent.cli import main
from podcastagent.core import PUBLISH_CHECKLIST, PodcastError, Store, mask_email, mask_phone, plan_episode, redact_secrets, show_notes
from podcastagent.langchain_tools import TOOLS
ROOT=Path(__file__).resolve().parent.parent
def run(argv):
    out,err=io.StringIO(),io.StringIO()
    with redirect_stdout(out),redirect_stderr(err): code=main(argv)
    return code,out.getvalue(),err.getvalue()

class TestPodcast(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.s=Store(Path(self.tmp.name)/"s.json")
    def tearDown(self): self.tmp.cleanup()
    def test_plan_allocation(self):
        r=plan_episode("Ep",segments=["intro","main","closing"],target_minutes=20)
        self.assertEqual([x["planned_minutes"] for x in r["rundown"]],[5.0,10.0,5.0])
        self.assertFalse(r["published"])
    def test_plan_missing_topic_unavailable(self):
        r=plan_episode("Ep")
        self.assertFalse(r["topic"]["available"]); self.assertEqual(len(r["rundown"]),3)
    def test_show_notes_extractive(self):
        text=(ROOT/"examples/synthetic_outline.txt").read_text()
        r=show_notes("Ep",text)
        self.assertEqual(len(r["chapters"]),4); self.assertEqual(r["chapters"][1]["timestamp"],"05:30")
        self.assertEqual(r["links_found_in_supplied_text"],["https://example.invalid/synthetic"])
    def test_show_notes_empty_refused(self):
        with self.assertRaises(PodcastError): show_notes("Ep","  ")
    def test_masking(self):
        self.assertEqual(mask_email("alice@example.com"),"a***@example.com")
        self.assertEqual(mask_phone("555-010-1234"),"***1234")
    def test_guest_pii_never_in_output(self):
        g=self.s.guest_add("Guest",email="alice@example.com",phone="555-010-1234")
        blob=json.dumps(self.s.guest_list())
        self.assertNotIn("alice@example.com",blob); self.assertNotIn("555-010-1234",blob)
        self.assertEqual(g["email_masked"],"a***@example.com")
    def test_publish_gate_requires_checklist_and_approver(self):
        e=self.s.episode_add("Ep")
        with self.assertRaises(PodcastError): self.s.episode_approve(e["id"],"Erik")
        for item in PUBLISH_CHECKLIST: self.s.episode_check(e["id"],item)
        with self.assertRaises(PodcastError): self.s.episode_approve(e["id"]," ")
        with self.assertRaises(PodcastError): self.s.episode_ready(e["id"])
        self.s.episode_approve(e["id"],"Erik")
        ready=self.s.episode_ready(e["id"])
        self.assertEqual(ready["state"],"ready_to_publish"); self.assertFalse(ready["published"])
    def test_guest_status_flow(self):
        g=self.s.guest_add("G")
        self.assertEqual(self.s.guest_status(g["id"],"invited")["status"],"invited")
        with self.assertRaises(PodcastError): self.s.guest_status(g["id"],"bogus")
    def test_episode_unknown_guest_rejected(self):
        with self.assertRaises(PodcastError): self.s.episode_add("Ep",guest_id="guest-9999")
    def test_cli_demo(self):
        code,out,_=run(["demo"]); self.assertEqual(code,0)
        d=json.loads(out); self.assertIn("SYNTHETIC",d["data_label"]); self.assertFalse(d["published"])
        self.assertNotIn("guest@example.invalid",out)
    def test_langchain_no_publish_tool(self):
        names=[getattr(t,"name",getattr(t,"__name__","")) for t in TOOLS]
        self.assertEqual(len(TOOLS),4)
        self.assertFalse(any(k in n for n in names for k in ("approve","publish","upload")))
    def test_show_notes_redacts_secret_shaped(self):
        fake="sk-"+"A"*24
        text="# Launch\n00:00 intro api_key="+fake+"\nsee https://user:passw0rdvalue@example.invalid/x Bearer "+"B"*20
        r=show_notes("Ep "+fake,text)
        blob=json.dumps(r)
        self.assertNotIn(fake,blob); self.assertNotIn("passw0rdvalue",blob)
        self.assertGreaterEqual(r["secret_redactions"],3)
        self.assertIn("[REDACTED]",blob)
    def test_redact_secrets_keeps_normal_text(self):
        out,n=redact_secrets("token economy episode about secret recipes")
        self.assertEqual((out,n),("token economy episode about secret recipes",0))
    def test_store_empty_object_graceful_and_bad_type_fails_closed(self):
        p=Path(self.tmp.name)/"empty.json"; p.write_text("{}")
        self.assertEqual(Store(p).guest_list()["count"],0)
        p.write_text('{"guests": "nope"}')
        with self.assertRaises(PodcastError): Store(p)
if __name__=="__main__": unittest.main()
