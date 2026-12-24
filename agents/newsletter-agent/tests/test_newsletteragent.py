import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from newsletteragent.cli import main
from newsletteragent.core import NewsletterError, Store, build_issue, list_hygiene, load_csv, subscriber_analytics
from newsletteragent.langchain_tools import TOOLS
ROOT=Path(__file__).resolve().parent.parent
def run(argv):
    out,err=io.StringIO(),io.StringIO()
    with redirect_stdout(out),redirect_stderr(err): code=main(argv)
    return code,out.getvalue(),err.getvalue()
def write(tmp,name,text):
    p=Path(tmp)/name; p.write_text(text); return str(p)

class TestNewsletter(unittest.TestCase):
    def test_build_issue(self):
        r=build_issue("Subj",[{"heading":"Lead","body":"hello world https://example.invalid/x"}])
        self.assertEqual(r["section_count"],1); self.assertFalse(r["sent"])
        self.assertIn("hello world",r["preheader"])
    def test_build_issue_requires_subject_and_sections(self):
        with self.assertRaises(NewsletterError): build_issue("",["H: body"])
        with self.assertRaises(NewsletterError): build_issue("S",[])
    def test_analytics_growth_and_rates(self):
        r=subscriber_analytics(load_csv(ROOT/"examples/synthetic_snapshots.csv"))
        self.assertTrue(r["synthetic"]); self.assertEqual(r["net_growth"],250)
        self.assertEqual(r["growth_pct"],25.0); self.assertEqual(r["open_rate"]["value_pct"],30.73)
        self.assertEqual(r["click_rate"]["value_pct"],5.39)
    def test_analytics_missing_rates_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            f=write(t,"s.csv","date,subscribers\n2026-10-01,100\n2026-11-01,120\n")
            r=subscriber_analytics(load_csv(f))
            self.assertEqual(r["net_growth"],20)
            self.assertFalse(r["open_rate"]["available"]); self.assertFalse(r["click_rate"]["available"])
    def test_analytics_no_subscriber_rows_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            f=write(t,"s.csv","date,opens\n2026-10-01,10\n")
            self.assertFalse(subscriber_analytics(load_csv(f))["available"])
    def test_hygiene_flags_and_masking(self):
        r=list_hygiene(load_csv(ROOT/"examples/synthetic_subscribers.csv"),as_of="2026-12-24")
        self.assertEqual(r["rows"],8); self.assertEqual(r["unique_emails"],7)
        self.assertEqual(r["flag_counts"]["duplicate"],1)
        self.assertEqual(r["flag_counts"]["invalid_format"],1)
        self.assertNotIn("alice@example.invalid",json.dumps(r))
    def test_hygiene_inactivity_unavailable_without_field(self):
        with tempfile.TemporaryDirectory() as t:
            f=write(t,"l.csv","email,status\na@example.com,subscribed\n")
            r=list_hygiene(load_csv(f),as_of="2026-12-24")
            self.assertFalse(r["inactivity_check"]["available"]); self.assertEqual(r["flagged_count"],0)
    def test_send_gate(self):
        with tempfile.TemporaryDirectory() as t:
            s=Store(Path(t)/"s.json")
            i=s.issue_add("Subj",["Lead: body text"])
            with self.assertRaises(NewsletterError): s.issue_ready(i["id"])
            with self.assertRaises(NewsletterError): s.issue_approve(i["id"]," ")
            s.issue_approve(i["id"],"Erik"); ready=s.issue_ready(i["id"])
            self.assertEqual(ready["state"],"ready_to_send"); self.assertFalse(ready["sent"])
            self.assertFalse(Store(Path(t)/"s.json").issue_list()["sent"])
    def test_cli_demo(self):
        code,out,_=run(["demo"]); self.assertEqual(code,0)
        d=json.loads(out); self.assertIn("SYNTHETIC",d["data_label"]); self.assertFalse(d["sent"])
        self.assertEqual(d["analytics"]["net_growth"],250)
    def test_cli_analytics_and_error(self):
        code,out,_=run(["analytics",str(ROOT/"examples/synthetic_snapshots.csv")])
        self.assertEqual(code,0); self.assertEqual(json.loads(out)["growth_pct"],25.0)
        code,_,err=run(["analytics","/nope.csv"]); self.assertEqual(code,2)
    def test_langchain_no_send_tool(self):
        names=[getattr(t,"name",getattr(t,"__name__","")) for t in TOOLS]
        self.assertEqual(len(TOOLS),4)
        self.assertFalse(any(k in n for n in names for k in ("approve","send")))
if __name__=="__main__": unittest.main()
