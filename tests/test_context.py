from pathlib import Path
from tempfile import TemporaryDirectory
import unittest,os,time
from folio.state import fresh,validate,workspace,tab
from folio import context as c

class ContextTests(unittest.TestCase):
    def test_lens_intent_focus_relation_and_snapshot(self):
        with TemporaryDirectory() as d:
            p=Path(d);a=p/"Report.txt";b=p/"Test.log";a.write_text("demo");b.write_text("demo")
            s=validate(fresh());w=s["Workspaces"][0];other=workspace("Other",d);s["Workspaces"].append(other)
            ctx=s["Context"];x=c.add(ctx,w["Id"],a);y=c.add(ctx,w["Id"],b)
            self.assertEqual(c.add(ctx,other["Id"],a),x);self.assertEqual(len(ctx["files"]),2)
            c.update(ctx,x,"Waiting","Review","Compare","Future note","2020-01-01","QA")
            self.assertEqual(c.due_records(ctx)[0][0],x)
            c.relation(ctx,x,y,"validates")
            c.set_focus(ctx,w["Id"],[x,y]);self.assertEqual(ctx["focus"][w["Id"]],[x,y])
            snap=c.snapshot(ctx,w,"Before")
            self.assertIsNone(c.snapshot(ctx,w,"Automatic",True))
            w["Tabs"].append(tab(d));self.assertEqual(c.diff_snapshot(snap,w,ctx)["current_tabs"],2)
            new=c.restore(ctx,s,snap,False)
            self.assertEqual(ctx["lenses"][new],[x,y]);self.assertEqual(ctx["focus"][new],[x,y])
            self.assertEqual(len(s["Workspaces"][-1]["Tabs"]),1)
            validate(s);self.assertTrue(a.exists() and b.exists())

    def test_protection_and_family_candidates(self):
        with TemporaryDirectory() as d:
            p=Path(d)
            for name in ["Report_v1.xlsx","Report_final_v2.xlsx","credentials.txt","report_20261201.pdf"]:
                (p/name).write_text("demo")
            s=validate(fresh());ctx=s["Context"]
            with self.assertRaises(ValueError):c.add(ctx,s["Workspaces"][0]["Id"],p/"credentials.txt")
            r=c.radar(p)
            self.assertEqual(r["protected"],1)
            self.assertEqual(len(r["families"]["report"]),3)
            self.assertEqual(len(ctx["files"]),0)
