import tempfile
import unittest
from pathlib import Path
from folio.living import DocumentStore, infer, next_date, render_name, bump_version

class LivingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.store=DocumentStore(self.root/"session.json")
    def file(self,name,data=b"example"):
        p=self.root/name;p.write_bytes(data);return p
    def test_versions_and_review(self):
        src=self.file("Proposal_20261211_v1.3.pptx")
        name,stamp,ver=infer(src);self.assertEqual((name,stamp,ver),("Proposal","2026-12-11","v1.3"))
        fid,did=self.store.create_family(src,name,"{name}_{date}_{version}","Version only",7,stamp,ver)
        plan=self.store.plan_version(did,"Minor","2026-12-13")
        self.assertEqual(Path(plan["destination"]).name,"Proposal_20261213_v1.4.pptx")
        copy=self.store.copy(plan,"Review feedback")
        self.assertEqual(src.read_bytes(),b"example")
        self.assertEqual(Path(copy["path"]).read_bytes(),src.read_bytes())
        self.assertEqual(copy["parent_id"],did)
        self.store.set_review(copy["id"],"Approved","Approved by reviewer")
        self.assertEqual(self.store.document(copy["id"])["status"],"Approved")
        self.assertEqual(self.store.events(copy["id"])[0]["kind"],"Review")
        older_branch=self.store.plan_version(did,"Minor","2026-12-14")
        self.assertEqual(older_branch["version"],"v1.5")
        reopened=DocumentStore(self.root/"session.json")
        self.assertEqual(len(reopened.documents(fid)),2)

    def test_weekly_occurrences_and_versions(self):
        p=self.file("Weekly_20261207_v1.2.pptx",b"last meeting")
        fid,did=self.store.create_family(p,"Weekly","{name}_{date}_{version}","Weekly",7,"2026-12-07","v1.2")
        plan=self.store.plan_occurrence(fid)
        self.assertEqual(plan["occurrence"],"2026-12-14")
        nxt=self.store.copy(plan)
        self.assertEqual(Path(nxt["path"]).name,"Weekly_20261214_v1.0.pptx")
        ver=self.store.copy(self.store.plan_version(nxt["id"],"Minor","2026-12-14"))
        self.assertEqual(ver["occurrence"],"2026-12-14")
        self.assertEqual(ver["version"],"v1.1")
        self.assertEqual(self.store.plan_occurrence(fid)["occurrence"],"2026-12-21")
        self.assertEqual(next_date("2026-01-31","Monthly",7,31),"2026-02-28")
        self.assertEqual(next_date("2026-02-28","Monthly",7,31),"2026-03-31")
        self.assertEqual(next_date("2026-12-31","Custom days",3),"2027-01-03")

    def test_collision_and_protected(self):
        p=self.file("Proposal_v1.0.pptx")
        fid,did=self.store.create_family(p,"Proposal","{name}_{version}","Version only",7,"2026-12-13","v1.0")
        plan=self.store.plan_version(did,"Minor","2026-12-13")
        dst=self.file("Proposal_v1.1.pptx",b"existing")
        with self.assertRaises(ValueError):self.store.copy(plan)
        self.assertEqual(dst.read_bytes(),b"existing")
        self.assertEqual(p.read_bytes(),b"example")
        protected=self.file("credentials.txt")
        with self.assertRaises(ValueError):self.store.create_family(protected,"Private","{name}_{version}","Version only",7,"2026-12-13","v1.0")
        with self.assertRaises(ValueError):render_name("../{name}","Demo","2026-12-13","v1.0","Draft",".pptx")
        with self.assertRaises(ValueError):render_name("{name.__class__}","Demo","2026-12-13","v1.0","Draft",".pptx")
        self.assertEqual(bump_version("v1.2.3","Patch"),"v1.2.4")
        self.assertEqual(render_name("{name}_{week_year}_W{week}","Weekly","2027-01-01","v1.0","Draft",".pptx"),"Weekly_2026_W53.pptx")

    def test_register_existing_and_relink(self):
        first=self.file("Report_v1.0.docx")
        second=self.file("Report_v1.1.docx")
        fid,did=self.store.create_family(first,"Report","{name}_{version}","Version only",7,"2026-12-13","v1.0")
        secondid=self.store.register(fid,second,"2026-12-12","v1.1")
        self.assertEqual(self.store.latest(fid)["id"],secondid)
        target=self.root/"Moved_v1.1.docx";second.rename(target)
        self.store.relink(secondid,target)
        self.assertEqual(Path(self.store.document(secondid)["path"]),target)
