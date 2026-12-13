from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from folio.state import fresh,validate,atomic_write
from folio import context as c
from folio.backup import bundle,import_backup,workspace_bundle
from folio.living import DocumentStore
from folio.organizer import settings_path

class BackupTests(unittest.TestCase):
    def test_full_roundtrip_and_capture(self):
        with TemporaryDirectory() as d:
            p=Path(d);a=p/"a";b=p/"b";a.mkdir();b.mkdir()
            ap=a/"session.json";bp=b/"session.json"
            file=p/"report.pptx";file.write_bytes(b"unchanged")
            state=validate(fresh());w=state["Workspaces"][0];fid=c.add(state["Context"],w["Id"],file)
            c.update(state["Context"],fid,"Active","Why","Next","Memo","2026-12-20","tag")
            snap=c.snapshot(state["Context"],w,"Capture")
            store=DocumentStore(ap)
            family,did=store.create_family(file,"Report","{name}_{version}","Version only",7,"2026-12-13","v1.0")
            store.set_review(did,"Approved","demo")
            atomic_write(settings_path(ap),{"root":str(p/"Library"),"protected":[],"choices":{}})
            (a/"organizer-history").mkdir()
            atomic_write(a/"organizer-history"/"demo.json",{"version":1,"root":str(p/"Library"),"records":[{"source":str(file),"destination":str(p/"copy.pptx"),"size":1,"mtime_ns":1,"status":"moved","sha256":"0"*64}]})
            backup=bundle(state,ap)
            imported,recovery=import_backup(validate(fresh()),bp,backup)
            self.assertTrue(recovery.exists())
            self.assertEqual(imported["Context"]["files"][fid]["memo"],"Memo")
            self.assertEqual(DocumentStore(bp).document(did)["status"],"Approved")
            self.assertEqual(len(list((b/"organizer-history").glob("imported-*.json"))),1)
            self.assertEqual(file.read_bytes(),b"unchanged")
            cap=workspace_bundle(state,snap)
            merged,_=import_backup(imported,bp,cap,"workspace")
            self.assertEqual(len(merged["Workspaces"]),2)
            self.assertEqual(len(merged["Context"]["files"]),1)
            self.assertEqual(len(merged["Context"]["lenses"][merged["Workspaces"][-1]["Id"]]),1)

    def test_reject_invalid_backup(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"session.json";s=validate(fresh())
            invalid=bundle(s,p);invalid["data"]["living"]["documents"].append({"id":1})
            with self.assertRaises(ValueError):import_backup(s,p,invalid)
            self.assertFalse(p.exists())
