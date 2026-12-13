import os
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from folio.app import Window
from folio.state import load
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
import time

class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_split_restore_and_probe_failure(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);sub=p/"sub";sub.mkdir()
            w=Window(p/"session.json");w.show();w.navigate(d);w.toggle_split()
            self.assertTrue(w.w["SplitEnabled"])
            w.split_address.setText(str(sub));w.split_go()
            self.assertEqual(w.w["SplitPath"],str(sub))
            self.assertTrue(w.split_files.isEnabled())
            self.assertTrue(any(key=="Ctrl+Alt+P" for key,_,_ in w.shortcuts))
            w.close()
            restored=Window(p/"session.json");restored.show()
            self.assertEqual(restored.w["SplitPath"],str(sub))
            self.assertFalse(restored.split_panel.isHidden())
            with patch("folio.productivity.network_path",return_value=True),patch.object(restored.probe,"check",side_effect=lambda path,cb:cb(False,"timeout")):
                before=restored.t["Path"];restored.navigate(str(p/"offline"))
                self.assertEqual(restored.t["Path"],before)
                self.assertIn("network-offline",restored.coach_policy.last)
            restored.close()

    def test_contextual_coach(self):
        from folio.coach_ui import GuideDialog
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);w=Window(p/"session.json");w.show();self.app.processEvents()
            self.assertTrue(w.coach_bar.isHidden())
            w.navigate(str(p/"missing"))
            self.assertFalse(w.coach_bar.isHidden())
            self.assertIn("invalid-path",w.coach_policy.last)
            w.coach_bar.dismiss()
            self.assertTrue(w.coach_bar.isHidden())
            w.navigate(str(p/"missing"))
            self.assertTrue(w.coach_bar.isHidden())
            guide=GuideDialog(w,w,"recurring");guide.show()
            guide.query.setText("主管review後要複製新版本")
            self.assertEqual(guide.items[0].id,"versions")
            guide.language.setCurrentIndex(guide.language.findData("zh"))
            self.assertIn("主管",guide.content.toPlainText())
            guide.enabled.setChecked(False)
            self.assertFalse(w.state["CoachEnabled"])
            guide.query.setText("下週會議")
            self.assertEqual(guide.items[0].id,"recurring")
            guide.launch.click()
            self.assertEqual(guide.action,"living")
            w.close()

    def test_context_center(self):
        from folio.context_ui import ContextCenter
        from folio import context
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=p/"Report_v1.txt";b=p/"Report_v2.txt";a.write_text("demo");b.write_text("demo")
            w=Window(p/"session.json");w.show();w.navigate(d)
            dialog=ContextCenter(w,[str(a),str(b)]);dialog.show()
            dialog.add_initial()
            self.assertEqual(dialog.lens.topLevelItemCount(),2)
            item=dialog.lens.topLevelItem(0);dialog.lens.setCurrentItem(item)
            dialog.focus();self.assertEqual(dialog.lens.topLevelItemCount(),1)
            dialog.end_focus();self.assertEqual(dialog.lens.topLevelItemCount(),2)
            ids=list(dialog.c["files"])
            context.relation(dialog.c,ids[0],ids[1],"validates")
            dialog.refresh_relations();dialog.relations.setCurrentItem(dialog.relations.topLevelItem(0))
            self.assertGreater(len(dialog.scene.items()),0)
            context.snapshot(dialog.c,dialog.w,"Milestone")
            dialog.refresh_timeline();self.assertEqual(dialog.timeline.topLevelItemCount(),1)
            dialog.source.setText(d);dialog.scan()
            until=time.monotonic()+10
            while dialog.waiting and time.monotonic()<until:self.app.processEvents();time.sleep(.02)
            self.assertIn("report",dialog.radar_data["families"])
            dialog.reject();w.close()

    def test_powershell_button_uses_active_folder(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QPushButton
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);w=Window(p/"session.json");w.show();w.navigate(d)
            button=next(b for b in w.findChildren(QPushButton) if b.text()=="PowerShell")
            with patch("folio.shell.launch_powershell",return_value="pwsh.exe") as launch:
                button.click()
                launch.assert_called_once_with(w.t["Path"])
            self.assertTrue(any(key=="Ctrl+Shift+P" for key, _, _ in w.shortcuts))
            w.close()

    def test_living_documents_dialog(self):
        from folio.living_ui import LivingDocuments, CopyDialog, FamilyConfig
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            source=p/"Weekly_20261207_v1.2.pptx";source.write_bytes(b"demo pptx")
            w=Window(p/"session.json");w.show()
            dialog=LivingDocuments(w,str(source));dialog.show()
            config=FamilyConfig(dialog,str(source))
            self.assertEqual(config.name.text(),"Weekly")
            config.reject()
            fid,did=dialog.store.create_family(source,"Weekly","{name}_{date}_{version}","Weekly",7,"2026-12-07","v1.2")
            dialog.reload(fid,did)
            self.assertEqual(dialog.selected_id(),did)
            copy=CopyDialog(dialog,dialog.store,dialog.selected_doc(),"occurrence")
            self.assertEqual(Path(copy.plan["destination"]).name,"Weekly_20261214_v1.0.pptx")
            doc=dialog.store.copy(copy.plan)
            copy.reject()
            dialog.reload(fid,doc["id"])
            self.assertEqual(dialog.tree.topLevelItemCount(),2)
            self.assertEqual(dialog.selected_id(),doc["id"])
            dialog.reject();w.close()

    def test_organizer_dialog(self):
        from folio.organizer_ui import Organizer
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            source=p/"Desktop";source.mkdir()
            (source/"credentials.txt").write_text("synthetic secret placeholder")
            (source/"meeting.txt").write_text("meeting")
            (source/"server.log").write_text("log")
            w=Window(p/"session.json");w.show()
            dialog=Organizer(w);dialog.show()
            deadline=time.monotonic()+10
            while dialog.waiting and time.monotonic()<deadline:
                self.app.processEvents();time.sleep(.02)
            dialog.source.setText(str(source));dialog.root.setText(str(p/"Library"))
            dialog.do_scan()
            deadline=time.monotonic()+10
            while dialog.waiting and time.monotonic()<deadline:
                self.app.processEvents();time.sleep(.02)
            self.assertEqual(len(dialog.rows),3)
            self.assertTrue(next(i for i in dialog.rows if i.path.name=="credentials.txt").hold)
            dialog.select_old()
            self.assertEqual(sum(i.checked for i in dialog.rows),0)
            dialog.reject();w.close()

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
            self.assertEqual(w.tabs.count(), 3)
            gid = w.w["Groups"][0]["Id"]
            w.toggle_group(gid)
            self.assertEqual(w.tabs.count(), 2)
            self.assertTrue(w.w["Groups"][0]["Collapsed"])
            w.toggle_group(gid)
            self.assertEqual(w.tabs.count(), 3)
            ungrouped = next(t["Id"] for t in w.w["Tabs"] if not t["GroupId"])
            w.tab_dropped(ungrouped, "group:" + gid, True)
            self.assertTrue(all(t["GroupId"] == gid for t in w.w["Tabs"]))
            w.tab_dropped(ungrouped, "", True)
            self.assertIsNone(next(t for t in w.w["Tabs"] if t["Id"] == ungrouped)["GroupId"])
            w.toggle_preview()
            self.assertTrue(w.preview_panel.isHidden())
            w.toggle_preview()
            # Exercise the actual clickable group header, not only its handler.
            header = next(i for i in range(w.tabs.count()) if w.tabs.tabData(i) == "group:" + gid)
            QTest.mouseClick(w.tabs, Qt.MouseButton.LeftButton, pos=w.tabs.tabRect(header).center())
            self.assertTrue(w.w["Groups"][0]["Collapsed"])
            header = next(i for i in range(w.tabs.count()) if w.tabs.tabData(i) == "group:" + gid)
            QTest.mouseClick(w.tabs, Qt.MouseButton.LeftButton, pos=w.tabs.tabRect(header).center())
            self.assertFalse(w.w["Groups"][0]["Collapsed"])
            w.toggle_theme()
            self.assertEqual(w.state["Theme"], "dark")
            w.toggle_theme()
            # Native Markdown preview loads in a worker while the event loop stays responsive.
            f = p / "README.md"
            until = time.monotonic() + 5
            while not w.model.index(str(f)).isValid() and time.monotonic() < until:
                self.app.processEvents(); time.sleep(.02)
            w.files.setCurrentIndex(w.model.index(str(f)))
            until = time.monotonic() + 5
            while "Hello" not in w.preview.toPlainText() and time.monotonic() < until:
                self.app.processEvents(); time.sleep(.02)
            self.assertIn("Hello", w.preview.toPlainText())
            root_before = w.model.rootPath()
            w.navigate(str(p / "sub"))
            # Navigating valid, cached indexes does not reset the filesystem root.
            self.assertEqual(w.model.rootPath(), root_before)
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
