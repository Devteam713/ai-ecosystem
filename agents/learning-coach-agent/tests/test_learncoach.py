import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from learncoach.cli import main
from learncoach.plans import add_plan, add_session, plan_summary
from learncoach.progress import progress_report, skill_gaps
from learncoach.quiz import generate_quiz
from learncoach.srs import add_card, due_cards, new_card, review_card, review_in_store
from learncoach.store import LearnError
def empty(): return {"plans":[],"cards":[],"log":[]}
class TestPlans(unittest.TestCase):
    def test_plan_and_sessions(self):
        s=empty(); add_plan(s,{"name":"P","topics":["A","B"],"target_date":"2027-01-31"})
        add_session(s,"P",{"date":"2026-12-24","topic":"A","minutes":45,"done":True})
        summ=plan_summary(s["plans"][0],"2026-12-24")
        self.assertEqual(summ["days_until_target"],38); self.assertEqual(summ["minutes_done"],45)
        with self.assertRaises(LearnError): add_plan(s,{"name":"P"})
        with self.assertRaises(LearnError): add_session(s,"nope",{})
    def test_no_target_unavailable(self):
        s=empty(); add_plan(s,{"name":"P","topics":[]})
        self.assertIsNone(plan_summary(s["plans"][0])["days_until_target"])
class TestSM2(unittest.TestCase):
    def test_interval_progression(self):
        c=new_card("C1","front","back","2026-01-01")
        c=review_card(c,5,"2026-01-01"); self.assertEqual((c["interval_days"],c["due"]),(1,"2026-01-02"))
        c=review_card(c,5,"2026-01-02"); self.assertEqual(c["interval_days"],6)
        c=review_card(c,5,"2026-01-08"); self.assertEqual(c["interval_days"],16)  # round(6*2.7)
        self.assertGreater(c["ease"],2.5)
    def test_lapse_resets_and_ease_floor(self):
        c=new_card("C1","f","b","2026-01-01"); c=review_card(c,5,"2026-01-01"); c=review_card(c,5,"2026-01-02")
        c=review_card(c,1,"2026-01-08"); self.assertEqual((c["repetitions"],c["interval_days"]),(0,1))
        for _ in range(20): c=review_card(c,0,"2026-01-09")
        self.assertEqual(c["ease"],1.3)
        with self.assertRaises(LearnError): review_card(c,6)
    def test_due_list(self):
        s=empty(); add_card(s,new_card("C1","f","b","2026-01-01"))
        add_card(s,{**new_card("C2","f","b","2026-01-01"),"due":"2027-01-01"})
        r=due_cards(s["cards"],"2026-01-01"); self.assertEqual([c["id"] for c in r["due"]],["C1"])
        review_in_store(s,"C1",4,"2026-01-01"); self.assertEqual(s["cards"][0]["due"],"2026-01-02")
class TestQuizProgressGaps(unittest.TestCase):
    def test_quiz_heuristics_labeled(self):
        notes="Alpha: the first sample term here.\nBeta: the second sample term here.\nAlpha appears in this longer sample sentence."
        r=generate_quiz(notes)
        types=[q["type"] for q in r["questions"]]; self.assertEqual(types.count("definition"),2)
        self.assertIn("cloze",types); self.assertTrue(all("heuristic" in q["source"] for q in r["questions"]))
    def test_quiz_no_definitions_unavailable(self):
        r=generate_quiz("just some prose without structure at all here")
        self.assertEqual(r["count"],0); self.assertIn("unavailable",r["note"])
    def test_progress_retention_streak(self):
        log=[{"date":"2026-12-20","reviewed":20,"correct":15},{"date":"2026-12-22","reviewed":25,"correct":20},
             {"date":"2026-12-23","reviewed":30,"correct":24},{"date":"2026-12-24","reviewed":25,"correct":22}]
        r=progress_report(log); self.assertEqual(r["retention_pct"],81.0); self.assertEqual(r["streak_days"],3)
        self.assertFalse(progress_report([])["available"])
    def test_skill_gaps(self):
        r=skill_gaps([{"skill":"A","current":2,"target":4,"priority":5},{"skill":"B","current":3,"target":4,"priority":2},{"skill":"C"}])
        self.assertEqual(r["skills"][0]["skill"],"A"); self.assertEqual(r["skills"][0]["priority_score"],10.0)
        self.assertIsNone(r["skills"][-1]["gap"])
class TestCliDemoTools(unittest.TestCase):
    def run_cli(self,argv):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): code=main(argv)
        return code,out.getvalue(),err.getvalue()
    def test_cli_flow(self):
        with tempfile.TemporaryDirectory() as t:
            store=str(Path(t)/"s.json")
            self.assertEqual(self.run_cli(["add-plan","--store",store,"--name","P","--topics","A,B","--target-date","2027-01-31"])[0],0)
            self.run_cli(["add-card","--store",store,"--id","C1","--front","q","--back","a","--today","2026-12-24"])
            code,out,_=self.run_cli(["due","--store",store,"--as-of","2026-12-24"]); self.assertEqual(json.loads(out)["due_count"],1)
            code,out,_=self.run_cli(["review","--store",store,"--id","C1","--grade","5","--today","2026-12-24"])
            self.assertEqual(json.loads(out)["due"],"2026-12-25")
            notes=Path(t)/"n.txt"; notes.write_text("Alpha: the first sample term here.")
            code,out,_=self.run_cli(["quiz",str(notes)]); self.assertEqual(json.loads(out)["count"],1)
            code,_,err=self.run_cli(["quiz",str(Path(t)/"missing.txt")]); self.assertEqual(code,2)
    def test_demo_synthetic(self):
        code,out,_=self.run_cli(["demo"]); d=json.loads(out)
        self.assertIn("SYNTHETIC",d["data_label"]); self.assertEqual(d["progress"]["retention_pct"],81.0)
        self.assertEqual(d["due_as_of_2026-12-24"]["due_count"],2)
        self.assertEqual(d["quiz_from_synthetic_notes"]["count"],5)
    def test_langchain_tools_plain(self):
        from learncoach.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS),4); self.assertIn("no curriculum",SYSTEM_PROMPT.lower())
if __name__=="__main__": unittest.main()
