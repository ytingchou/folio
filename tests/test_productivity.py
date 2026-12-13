import tempfile, unittest, os
from pathlib import Path
from folio.productivity import rename_plan,transact,undo,collection_scan,remap,validate_tools
from folio.state import fresh,validate
from folio.coach import search

class ProductivityTests(unittest.TestCase):
    def test_rename_and_undo(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"Report.txt";a.write_text("demo")
            plans=rename_plan([a],"2026_","","","",True)
            b=plans[0][1]
            j,batch=transact(root/"session.json",plans)
            self.assertEqual(batch["records"][0]["status"],"moved")
            self.assertFalse(a.exists());self.assertEqual(b.read_text(),"demo")
            result=undo(root/"session.json",j)
            self.assertEqual(result["records"][0]["status"],"undone");self.assertTrue(a.exists());self.assertFalse(b.exists())
    def test_collision_and_changed_destination(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a.txt";b=root/"b.txt";a.write_text("a");b.write_text("b")
            with self.assertRaises(FileExistsError):transact(root/"session.json",[(a,b)])
            self.assertEqual(b.read_text(),"b")
            c=root/"c.txt";j,_=transact(root/"session.json",[(a,c)]);c.write_text("changed")
            result=undo(root/"session.json",j);self.assertIn("error",result["records"][0]);self.assertFalse(a.exists());self.assertTrue(c.exists())
            with self.assertRaises(ValueError):rename_plan([b],"CON.","","","")
    def test_collection_and_mapping(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"one.log").touch();(root/"credentials.log").touch();(root/"two.txt").touch()
            rows,truncated=collection_scan(root,"*.log",0)
            self.assertEqual([Path(r[0]).name for r in rows],["one.log"])
            self.assertFalse(truncated)
        mappings=[{"source":r"C:\Work","target":r"D:\Projects"},{"source":r"C:\Work\PDSS","target":r"E:\PDSS"}]
        self.assertEqual(remap(r"C:\Work\PDSS\a",mappings),r"E:\PDSS\a")
        self.assertEqual(remap(r"C:\Worker\a",mappings),r"C:\Worker\a")
        s=validate(fresh());s["Tools"]["mappings"]=mappings;validate(s)
        s["Workspaces"][0]["Terminal"]={"kind":"arbitrary","folder":"/tmp"}
        with self.assertRaises(ValueError):validate(s)
    def test_coach_topics(self):
        for q,topic in [("批次重新命名","rename"),("雙窗格","split"),("網路磁碟斷線","network"),("智慧集合","collections"),("路徑映射","mapping"),("Windows 快速存取","quickaccess")]:
            self.assertEqual(search(q)[0].id,topic)

    def test_backup_preserves_rules_and_launch_metadata(self):
        from folio.backup import bundle,import_backup
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"session.json";s=validate(fresh())
            s["Tools"]["collections"].append({"name":"Logs","root":d,"pattern":"*.log","days":7})
            s["Workspaces"][0].update(SplitEnabled=True,SplitPath=d,Terminal={"kind":"PowerShell","folder":d})
            restored,_=import_backup(validate(fresh()),p,bundle(s,p),scope="all")
            self.assertEqual(restored["Tools"],s["Tools"])
            only,_=import_backup(validate(fresh()),p,bundle(s,p,"productivity"),scope="productivity")
            self.assertEqual(only["Tools"],s["Tools"])
            self.assertEqual(restored["Workspaces"][0]["Terminal"],s["Workspaces"][0]["Terminal"])
