"""Qt Widgets Living Documents: two-dimensional occurrence/version history."""
from __future__ import annotations
from datetime import date
from pathlib import Path
from PySide6.QtCore import Qt, QDate, QTimer, QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QComboBox,QDateEdit,
    QSpinBox,QPushButton,QFileDialog,QMessageBox,QTreeWidget,QTreeWidgetItem,QListWidget,
    QFormLayout,QDialogButtonBox,QTextEdit,QCheckBox,QSplitter,QWidget)
from .living import DocumentStore,CADENCES,STATUSES,TEMPLATES,infer,render_name,next_date,version_key
from .organizer_ui import Task


def dayedit(stamp):
    w=QDateEdit(QDate.fromString(stamp,"yyyy-MM-dd"))
    w.setDisplayFormat("yyyy-MM-dd")
    w.setCalendarPopup(True)
    return w


def add_button(layout,label,fn):
    b=QPushButton(label);b.clicked.connect(lambda checked=False:fn());layout.addWidget(b);return b


class FamilyConfig(QDialog):
    def __init__(self,parent,source=None,family=None):
        super().__init__(parent);self.source=source;self.family=family
        self.setWindowTitle("Document family settings" if family else "Register document family")
        self.resize(650,420)
        root=QVBoxLayout(self)
        f=QFormLayout();root.addLayout(f)
        name,stamp,ver=infer(source) if source else ("",date.today().isoformat(),"v1.0")
        if not family:
            row=QHBoxLayout();self.path=QLineEdit(str(source or ""));row.addWidget(self.path)
            add_button(row,"Browse…",self.browse);f.addRow("Source file",row)
            self.stamp=dayedit(stamp);f.addRow("Initial occurrence",self.stamp)
            self.version=QLineEdit(ver);f.addRow("Initial version",self.version)
        self.name=QLineEdit(family["name"] if family else name);f.addRow("Family name",self.name)
        self.cadence=QComboBox();self.cadence.addItems(CADENCES);self.cadence.setCurrentText(family["cadence"] if family else "Version only");f.addRow("Series type",self.cadence)
        self.days=QSpinBox();self.days.setRange(1,366);self.days.setValue(family["custom_days"] if family else 7);f.addRow("Custom interval (days)",self.days)
        self.template=QComboBox();self.template.setEditable(True);self.template.addItems(TEMPLATES);self.template.setCurrentText(family["template"] if family else TEMPLATES[0]);f.addRow("Filename template",self.template)
        self.sample=QLabel();self.sample.setWordWrap(True);f.addRow("Example output",self.sample)
        hint=QLabel("Tokens: {name}, {date}, {date_iso}, {year}, {week_year}, {week}, {version}, {status}, {time}. Omit the extension; Folio keeps the source extension. The original filename is never changed.")
        hint.setWordWrap(True);root.addWidget(hint)
        if not family:
            self.path.textChanged.connect(self.preview);self.stamp.dateChanged.connect(self.preview);self.version.textChanged.connect(self.preview)
        self.template.currentTextChanged.connect(self.preview);self.name.textChanged.connect(self.preview)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);root.addWidget(buttons)
        self.preview()

    def browse(self):
        p,_=QFileDialog.getOpenFileName(self,"Select source document",self.path.text())
        if p:
            self.path.setText(p)
            n,d,v=infer(p);self.name.setText(n);self.stamp.setDate(QDate.fromString(d,"yyyy-MM-dd"));self.version.setText(v)

    def values(self):
        values=(self.name.text(),self.template.currentText(),self.cadence.currentText(),self.days.value())
        if self.family:return values
        return (self.path.text(),*values,self.stamp.date().toString("yyyy-MM-dd"),self.version.text())

    def preview(self,*_):
        try:
            suffix=Path(self.path.text()).suffix if not self.family else ".pptx"
            d=self.stamp.date().toString("yyyy-MM-dd") if not self.family else date.today().isoformat()
            v=self.version.text() if not self.family else "v1.0"
            self.sample.setText(render_name(self.template.currentText(),self.name.text(),d,v,"Draft",suffix))
        except Exception as e:self.sample.setText(str(e))


class CopyDialog(QDialog):
    def __init__(self,parent,store,document,mode):
        super().__init__(parent);self.store=store;self.document=document;self.mode=mode;self.plan=None
        f=store.family(document["family_id"])
        self.setWindowTitle("Create next version" if mode=="version" else "Create next occurrence")
        self.resize(680,350)
        root=QVBoxLayout(self);form=QFormLayout();root.addLayout(form)
        if mode=="occurrence":
            self.document=store.latest(f["id"])
            stamp=next_date(self.document["occurrence"],f["cadence"],f["custom_days"],f["anchor_day"])
        else:
            stamp=date.today().isoformat() if f["cadence"]=="Version only" else document["occurrence"]
        src=QLabel(self.document["path"]);src.setWordWrap(True);form.addRow("Copy from",src)
        self.stamp=dayedit(stamp);form.addRow("Naming date" if mode=="version" else "Next occurrence",self.stamp)
        if mode=="version" and f["cadence"]!="Version only":self.stamp.setEnabled(False)
        self.kind=QComboBox();self.kind.addItems(["Minor","Major","Patch"])
        if mode=="version":form.addRow("Version increment",self.kind)
        self.notes=QTextEdit();self.notes.setPlaceholderText("What changes in this version? (Optional; do not store passwords.)");self.notes.setMaximumHeight(85);form.addRow("Notes",self.notes)
        self.preview=QLabel();self.preview.setWordWrap(True);form.addRow("New filename",self.preview)
        self.open_after=QCheckBox("Open the new document in its default application");self.open_after.setChecked(True);root.addWidget(self.open_after)
        from .coach_ui import CoachBar
        self.coach=CoachBar(parent.window,self.show_guide,self);root.addWidget(self.coach)
        help_row=QHBoxLayout();help_row.addStretch();add_button(help_row,"Coach: how to create a copy",self.show_guide);root.addLayout(help_row)
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create copy")
        self.buttons.accepted.connect(self.accept);self.buttons.rejected.connect(self.reject);root.addWidget(self.buttons)
        self.kind.currentTextChanged.connect(self.update_plan);self.stamp.dateChanged.connect(self.update_plan);self.update_plan()

    def show_guide(self,topic=None):
        from .coach_ui import GuideDialog
        GuideDialog(self,self.parent().window,topic or ("versions" if self.mode=="version" else "recurring"),set()).exec()

    def update_plan(self,*_):
        try:
            stamp=self.stamp.date().toString("yyyy-MM-dd")
            self.plan=self.store.plan_version(self.document["id"],self.kind.currentText(),stamp) if self.mode=="version" else self.store.plan_occurrence(self.document["family_id"],stamp)
            self.preview.setText(self.plan["destination"]);self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True);self.coach.clear()
        except Exception as e:
            self.plan=None;self.preview.setText(str(e));self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            self.coach.show_event("copy-collision" if isinstance(e,FileExistsError) else ("version-plan" if self.mode=="version" else "recurrence-plan"))


class LivingDocuments(QDialog):
    def __init__(self,window,source=None):
        super().__init__(window);self.window=window;self.source=source
        self.store=DocumentStore(window.path);self.waiting=False;self.task=None
        self.setWindowTitle("Folio · Living Documents");self.resize(1120,720);self.setMinimumSize(850,500)
        layout=QVBoxLayout(self)
        title=QLabel("Living Documents");title.setStyleSheet("font-size:23px;font-weight:700");layout.addWidget(title)
        hint=QLabel("One family, many versions and meeting occurrences. Files stay where they are; create verified copies without overwriting originals.")
        hint.setWordWrap(True);layout.addWidget(hint)
        from .coach_ui import CoachBar
        self.coach=CoachBar(window,self.open_guide,self);layout.addWidget(self.coach)
        split=QSplitter(Qt.Orientation.Horizontal);layout.addWidget(split,1)
        left=QWidget();ll=QVBoxLayout(left);ll.addWidget(QLabel("DOCUMENT FAMILIES"))
        self.families=QListWidget();ll.addWidget(self.families,1);add_button(ll,"+ New family",self.new_family)
        add_button(ll,"Family settings",self.settings)
        add_button(ll,"Register existing version",self.register)
        split.addWidget(left)
        right=QWidget();rl=QVBoxLayout(right)
        self.summary=QLabel();self.summary.setWordWrap(True);rl.addWidget(self.summary)
        self.tree=QTreeWidget();self.tree.setHeaderLabels(["Occurrence / version","Review status","Filename / path","Copy state"])
        self.tree.setColumnWidth(0,180);self.tree.setColumnWidth(1,150);self.tree.setColumnWidth(2,360)
        rl.addWidget(self.tree,1)
        row=QHBoxLayout();add_button(row,"Next version",self.next_version);self.occ_btn=add_button(row,"Next occurrence",self.next_occurrence);add_button(row,"Review status / notes",self.review);add_button(row,"Open file",self.open_file);rl.addLayout(row)
        row=QHBoxLayout();add_button(row,"Relink moved file",self.relink);add_button(row,"Forget incomplete record",self.forget);rl.addLayout(row)
        self.detail=QTextEdit();self.detail.setReadOnly(True);self.detail.setMaximumHeight(130);rl.addWidget(self.detail)
        split.addWidget(right);split.setSizes([230,850])
        close=QHBoxLayout();close.addStretch();add_button(close,"Coach / Guide",self.open_guide);add_button(close,"Close",self.reject);layout.addLayout(close)
        self.families.currentRowChanged.connect(self.refresh_tree);self.tree.currentItemChanged.connect(self.update_detail);self.tree.itemDoubleClicked.connect(lambda *_:self.open_file())
        record=self.store.for_path(source) if source else None
        self.reload(record["family_id"] if record else None,record["id"] if record else None)

    def open_guide(self,topic=None):
        from .coach_ui import GuideDialog
        GuideDialog(self,self.window,topic or "versions",set()).exec()

    def family_id(self):
        item=self.families.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def selected_id(self):
        item=self.tree.currentItem()
        return item.data(0,Qt.ItemDataRole.UserRole) if item else None

    def selected_doc(self):
        did=self.selected_id()
        return self.store.document(did) if did else None

    def reload(self,fid=None,did=None):
        fid=fid or self.family_id()
        self.families.blockSignals(True);self.families.clear()
        idx=0
        for n,f in enumerate(self.store.families()):
            self.families.addItem(f["name"])
            self.families.item(n).setData(Qt.ItemDataRole.UserRole,f["id"])
            if f["id"]==fid:idx=n
        self.families.setCurrentRow(idx if self.families.count() else -1);self.families.blockSignals(False)
        self.refresh_tree(did=did)

    def refresh_tree(self,*_,did=None):
        self.tree.clear();self.detail.clear();fid=self.family_id()
        if not fid:
            self.summary.setText("Start by registering a presentation, report, or other existing document.");self.occ_btn.setEnabled(False);self.coach.show_event("empty-family");return
        self.coach.clear("empty-family")
        f=self.store.family(fid);docs=self.store.documents(fid)
        is_rec=f["cadence"]!="Version only";self.occ_btn.setEnabled(is_rec)
        summary=f"{f['name']}  ·  {f['cadence']}  ·  {len(docs)} record(s)  ·  {f['template']}"
        latest=self.store.latest(fid)
        if is_rec and latest:
            nextstamp=next_date(latest["occurrence"],f["cadence"],f["custom_days"],f["anchor_day"])
            summary+=f"\nNext due: {nextstamp}"+("  ·  Due / overdue" if nextstamp<=date.today().isoformat() else "")
        self.summary.setText(summary)
        by={}
        for d in docs:by.setdefault(d["occurrence"],[]).append(d)
        selected=None
        for occ,rows in sorted(by.items(),reverse=True):
            top=QTreeWidgetItem(["Occurrence · "+occ if is_rec else "Version history","","",""])
            self.tree.addTopLevelItem(top);top.setExpanded(True)
            for d in sorted(rows,key=lambda r:version_key(r["version"]),reverse=True):
                state=d["state"]
                if state=="ready" and not Path(d["path"]).is_file():state="missing · relink"
                item=QTreeWidgetItem([d["version"],d["status"],Path(d["path"]).name,state]);item.setToolTip(2,d["path"])
                item.setData(0,Qt.ItemDataRole.UserRole,d["id"]);top.addChild(item)
                if d["id"]==did or (did is None and latest and d["id"]==latest["id"]):selected=item
        if selected:self.tree.setCurrentItem(selected)
        self.update_detail()

    def update_detail(self,*_):
        d=self.selected_doc()
        if not d:self.detail.clear();return
        parent=self.store.document(d["parent_id"]) if d["parent_id"] else None
        lines=[d["path"],f"Created: {d['created']}  |  Status: {d['status']}"]
        if parent:lines.append(f"Copied from: {Path(parent['path']).name}")
        if d["notes"]:lines.append("Notes: "+d["notes"])
        lines+=["","Review / creation history:"]+[f"{e['at']} · {e['kind']} · {e['detail']}" for e in self.store.events(d["id"])]
        self.detail.setPlainText("\n".join(lines))

    def warn(self,e):QMessageBox.warning(self,"Living Documents",str(e))

    def new_family(self):
        dialog=FamilyConfig(self,self.source)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return False
        try:
            fid,did=self.store.create_family(*dialog.values());self.reload(fid,did);return True
        except Exception as e:self.warn(e);return False

    def settings(self):
        fid=self.family_id()
        if not fid:return
        dialog=FamilyConfig(self,family=self.store.family(fid))
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:self.store.settings(fid,*dialog.values());self.reload(fid)
            except Exception as e:self.warn(e)

    def register(self):
        fid=self.family_id()
        if not fid:return
        p,_=QFileDialog.getOpenFileName(self,"Register an existing document",str(Path(self.source).parent) if self.source else "")
        if not p:return
        _,stamp,ver=infer(p)
        dialog=QDialog(self);dialog.setWindowTitle("Register existing version")
        root=QVBoxLayout(dialog);form=QFormLayout();root.addLayout(form)
        datebox=dayedit(stamp);version=QLineEdit(ver)
        form.addRow("Occurrence",datebox);form.addRow("Version",version)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);root.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:did=self.store.register(fid,p,datebox.date().toString("yyyy-MM-dd"),version.text());self.reload(fid,did)
            except Exception as e:self.warn(e)

    def next_version(self):self.copy_dialog("version")
    def next_occurrence(self):self.copy_dialog("occurrence")
    def copy_dialog(self,mode):
        d=self.selected_doc()
        if not d and self.family_id():d=self.store.latest(self.family_id())
        if not d:
            if not self.new_family():return
            d=self.selected_doc()
        try:dialog=CopyDialog(self,self.store,d,mode)
        except Exception as e:
            if mode=="occurrence":self.coach.show_event("recurring-mode")
            self.warn(e);return
        if dialog.exec()!=QDialog.DialogCode.Accepted or not dialog.plan:return
        plan=dialog.plan;notes=dialog.notes.toPlainText();open_after=dialog.open_after.isChecked()
        self.waiting=True;self.setEnabled(False);self.summary.setText("Creating and verifying copy…")
        self.task=Task(lambda:self.store.copy(plan,notes))
        def done(result):
            self.waiting=False;self.setEnabled(True);self.task=None
            self.reload(result["family_id"],result["id"])
            if open_after:QDesktopServices.openUrl(QUrl.fromLocalFile(result["path"]))
        def fail(msg):
            self.waiting=False;self.setEnabled(True);self.task=None;self.reload();self.warn(msg)
        self.task.signals.result.connect(done,Qt.ConnectionType.QueuedConnection)
        self.task.signals.failure.connect(fail,Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(self.task)

    def review(self):
        d=self.selected_doc()
        if not d:return
        dialog=QDialog(self);dialog.setWindowTitle("Review status and notes");dialog.resize(540,320)
        l=QVBoxLayout(dialog);form=QFormLayout();l.addLayout(form)
        status=QComboBox();status.addItems(STATUSES);status.setCurrentText(d["status"]);form.addRow("Status",status)
        notes=QTextEdit();notes.setPlainText(d["notes"]);notes.setPlaceholderText("Review feedback or next action (no credentials)");form.addRow("Notes",notes)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);l.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:self.store.set_review(d["id"],status.currentText(),notes.toPlainText());self.reload(d["family_id"],d["id"])
            except Exception as e:self.warn(e)

    def open_file(self):
        d=self.selected_doc()
        if not d:return
        try:
            if d["state"]!="ready":raise ValueError("Incomplete copy; inspect history")
            p=self.store._safe_source(d["path"])
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
        except Exception as e:self.warn(e)

    def relink(self):
        d=self.selected_doc()
        if not d:return
        p,_=QFileDialog.getOpenFileName(self,"Select moved document",str(Path(d["path"]).parent))
        if p:
            try:self.store.relink(d["id"],p);self.reload(d["family_id"],d["id"])
            except Exception as e:self.warn(e)

    def forget(self):
        d=self.selected_doc()
        if not d:return
        if QMessageBox.question(self,"Forget incomplete record","Remove only the incomplete metadata record? Any partial file stays on disk.")!=QMessageBox.StandardButton.Yes:return
        try:self.store.forget_failed(d["id"]);self.reload(d["family_id"])
        except Exception as e:self.warn(e)

    def reject(self):
        if not self.waiting:super().reject()
    def closeEvent(self,event):
        if self.waiting:event.ignore()
        else:super().closeEvent(event)
