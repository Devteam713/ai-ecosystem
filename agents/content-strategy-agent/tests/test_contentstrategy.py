import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from contentstrategy.cli import main
from contentstrategy.core import Calendar, ContentError, inventory, load_rows, repurpose_plan, score_topics
from contentstrategy.langchain_tools import TOOLS

ROOT = Path(__file__).resolve().parent.parent
def write(tmp, name, text):
    p = Path(tmp)/name; p.write_text(text); return str(p)
def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err): code = main(argv)
    return code, out.getvalue(), err.getvalue()

class TestContent(unittest.TestCase):
    def test_scoring_math_and_rank(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t,"t.csv","title,audience_fit,effort,impact\nA,5,2,5\nB,3,1,3\n")
            r = score_topics(load_rows(f))
            self.assertEqual(r["topics"][0]["title"],"A"); self.assertEqual(r["topics"][0]["score"],4.8)
            self.assertEqual(r["topics"][1]["score"],3.4)
    def test_missing_inputs_unavailable_not_invented(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t,"t.csv","title,audience_fit,effort,impact\nA,,2,\n")
            r = score_topics(load_rows(f))
            self.assertEqual(r["topics"],[]); self.assertFalse(r["unavailable"][0]["available"])
    def test_out_of_range_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t,"t.csv","title,audience_fit,effort,impact\nA,9,2,5\n")
            with self.assertRaises(ContentError): score_topics(load_rows(f))
    def test_inventory_freshness(self):
        r = inventory(load_rows(ROOT/"examples/synthetic_inventory.csv"), as_of="2026-12-24")
        self.assertTrue(r["synthetic"])
        self.assertEqual(r["counts_by_freshness"],{"fresh":2,"aging":1,"stale":1,"unavailable":1})
        self.assertEqual(r["stale_titles"],["Synthetic stale FAQ"])
    def test_inventory_missing_views_unavailable(self):
        r = inventory(load_rows(ROOT/"examples/synthetic_inventory.csv"), as_of="2026-12-24")
        undated = [i for i in r["items"] if i["title"]=="Synthetic undated note"][0]
        self.assertFalse(undated["views"]["available"]); self.assertIsNone(undated["age_days"])
    def test_repurpose_plan(self):
        r = repurpose_plan("Guide","article")
        self.assertEqual(r["formats_planned"],8); self.assertFalse(r["published"])
        self.assertTrue(any(c["approval_required"] for c in r["checklist"]))
        self.assertEqual(repurpose_plan("G","article",["faq_entry"])["formats_planned"],7)
    def test_calendar_add_list_gap(self):
        with tempfile.TemporaryDirectory() as t:
            c = Calendar(Path(t)/"c.json")
            c.add("One","2026-12-28"); c.add("Two","2027-01-20")
            r = Calendar(Path(t)/"c.json").list()
            self.assertEqual(r["count"],2); self.assertEqual(len(r["gaps_over_14_days"]),1)
            self.assertFalse(r["published"])
    def test_calendar_no_published_state(self):
        with tempfile.TemporaryDirectory() as t:
            c = Calendar(Path(t)/"c.json"); e = c.add("One","2026-12-28")
            with self.assertRaises(ContentError): c.set_status(e["id"],"published")
            self.assertEqual(c.set_status(e["id"],"ready")["status"],"ready")
    def test_cli_demo_and_errors(self):
        code,out,_ = run(["demo"]); self.assertEqual(code,0)
        d=json.loads(out); self.assertIn("SYNTHETIC",d["data_label"])
        self.assertEqual(d["topic_scoring"]["topics"][0]["score"],4.8)
        code,_,err = run(["score-topics","/nope.csv"]); self.assertEqual(code,2); self.assertIn("error:",err)
    def test_cli_calendar_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            cal=str(Path(t)/"c.json")
            code,out,_=run(["calendar-add","--calendar",cal,"--title","X","--date","2026-12-28"])
            self.assertEqual(code,0); self.assertFalse(json.loads(out)["published"])
            code,out,_=run(["calendar-list","--calendar",cal]); self.assertEqual(json.loads(out)["count"],1)
    def test_langchain_tools_no_publish(self):
        names=[getattr(t,"name",getattr(t,"__name__","")) for t in TOOLS]
        self.assertEqual(len(TOOLS),4)
        self.assertFalse(any("publish" in n or "post" in n for n in names))
if __name__=="__main__": unittest.main()
