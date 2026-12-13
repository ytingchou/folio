import os
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from folio.app import Window
from folio.state import load

class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "sub").mkdir()
            (p / "README.md").write_text("# Folio\n\n**Hello**")
            path = p / "session.json"
            w = Window(path)
            w.show()
            self.app.processEvents()
            w.navigate(d)
            w.new_tab()
            self.assertEqual(len(w.w["Tabs"]), 2)
            self.assertEqual(w.tabs.count(), 2)
            w.ask = lambda *args: "Work"
            w.new_group()
            self.assertEqual(w.t["GroupId"], w.w["Groups"][0]["Id"])
            self.assertEqual(w.tabs.count(), 1)
            w.groups.setCurrentIndex(0)
            self.assertEqual(w.tabs.count(), 2)
            w.tabs.moveTab(0, 1)
            w.navigate(str(p / "sub"))
            w.back()
            self.assertEqual(w.t["Path"], d)
            w.forward()
            self.assertEqual(w.t["Path"], str(p / "sub"))
            w.new_workspace()
            self.assertEqual(len(w.state["Workspaces"]), 2)
            w.add_location("Bookmarks")
            self.assertEqual(len(w.state["Bookmarks"]), 1)
            w.close()
            restored, _ = load(path)
            self.assertEqual(len(restored["Workspaces"]), 2)
            self.assertEqual(len(restored["Bookmarks"]), 1)
            self.assertEqual(restored["Workspaces"][1]["Tabs"][0]["Path"], str(p / "sub"))

if __name__ == "__main__":
    unittest.main()
