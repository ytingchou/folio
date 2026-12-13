import os
import tempfile
import time
import unittest
from pathlib import Path
from folio.organizer import scan, execute, undo, destination

class OrganizerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.inbox=self.base/"Desktop";self.inbox.mkdir()
        self.root=self.base/"Library"
        self.history=self.base/"History"

    def file(self,name,data="demo",age=15):
        p=self.inbox/name
        p.write_text(data)
        timestamp=time.time()-age*86400
        os.utime(p,(timestamp,timestamp))
        return p

    def test_classification_and_protection(self):
        self.file("meeting-2026.txt")
        self.file("app.log")
        self.file("passwords.txt")
        self.file("帳密.md")
        p=self.file("random.txt")
        self.file("today.log",age=0)
        (self.inbox/"project").mkdir()
        rows,_=scan(self.inbox,[p])
        by={x.path.name:x for x in rows}
        self.assertEqual(by["meeting-2026.txt"].category,"Meetings")
        self.assertFalse(by["meeting-2026.txt"].confident)
        self.assertEqual(by["app.log"].category,"Logs")
        self.assertTrue(by["app.log"].confident)
        self.assertTrue(by["today.log"].recent)
        for name in ("passwords.txt","帳密.md","random.txt","project"):
            self.assertTrue(by[name].hold)
        self.assertFalse(any(x.checked for x in rows))

    def test_move_undo_and_collision(self):
        p=self.file("meeting.txt","hello")
        rows,_=scan(self.inbox)
        row=rows[0];row.checked=True
        dst=destination(self.root,row)
        j,b=execute(self.root,self.inbox,rows,self.history)
        self.assertEqual(b["records"][0]["status"],"moved")
        self.assertFalse(p.exists())
        self.assertEqual(dst.read_text(),"hello")
        b=undo(j)
        self.assertEqual(b["records"][0]["status"],"undone")
        self.assertEqual(p.read_text(),"hello")
        self.assertFalse(dst.exists())
        dst.parent.mkdir(parents=True,exist_ok=True);dst.write_text("existing")
        rows,_=scan(self.inbox);rows[0].checked=True
        j,b=execute(self.root,self.inbox,rows,self.history)
        self.assertEqual(b["records"][0]["status"],"failed")
        self.assertEqual(dst.read_text(),"existing")
        self.assertEqual(p.read_text(),"hello")

    def test_changed_file_and_protected(self):
        p=self.file("work.log")
        rows,_=scan(self.inbox);rows[0].checked=True
        p.write_text("new")
        _,b=execute(self.root,self.inbox,rows,self.history)
        self.assertEqual(b["records"][0]["status"],"failed")
        self.assertTrue(p.exists())
        p=self.file("credentials.txt")
        row=next(i for i in scan(self.inbox)[0] if i.path==p)
        row.checked=True
        with self.assertRaises(ValueError):
            execute(self.root,self.inbox,[row],self.history)
        self.assertTrue(p.exists())

    def test_undo_edited_destination(self):
        p=self.file("app.log")
        rows,_=scan(self.inbox);rows[0].checked=True
        j,b=execute(self.root,self.inbox,rows,self.history)
        dst=Path(b["records"][0]["destination"]);dst.write_text("changed")
        b=undo(j)
        self.assertEqual(b["records"][0]["status"],"moved")
        self.assertFalse(p.exists())
        self.assertEqual(dst.read_text(),"changed")
