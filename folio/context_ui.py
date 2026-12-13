"""Context Center — explicit virtual collections, timeline, radar and relationships."""
from __future__ import annotations
from datetime import date
from pathlib import Path
from PySide6.QtCore import Qt,QThreadPool,QUrl
from PySide6.QtGui import QDesktopServices,QColor,QPen
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,
    QTabWidget,QTreeWidget,QTreeWidgetItem,QListWidget,QPushButton,QComboBox,QLineEdit,QTextEdit,
    QDialogButtonBox,QInputDialog,QFileDialog,QMessageBox,QAbstractItemView,QGraphicsScene,QGraphicsView,QCheckBox)
from . import context as core
from .organizer import load_settings, protected_path, fingerprint
from .organizer_ui import Task

def btn(row,label,fn):
    b=QPushButton(label);b.clicked.connect(lambda checked=False:fn());row.addWidget(b);return b

def wrap_label(label):
    w=QLabel(label);w.setWordWrap(True);return w

def ask(parent,title,label,initial=""):
    value,ok=QInputDialog.getText(parent,title,label,text=initial)
    return value.strip() if ok else ""


class IntentDialog(QDialog):
    def __init__(self,parent,r):
        super().__init__(parent);self.setWindowTitle("File Intent · Lifecycle · Future Me");self.resize(640,500)
        l=QVBoxLayout(self);l.addWidget(wrap_label(r["path"]));f=QFormLayout();l.addLayout(f)
        self.status=QComboBox();self.status.addItems(core.LIFECYCLE);self.status.setCurrentText(r["status"]);f.addRow("Lifecycle",self.status)
        self.why=QTextEdit();self.why.setPlainText(r["why"]);self.why.setMaximumHeight(80);f.addRow("Why keep this file?",self.why)
        self.next=QLineEdit(r["next"]);f.addRow("Next action",self.next)
        self.due=QLineEdit(r["due"]);self.due.setPlaceholderText("YYYY-MM-DD (optional)");f.addRow("Review date",self.due)
        self.tags=QLineEdit(r["tags"]);f.addRow("Tags",self.tags)
        self.memo=QTextEdit();self.memo.setPlainText(r["memo"]);f.addRow("Message to future me",self.memo)
        l.addWidget(wrap_label("Local notes only. Do not enter passwords or confidential credentials."))
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        b.accepted.connect(self.accept);b.rejected.connect(self.reject);l.addWidget(b)
    def values(self):
        return self.status.currentText(),self.why.toPlainText(),self.next.text(),self.memo.toPlainText(),self.due.text().strip(),self.tags.text()


class ContextCenter(QDialog):
    def __init__(self,window,selected=()):
        super().__init__(window);self.window=window;self.initial=list(selected);self.waiting=False;self.task=None;self.radar_data=None
        self.setWindowTitle("Folio · Context Center");self.resize(1260,790);self.setMinimumSize(850,520)
        l=QVBoxLayout(self)
        title=QLabel("Context Center");title.setStyleSheet("font-size:23px;font-weight:700");l.addWidget(title)
        l.addWidget(wrap_label("Work by context, not just folders. References and notes stay local; no files are moved by this center."))
        row=QHBoxLayout();row.addWidget(QLabel("Workspace lens"))
        self.workspaces=QComboBox()
        for w in window.state["Workspaces"]:self.workspaces.addItem(w["Name"],w["Id"])
        self.workspaces.setCurrentIndex(window.state["ActiveWorkspace"]);row.addWidget(self.workspaces,1)
        btn(row,"Add file-manager selection",self.add_initial);btn(row,"Add files…",self.add_files);btn(row,"Add folder…",self.add_folder);l.addLayout(row)
        from .coach_ui import CoachBar
        self.coach=CoachBar(window,self.open_guide,self);l.addWidget(self.coach)
        self.tabs=QTabWidget();l.addWidget(self.tabs,1)
        self.build_lens();self.build_timeline();self.build_radar();self.build_relations()
        row=QHBoxLayout();row.addStretch();btn(row,"Coach / Guide",self.open_guide);btn(row,"Close",self.reject);l.addLayout(row)
        self.workspaces.currentIndexChanged.connect(self.refresh);self.refresh()

    def open_guide(self,topic=None):
        from .coach_ui import GuideDialog
        topics=("lens","timeline","radar","relations")
        d=GuideDialog(self,self.window,topic or topics[self.tabs.currentIndex()],{f"context:{i}" for i in range(4)})
        d.exec()
        if d.action:self.tabs.setCurrentIndex(int(d.action.split(":")[1]))

    @property
    def c(self):return self.window.state["Context"]
    @property
    def wid(self):return self.workspaces.currentData()
    @property
    def w(self):return next(w for w in self.window.state["Workspaces"] if w["Id"]==self.wid)
    def protect(self):return load_settings(self.window.path).get("protected",[])
    def warn(self,e):QMessageBox.warning(self,"Context Center",str(e))
    def save(self):self.window.save()
    def refresh(self,*_):
        self.refresh_lens();self.refresh_timeline();self.refresh_relations()
    def add_paths(self,paths):
        errors=[]
        for p in paths:
            try:core.add(self.c,self.wid,p,self.protect())
            except Exception as e:errors.append(str(e))
        self.save();self.refresh()
        if errors:self.warn("\n".join(errors[:5]))
    def add_initial(self):
        if not self.initial:self.coach.show_event("no-context-selection");return
        self.add_paths(self.initial)
    def add_files(self):
        p,_=QFileDialog.getOpenFileNames(self,"Add files to context",self.window.t["Path"])
        if p:self.add_paths(p)
    def add_folder(self):
        p=QFileDialog.getExistingDirectory(self,"Add folder to context",self.window.t["Path"])
        if p:self.add_paths([p])

    def build_lens(self):
        page=QWidget();l=QVBoxLayout(page);self.tabs.addTab(page,"Lens + Focus")
        self.lens_summary=wrap_label("");l.addWidget(self.lens_summary)
        row=QHBoxLayout();self.filter=QComboBox();self.filter.addItems(["All lifecycle states","Due / overdue",*core.LIFECYCLE]);self.filter.currentTextChanged.connect(self.refresh_lens);row.addWidget(self.filter)
        self.query=QLineEdit();self.query.setPlaceholderText("Filter name, tags, intent…");self.query.textChanged.connect(self.refresh_lens);row.addWidget(self.query,1)
        btn(row,"Focus selected",self.focus);btn(row,"End focus",self.end_focus);l.addLayout(row)
        self.lens=QTreeWidget();self.lens.setHeaderLabels(["File / folder","Lifecycle","Next action","Review date","Tags"])
        self.lens.setColumnWidth(0,330);self.lens.setColumnWidth(1,110);self.lens.setColumnWidth(2,260)
        self.lens.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);self.lens.itemDoubleClicked.connect(lambda *_:self.open_selected())
        self.lens.currentItemChanged.connect(self.intent_summary);l.addWidget(self.lens,1)
        row=QHBoxLayout();btn(row,"File intent / Future Me",self.edit_intent);btn(row,"Open",self.open_selected);btn(row,"Reveal in Folio",self.reveal);btn(row,"Add to another workspace",self.share_lens);btn(row,"Relink moved file",self.relink);btn(row,"Remove from lens",self.remove);l.addLayout(row)
        self.intent=QTextEdit();self.intent.setReadOnly(True);self.intent.setMaximumHeight(130);l.addWidget(self.intent)

    def selected(self):
        return [i.data(0,Qt.ItemDataRole.UserRole) for i in self.lens.selectedItems() if i.data(0,Qt.ItemDataRole.UserRole)]
    def first(self):return next(iter(self.selected()),None)
    def refresh_lens(self,*_):
        if not hasattr(self,"lens"):return
        self.lens.clear();self.intent.clear()
        focus=self.c["focus"].get(self.wid,[])
        lens=self.c["lenses"].get(self.wid,[])
        if not lens:self.coach.show_event("empty-lens")
        else:self.coach.clear("empty-lens")
        ids=focus or lens
        self.lens_summary.setText(f"{self.w['Name']} · {len(lens)} references · "+(f"FOCUS MODE ({len(focus)})" if focus else "All context files")+f" · {len(core.due_records(self.c))} due across contexts")
        filt=self.filter.currentText();q=self.query.text().casefold()
        due={fid for fid,_ in core.due_records(self.c)}
        protected=self.protect()
        for fid in ids:
            r=self.c["files"][fid]
            if protected_path(r["path"],protected):continue
            if filt=="Due / overdue" and fid not in due:continue
            if filt in core.LIFECYCLE and r["status"]!=filt:continue
            if q and q not in " ".join([r["path"],r["tags"],r["why"],r["next"]]).casefold():continue
            name=Path(r["path"]).name  # Resolve availability only on explicit open/relink, not on render.
            item=QTreeWidgetItem([name,r["status"],r["next"],r["due"],r["tags"]]);item.setToolTip(0,r["path"]);item.setData(0,Qt.ItemDataRole.UserRole,fid);self.lens.addTopLevelItem(item)
    def intent_summary(self,*_):
        fid=self.first()
        if fid:
            r=self.c["files"][fid]
            self.intent.setPlainText(f'{r["path"]}\nWhy: {r["why"]}\nNext: {r["next"]}\nFuture Me: {r["memo"]}')
        else:self.intent.clear()
    def edit_intent(self):
        fid=self.first()
        if not fid:self.coach.show_event("intent-selection");return
        self.coach.clear("intent-selection")
        d=IntentDialog(self,self.c["files"][fid])
        if d.exec()==QDialog.DialogCode.Accepted:
            try:core.update(self.c,fid,*d.values());self.save();self.refresh_lens()
            except Exception as e:self.warn(e)
    def focus(self):
        ids=self.selected()
        if not ids:self.coach.show_event("focus-selection");return
        self.coach.clear("focus-selection");core.set_focus(self.c,self.wid,ids);self.save();self.refresh_lens()
    def end_focus(self):
        core.set_focus(self.c,self.wid,[]);self.save();self.refresh_lens()
    def open_selected(self):
        fid=self.first()
        if not fid:return
        try:
            p=core.safe_reference(self.c["files"][fid]["path"],self.protect())
            QDesktopServices.openUrl(QUrl.fromLocalFile(p))
        except Exception as e:self.warn(e)
    def reveal(self):
        fid=self.first()
        if not fid:return
        try:
            p=Path(core.safe_reference(self.c["files"][fid]["path"],self.protect()))
            self.window.navigate(str(p if p.is_dir() else p.parent));self.reject()
        except Exception as e:self.warn(e)
    def share_lens(self):
        ids=self.selected();ws=[w for w in self.window.state["Workspaces"] if w["Id"]!=self.wid]
        if not ids or not ws:return
        choice,ok=QInputDialog.getItem(self,"Add references","Workspace",[f'{i+1}. {w["Name"]}' for i,w in enumerate(ws)],0,False)
        if ok:
            other=ws[int(choice.split(".")[0])-1]["Id"];l=self.c["lenses"].setdefault(other,[])
            l.extend(x for x in ids if x not in l);self.save();self.refresh()
    def relink(self):
        fid=self.first()
        if not fid:return
        p,_=QFileDialog.getOpenFileName(self,"Choose relocated file",str(Path(self.c["files"][fid]["path"]).parent))
        if p:
            try:core.relink(self.c,fid,p,self.protect());self.save();self.refresh()
            except Exception as e:self.warn(e)
    def remove(self):
        for fid in self.selected():core.remove(self.c,self.wid,fid)
        self.save();self.refresh()

    def build_timeline(self):
        page=QWidget();l=QVBoxLayout(page);self.tabs.addTab(page,"Timeline + Capture")
        l.addWidget(wrap_label("Snapshots preserve workspace tabs, groups, lens membership and focus, not file contents."))
        self.all_timeline=QCheckBox("Show all workspaces (including removed)");self.all_timeline.toggled.connect(self.refresh_timeline);l.addWidget(self.all_timeline)
        self.timeline=QTreeWidget();self.timeline.setHeaderLabels(["Timestamp","Capture","Workspace","Tabs","References"]);self.timeline.setColumnWidth(0,170);self.timeline.setColumnWidth(1,250);self.timeline.setColumnWidth(2,200);self.timeline.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.timeline.currentItemChanged.connect(self.compare);l.addWidget(self.timeline,1)
        row=QHBoxLayout();btn(row,"Capture current workspace",self.capture);btn(row,"Compare selected / current",self.compare);btn(row,"Export capture…",self.export_capture);btn(row,"Restore as new workspace",lambda:self.restore(False));btn(row,"Replace active workspace",lambda:self.restore(True));l.addLayout(row)
        self.difference=QTextEdit();self.difference.setReadOnly(True);self.difference.setMaximumHeight(160);l.addWidget(self.difference)
    def refresh_timeline(self):
        self.timeline.clear();self.difference.clear()
        for snap in reversed(self.c["snapshots"]):
            if not self.all_timeline.isChecked() and snap["workspace_id"]!=self.wid:continue
            item=QTreeWidgetItem([snap["at"],snap["label"],snap["workspace"]["Name"],str(len(snap["workspace"]["Tabs"])),str(len(snap["members"]))])
            item.setData(0,Qt.ItemDataRole.UserRole,snap["id"]);self.timeline.addTopLevelItem(item)
    def snap_selected(self):
        i=self.timeline.currentItem()
        return next((s for s in self.c["snapshots"] if i and s["id"]==i.data(0,Qt.ItemDataRole.UserRole)),None)
    def capture(self):
        label=ask(self,"Context Capture","Snapshot name","Milestone")
        if label:
            try:core.snapshot(self.c,self.w,label);self.save();self.refresh_timeline()
            except Exception as e:self.warn(e)
    def compare(self,*_):
        if not hasattr(self,"difference"):return
        snap=self.snap_selected()
        selected=[i.data(0,Qt.ItemDataRole.UserRole) for i in self.timeline.selectedItems()]
        pair=[s for s in self.c["snapshots"] if s["id"] in selected]
        if len(pair)==2:
            first,second=pair
            a={t["Path"] for t in first["workspace"]["Tabs"]};b={t["Path"] for t in second["workspace"]["Tabs"]}
            self.difference.setPlainText(f'{first["label"]} → {second["label"]}\nTabs: {len(first["workspace"]["Tabs"])} → {len(second["workspace"]["Tabs"])}\nReferences: {len(first["members"])} → {len(second["members"])}\nGroups: '+", ".join(g["Name"] for g in first["workspace"]["Groups"])+" → "+", ".join(g["Name"] for g in second["workspace"]["Groups"])+"\nOnly first:\n"+"\n".join(sorted(a-b))+"\nOnly second:\n"+"\n".join(sorted(b-a)))
            return
        if snap:
            d=core.diff_snapshot(snap,self.w,self.c)
            self.difference.setPlainText(f'Tabs: {d["snapshot_tabs"]} → {d["current_tabs"]}\nReferences: {d["snapshot_members"]} → {d["current_members"]}\nOnly snapshot:\n'+"\n".join(d["only_snapshot"])+"\nOnly current:\n"+"\n".join(d["only_current"]))
    def export_capture(self):
        snap=self.snap_selected()
        if not snap:return
        from .backup import workspace_bundle
        from .state import atomic_write
        p,_=QFileDialog.getSaveFileName(self,"Export capture (contains paths and notes)","folio-capture.json","JSON (*.json)")
        if p:
            try:atomic_write(p,workspace_bundle(self.window.state,snap));self.difference.setPlainText("Capture exported. Import using Current workspace scope.")
            except Exception as e:self.warn(e)
    def restore(self,replace):
        snap=self.snap_selected()
        if not snap:return
        if replace and QMessageBox.question(self,"Restore","Replace the active workspace's tabs and context? A before-restore snapshot is kept. Files are unchanged.")!=QMessageBox.StandardButton.Yes:return
        try:
            core.restore(self.c,self.window.state,snap,replace);self.window.filter_group=None;self.window.changed();self.reject()
        except Exception as e:self.warn(e)

    def build_radar(self):
        page=QWidget();l=QVBoxLayout(page);self.tabs.addTab(page,"Inbox Radar + File Families")
        row=QHBoxLayout();self.source=QLineEdit(self.window.t["Path"]);row.addWidget(self.source,1)
        btn(row,"Desktop",self.use_desktop);btn(row,"Browse…",self.browse_scan);btn(row,"Scan",self.scan);l.addLayout(row)
        self.radar_summary=wrap_label("Choose a folder. Scan is local, non-recursive and metadata-only.");l.addWidget(self.radar_summary)
        self.radar_tree=QTreeWidget();self.radar_tree.setHeaderLabels(["Candidate family / filename","Type","Age / status","Path"]);self.radar_tree.setColumnWidth(0,330);self.radar_tree.setColumnWidth(1,130);self.radar_tree.setColumnWidth(2,150)
        self.radar_tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);l.addWidget(self.radar_tree,1)
        row=QHBoxLayout();btn(row,"Add selected files to lens",self.radar_add);btn(row,"Compare selected file hashes",self.compare_hash);l.addLayout(row)
        self.radar_detail=QTextEdit();self.radar_detail.setReadOnly(True);self.radar_detail.setMaximumHeight(110);l.addWidget(self.radar_detail)
    def use_desktop(self):
        from PySide6.QtCore import QStandardPaths
        self.source.setText(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation));self.scan()
    def browse_scan(self):
        p=QFileDialog.getExistingDirectory(self,"Radar folder",self.source.text())
        if p:self.source.setText(p);self.scan()
    def work(self,fn,done):
        if self.waiting:return
        self.waiting=True;self.setEnabled(False);self.task=Task(fn)
        def completed(result):
            self.waiting=False;self.setEnabled(True);self.task=None;done(result)
        def failed(e):
            self.waiting=False;self.setEnabled(True);self.task=None;self.warn(e)
        self.task.signals.result.connect(completed,Qt.ConnectionType.QueuedConnection);self.task.signals.failure.connect(failed,Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(self.task)
    def scan(self):
        source=self.source.text().strip()
        if not source:return
        protected=self.protect()
        self.work(lambda:core.radar(source,protected),self.scan_done)
    def scan_done(self,data):
        self.radar_data=data;self.radar_tree.clear()
        self.radar_summary.setText(f'{len(data["rows"])} entries · {data["old"]} older than 30 days · {data["review"]} need review · {data["protected"]} protected · {len(data["families"])} possible families · {data["skipped"]} skipped')
        used=set()
        for name,items in sorted(data["families"].items()):
            parent=QTreeWidgetItem([name,f"{len(items)} candidates","",""]);self.radar_tree.addTopLevelItem(parent)
            for i,r in enumerate(items):
                self.radar_item(parent,r,"Latest modified" if i==0 else "Candidate");used.add(str(r.path))
            parent.setExpanded(False)
        other=QTreeWidgetItem(["Other / protected entries","","",""]);self.radar_tree.addTopLevelItem(other)
        for r in data["rows"]:
            if str(r.path) not in used:self.radar_item(other,r,"Protected" if r.hold else f"{int(r.age)} d")
        other.setExpanded(True)
    def radar_item(self,parent,r,status):
        item=QTreeWidgetItem([r.path.name,r.category,status,str(r.path)])
        if not r.hold:item.setData(0,Qt.ItemDataRole.UserRole,str(r.path))
        parent.addChild(item)
    def radar_paths(self):
        return list(dict.fromkeys(i.data(0,Qt.ItemDataRole.UserRole) for i in self.radar_tree.selectedItems() if i.data(0,Qt.ItemDataRole.UserRole)))
    def radar_add(self):self.add_paths(self.radar_paths())
    def compare_hash(self):
        paths=self.radar_paths()
        if len(paths)<2:self.coach.show_event("family-selection");return
        self.coach.clear("family-selection")
        if QMessageBox.question(self,"Exact comparison","Read only the selected file bytes to calculate local SHA-256 hashes? No files are deleted.")!=QMessageBox.StandardButton.Yes:return
        protected=self.protect()
        def calculate():
            result={}
            for p in paths:
                p=core.safe_reference(p,protected)
                if not Path(p).is_file():raise ValueError("Choose regular files")
                result.setdefault(fingerprint(p),[]).append(Path(p).name)
            return result
        self.work(calculate,lambda result:self.radar_detail.setPlainText("\n".join(("Identical: " if len(v)>1 else "Unique: ")+", ".join(v) for v in result.values())))

    def build_relations(self):
        page=QWidget();l=QVBoxLayout(page);self.tabs.addTab(page,"Relationships")
        l.addWidget(wrap_label("Connect explicit file references across folders and workspaces. Relationships do not change file contents."))
        row=QHBoxLayout();self.ra=QComboBox();self.rb=QComboBox();self.relation_label=QLineEdit();self.relation_label.setPlaceholderText("e.g. validates / describes / depends on")
        row.addWidget(self.ra,1);row.addWidget(self.rb,1);row.addWidget(self.relation_label,1);btn(row,"Link files",self.link);l.addLayout(row)
        self.relations=QTreeWidget();self.relations.setHeaderLabels(["From","Relation","To"]);self.relations.setColumnWidth(0,320);self.relations.setColumnWidth(1,200);l.addWidget(self.relations,1)
        self.relations.currentItemChanged.connect(self.draw_graph)
        self.scene=QGraphicsScene();self.graph=QGraphicsView(self.scene);self.graph.setMinimumHeight(220);l.addWidget(self.graph,1)
        row=QHBoxLayout();btn(row,"Remove selected relationship",self.unlink);row.addStretch();l.addLayout(row)
    def refresh_relations(self):
        self.ra.clear();self.rb.clear();self.relations.clear();self.scene.clear()
        protected=self.protect()
        safe={fid:r for fid,r in self.c["files"].items() if not protected_path(r["path"],protected)}
        for fid,r in safe.items():
            label=Path(r["path"]).name+" · "+str(Path(r["path"]).parent)
            self.ra.addItem(label,fid);self.rb.addItem(label,fid)
        for i,r in enumerate(self.c["relations"]):
            if r["a"] not in safe or r["b"] not in safe:continue
            x=QTreeWidgetItem([Path(safe[r["a"]]["path"]).name,r["label"],Path(safe[r["b"]]["path"]).name]);x.setData(0,Qt.ItemDataRole.UserRole,i);self.relations.addTopLevelItem(x)
    def link(self):
        if not self.ra.currentData() or not self.rb.currentData() or self.ra.currentData()==self.rb.currentData() or not self.relation_label.text().strip():self.coach.show_event("relation-selection");return
        self.coach.clear("relation-selection")
        try:core.relation(self.c,self.ra.currentData(),self.rb.currentData(),self.relation_label.text());self.save();self.refresh_relations()
        except Exception as e:self.warn(e)
    def unlink(self):
        i=self.relations.currentItem()
        if i:self.c["relations"].pop(i.data(0,Qt.ItemDataRole.UserRole));self.save();self.refresh_relations()
    def draw_graph(self,*_):
        if not hasattr(self,"scene"):return
        self.scene.clear();i=self.relations.currentItem()
        if not i:return
        r=self.c["relations"][i.data(0,Qt.ItemDataRole.UserRole)];center=r["a"];files=self.c["files"]
        edges=[e for e in self.c["relations"] if center in (e["a"],e["b"])]
        import math
        def node(fid,x,y):
            self.scene.addRect(x-85,y-22,170,44,QPen(QColor("#3b82f6")),QColor("#dbe8ff")).setZValue(1)
            text=self.scene.addText(Path(files[fid]["path"]).name[:25]);text.setDefaultTextColor(QColor("#17263c"));text.setPos(x-80,y-12);text.setZValue(2)
        node(center,300,150)
        for n,e in enumerate(edges[:8]):
            other=e["b"] if e["a"]==center else e["a"]
            if protected_path(files[other]["path"],self.protect()):continue
            angle=2*math.pi*n/max(1,min(len(edges),8));x=300+220*math.cos(angle);y=150+120*math.sin(angle)
            self.scene.addLine(300,150,x,y,QPen(QColor("#64748b"),2));node(other,x,y)
        self.graph.fitInView(self.scene.itemsBoundingRect(),Qt.AspectRatioMode.KeepAspectRatio)
    def reject(self):
        if not self.waiting:super().reject()
    def closeEvent(self,event):
        if self.waiting:event.ignore()
        else:super().closeEvent(event)
