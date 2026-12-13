import tempfile
import unittest
from pathlib import Path
from folio.state import *

class StateTests(unittest.TestCase):
    def test_save_recovery_and_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "session.json"
            s = fresh()
            w = s["Workspaces"][0]
            g = {"Id": "old-group", "Name": "Engineering"}
            w["Groups"].append(g)
            w["Tabs"][0]["GroupId"] = g["Id"]
            validate(s)
            atomic_write(p, s, backup=True)
            w["Name"] = "Updated"
            atomic_write(p, s, backup=True)
            self.assertEqual(load(p)[0]["Workspaces"][0]["Name"], "Updated")
            p.write_text("broken")
            restored, notice = load(p)
            self.assertEqual(restored["Workspaces"][0]["Name"], "Personal")
            self.assertEqual(restored["Workspaces"][0]["Tabs"][0]["GroupId"], "old-group")
            atomic_write(p, restored, backup=True)
            self.assertEqual(read(p.with_suffix(".json.bak"))["Workspaces"][0]["Name"], "Personal")

    def test_scope_roundtrip(self):
        s = fresh()
        w = s["Workspaces"][0]
        w["Groups"].append({"Id": "old", "Name": "Work"})
        w["Tabs"][0]["GroupId"] = "old"
        validate(s)
        for scope in ("all", "workspace", "groups", "bookmarks", "quick"):
            other = import_scope(s, scope, export_scope(s, scope))
            validate(other)
        merged = import_scope(s, "groups", export_scope(s, "groups"))
        self.assertEqual(len(merged["Workspaces"][0]["Groups"]), 2)
        self.assertNotEqual(merged["Workspaces"][0]["Groups"][1]["Id"], "old")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            validate({"Version": 2})
        s = fresh()
        s["Workspaces"][0]["Tabs"][0]["GroupId"] = "missing"
        self.assertIsNone(validate(s)["Workspaces"][0]["Tabs"][0]["GroupId"])

if __name__ == "__main__":
    unittest.main()
