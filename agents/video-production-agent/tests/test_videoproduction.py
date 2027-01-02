import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from videoproduction.cli import main
from videoproduction.core import Store, VideoError, build_script
from videoproduction.langchain_tools import TOOLS

def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err): code = main(argv)
    return code, out.getvalue(), err.getvalue()

class TestVideo(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.s=Store(Path(self.tmp.name)/"s.json")
    def tearDown(self): self.tmp.cleanup()
    def test_script_segments_and_duration(self):
        r=build_script("T",hook="one two three four",sections=["Head: five six seven"],call_to_action="go now")
        self.assertEqual(len(r["segments"]),3); self.assertEqual(len(r["shot_list"]),3)
        self.assertEqual(r["total_words"],9); self.assertFalse(r["published"])
        self.assertIn("130",r["assumption"])
    def test_script_requires_content(self):
        with self.assertRaises(VideoError): build_script("T")
        with self.assertRaises(VideoError): build_script("")
    def test_checklist_progress(self):
        run_=self.s.checklist_create("Vid")
        self.assertEqual(run_["progress"]["total"],14)
        r=self.s.checklist_check(run_["id"],"pre_production","script_locked")
        self.assertEqual(r["progress"]["done"],1); self.assertFalse(r["complete"])
    def test_checklist_unknown_item(self):
        run_=self.s.checklist_create("Vid")
        with self.assertRaises(VideoError): self.s.checklist_check(run_["id"],"nope","x")
    def test_publish_gate_happy_path_published_false(self):
        v=self.s.queue_add("Vid",platform="youtube")
        self.assertEqual(v["state"],"draft"); self.assertFalse(v["published"])
        v=self.s.queue_approve(v["id"],approved_by="Erik")
        v=self.s.queue_ready(v["id"])
        self.assertEqual(v["state"],"ready_to_publish"); self.assertFalse(v["published"])
        self.assertEqual(v["approved_by"],"Erik")
    def test_publish_gate_cannot_skip_or_anonymous(self):
        v=self.s.queue_add("Vid")
        with self.assertRaises(VideoError): self.s.queue_ready(v["id"])
        with self.assertRaises(VideoError): self.s.queue_approve(v["id"],approved_by="  ")
        self.assertEqual(self.s.queue_list()["queue"][0]["state"],"draft")
    def test_asset_register_rights_unavailable(self):
        a=self.s.asset_add("thumb.png","thumbnail")
        self.assertFalse(a["local_file_exists"]["available"])
        self.assertFalse(a["rights"]["available"])
        b=self.s.asset_add("real.txt","doc",location=__file__,rights="own")
        self.assertTrue(b["local_file_exists"]["value"])
        self.assertEqual(self.s.asset_list()["count"],2)
    def test_persistence(self):
        v=self.s.queue_add("Vid"); self.s.queue_approve(v["id"],"Erik")
        s2=Store(Path(self.tmp.name)/"s.json")
        self.assertEqual(s2.queue_list()["queue"][0]["state"],"approved")
    def test_cli_demo(self):
        code,out,_=run(["demo"]); self.assertEqual(code,0)
        d=json.loads(out); self.assertIn("SYNTHETIC",d["data_label"])
        self.assertFalse(d["published"]); self.assertEqual(d["publish_queue_item"]["state"],"ready_to_publish")
    def test_cli_gate_error_exit2(self):
        store=str(Path(self.tmp.name)/"s.json")
        code,out,_=run(["queue-add","--store",store,"--title","V"]); vid=json.loads(out)["id"]
        code,_,err=run(["queue-ready","--store",store,vid])
        self.assertEqual(code,2); self.assertIn("error:",err)
    def test_langchain_no_approve_upload_tool(self):
        names=[getattr(t,"name",getattr(t,"__name__","")) for t in TOOLS]
        self.assertEqual(len(TOOLS),4)
        self.assertFalse(any(k in n for n in names for k in ("approve","upload","publish")))
    def test_store_empty_object_graceful(self):
        p=Path(self.tmp.name)/"empty.json"; p.write_text("{}")
        s=Store(p)
        self.assertEqual(s.queue_list()["count"],0)
        self.assertEqual(s.checklist_list()["runs"],[])
        self.assertEqual(s.asset_list()["count"],0)
        self.assertEqual(s.queue_add("V")["id"],"vid-0001")
    def test_store_bad_schema_fails_closed_clean(self):
        p=Path(self.tmp.name)/"bad.json"
        for payload in ('[]','{"publish_queue": {}}','{"publish_queue": [1]}','{"next": {"vid": 0}}','not json'):
            p.write_text(payload)
            with self.assertRaises(VideoError): Store(p)
    def test_cli_empty_store_no_traceback(self):
        p=Path(self.tmp.name)/"empty.json"; p.write_text("{}")
        code,out,err=run(["queue-list","--store",str(p)])
        self.assertEqual(code,0); self.assertEqual(json.loads(out)["count"],0)
        self.assertNotIn("Traceback",err)
if __name__=="__main__": unittest.main()
