"""Organizer dialog: preview-first, local metadata only, explicit file selection."""
from __future__ import annotations
import os
from pathlib import Path
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QObject, QRunnable, QThreadPool, Signal, QStandardPaths
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFileDialog,
    QTableView, QComboBox, QHeaderView, QMessageBox, QInputDialog, QAbstractItemView)
from .organizer import CATEGORIES, scan, destination, execute, undo, load_settings, settings_path, key
from .state import atomic_write


class TaskSignals(QObject):
    result = Signal(object)
    failure = Signal(str)


class Task(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn=fn
        self.signals=TaskSignals()
    def run(self):
        try:
            self.signals.result.emit(self.fn())
        except Exception as exc:
            self.signals.failure.emit(str(exc))


class ItemsModel(QAbstractTableModel):
    headers=["Move?", "File / folder", "Suggested class", "Age", "Size", "Reason / review"]
    def __init__(self, callback):
        super().__init__()
        self.items=[]
        self.callback=callback
    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)
    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)
    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role==Qt.ItemDataRole.DisplayRole and orientation==Qt.Orientation.Horizontal:
            return self.headers[section]
    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        r=self.items[index.row()]
        if role==Qt.ItemDataRole.CheckStateRole and index.column()==0 and not r.hold and r.category in CATEGORIES:
            return Qt.CheckState.Checked if r.checked else Qt.CheckState.Unchecked
        if role==Qt.ItemDataRole.DisplayRole:
            return ["—" if r.hold else "",r.path.name,r.category+(f" / {r.project}" if r.project else ""),f"{int(r.age)} d",f"{r.size/1024:,.1f} KiB",("Recent · " if r.recent else "")+r.reason][index.column()]
        if role==Qt.ItemDataRole.ToolTipRole:
            return str(r.path) if index.column()==1 else r.reason
    def flags(self,index):
        flags=super().flags(index)
        if index.isValid() and index.column()==0:
            r=self.items[index.row()]
            if not r.hold and r.category in CATEGORIES:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
        return flags
    def setData(self,index,value,role=Qt.ItemDataRole.EditRole):
        if index.isValid() and index.column()==0 and role==Qt.ItemDataRole.CheckStateRole:
            r=self.items[index.row()]
            if not r.hold and r.category in CATEGORIES:
                r.checked=value==Qt.CheckState.Checked or value==Qt.CheckState.Checked.value
                self.dataChanged.emit(index,index)
                self.callback()
                return True
        return False
    def reset(self,rows):
        self.beginResetModel()
        self.items=rows
        self.endResetModel()
        self.callback()
    def changed(self):
        if self.items:
            self.dataChanged.emit(self.index(0,0),self.index(len(self.items)-1,len(self.headers)-1))
        self.callback()


class Organizer(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window=window
        self.settings=load_settings(window.path)
        self.journal_dir=Path(window.path).with_name("organizer-history")
        self.waiting=False
        self.task=None
        self.rows=[]
        self.setWindowTitle("Folio · Desktop Inbox & Library")
        self.resize(1140,730)
        self.setMinimumSize(850,500)
        l=QVBoxLayout(self)
        heading=QLabel("Desktop Inbox  →  Organized Library")
        heading.setStyleSheet("font-size:22px;font-weight:700")
        l.addWidget(heading)
        info=QLabel("Keep Desktop as your active workspace. Review older files, organize approved items to your library. Documents and folders are not moved automatically.")
        info.setWordWrap(True);l.addWidget(info)
        self.desktop=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation) or str(Path.home()/"Desktop")
        row=QHBoxLayout()
        row.addWidget(QLabel("Inbox"))
        self.source=QLineEdit(self.desktop)
        row.addWidget(self.source,1)
        self.btn(row,"Desktop",lambda:self.choose_source(self.desktop))
        self.btn(row,"Current folder",lambda:self.choose_source(window.t["Path"]))
        self.btn(row,"Browse…",self.browse_source)
        l.addLayout(row)
        row=QHBoxLayout();row.addWidget(QLabel("Library"))
        default=r"D:\Folio Library" if os.name=="nt" and Path("D:/").is_dir() else ""
        self.root=QLineEdit(self.settings.get("root",default))
        self.root.setPlaceholderText("Choose a separate storage location (e.g. D:\\Folio Library)")
        self.root.textChanged.connect(self.summary)
        row.addWidget(self.root,1)
        self.btn(row,"Browse…",self.browse_root)
        self.btn(row,"Scan",self.do_scan)
        self.btn(row,"Pin categories",self.pin_categories)
        l.addLayout(row)
        self.count=QLabel();self.count.setWordWrap(True);l.addWidget(self.count)
        tools=QHBoxLayout()
        self.filter=QComboBox();self.filter.addItems(["All","Review","Protected","Active folder","Recent","Ready to review",*CATEGORIES])
        self.filter.currentTextChanged.connect(self.apply_filter)
        tools.addWidget(QLabel("Show"));tools.addWidget(self.filter)
        self.btn(tools,"Select old suggestions",self.select_old)
        self.btn(tools,"Clear selection",self.clear_checks)
        self.category=QComboBox();self.category.addItems(list(CATEGORIES))
        tools.addWidget(self.category)
        self.btn(tools,"Assign selected rows",self.assign)
        self.btn(tools,"Protect selected rows",self.protect)
        self.btn(tools,"Unprotect selected",self.unprotect)
        l.addLayout(tools)
        self.model=ItemsModel(self.summary)
        self.table=QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(5,QHeaderView.ResizeMode.Stretch)
        for i,w in enumerate([60,225,140,64,95]):
            self.table.setColumnWidth(i,w)
        self.table.doubleClicked.connect(self.open_folder)
        l.addWidget(self.table,1)
        self.detail=QLabel("Choose a destination and scan. No files are moved during scanning.")
        self.detail.setWordWrap(True);l.addWidget(self.detail)
        self.table.selectionModel().selectionChanged.connect(self.show_destination)
        warning=QLabel("Privacy: organizer never reads file contents for classification. Password/credential-like names and manually protected paths are excluded; unknown text files may still contain passwords. Review each file, and use an approved password manager instead of plaintext.")
        warning.setWordWrap(True);warning.setStyleSheet("color:#ad6a10;font-size:11px;")
        l.addWidget(warning)
        from .coach_ui import CoachBar
        self.coach=CoachBar(window,self.open_guide,self);l.addWidget(self.coach)
        row=QHBoxLayout();self.btn(row,"History / undo…",self.history);row.addStretch()
        self.btn(row,"Review & move checked files",self.move_checked)
        self.btn(row,"Coach / Guide",self.open_guide);self.btn(row,"Close",self.reject);l.addLayout(row)
        self.summary()
        if Path(self.desktop).is_dir():
            self.do_scan()

    def open_guide(self,topic=None):
        from .coach_ui import GuideDialog
        GuideDialog(self,self.window,topic or "organize",set()).exec()

    def btn(self,row,text,fn):
        b=QPushButton(text);b.clicked.connect(lambda checked=False:fn());row.addWidget(b)
        return b

    def settings_save(self):
        self.settings["root"]=self.root.text().strip()
        atomic_write(settings_path(self.window.path),self.settings)

    def work(self,fn,done):
        if self.waiting:
            return
        self.waiting=True
        self.setEnabled(False)
        self.task=Task(fn)
        def finish(value):
            self.waiting=False;self.setEnabled(True);self.task=None
            done(value)
        def fail(msg):
            self.waiting=False;self.setEnabled(True);self.task=None
            QMessageBox.warning(self,"Folio organizer",msg)
        self.task.signals.result.connect(finish, Qt.ConnectionType.QueuedConnection)
        self.task.signals.failure.connect(fail, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(self.task)

    def reject(self):
        if not self.waiting:
            super().reject()
    def closeEvent(self,event):
        if self.waiting:
            event.ignore()
        else:
            super().closeEvent(event)

    def choose_source(self,path):
        self.source.setText(path);self.do_scan()
    def browse_source(self):
        p=QFileDialog.getExistingDirectory(self,"Choose inbox",self.source.text())
        if p:self.choose_source(p)
    def browse_root(self):
        p=QFileDialog.getExistingDirectory(self,"Choose library root",self.root.text() or str(Path.home()))
        if p:self.root.setText(p);self.settings_save()
    def do_scan(self):
        if not self.source.text().strip():
            return
        source=Path(self.source.text()).expanduser().absolute()
        self.scanned_source=source
        protected=self.settings.get("protected",[])
        def done(result):
            self.rows,skipped=result
            choices=self.settings.get("choices",{})
            for i in self.rows:
                choice=choices.get(key(i.path),{})
                if not i.hold and choice.get("category") in CATEGORIES:
                    i.category=choice["category"];i.project=choice.get("project","");i.confident=False
                    i.reason="Previously assigned; review before moving"
            self.apply_filter()
            self.detail.setText(f"Scanned {source} · {len(self.rows):,} entries · {skipped} inaccessible or limit reached. No changes.")
        self.work(lambda:scan(source,protected),done)

    def apply_filter(self,*_):
        if not hasattr(self,"model"):return
        f=self.filter.currentText()
        def include(i):
            return f=="All" or f=="Recent" and i.recent or f=="Ready to review" and not i.hold and not i.recent or i.category==f
        self.model.reset([i for i in self.rows if include(i)])

    def summary(self,*_):
        if not hasattr(self,"count"):return
        checked=[i for i in self.rows if i.checked]
        counts={}
        for i in self.rows:counts[i.category]=counts.get(i.category,0)+1
        overview=" · ".join(f"{k} {v}" for k,v in counts.items())
        self.count.setText(f"{len(self.rows):,} entries | {len(checked)} checked ({sum(x.size for x in checked)/1048576:.1f} MiB) | {sum(i.recent for i in self.rows)} recent  •  {overview}")

    def selected(self):
        return [self.model.items[idx.row()] for idx in self.table.selectionModel().selectedRows()]
    def select_old(self):
        for i in self.model.items:
            if i.confident and not i.hold and not i.recent and i.category in CATEGORIES:
                i.checked=True
        self.model.changed()
    def clear_checks(self):
        for i in self.rows:i.checked=False
        self.model.changed()
    def assign(self):
        rows=[i for i in self.selected() if not i.hold]
        if not rows:return
        cat=self.category.currentText(); project=""
        if cat=="Projects":
            project,ok=QInputDialog.getText(self,"Project","Project folder name")
            if not ok or not project.strip():return
        choices=self.settings.setdefault("choices",{})
        for i in rows:
            i.category=cat;i.project=project.strip();i.confident=False
            choices[key(i.path)]={"category":cat,"project":i.project}
        self.settings_save()
        self.apply_filter()
        self.detail.setText("Category updated. Check each file you want to move.")
    def protect(self):
        paths={key(x) for x in self.settings.get("protected",[])}
        for i in self.selected():
            paths.add(key(i.path))
            self.settings.get("choices",{}).pop(key(i.path),None)
            i.category="Protected";i.hold=True;i.checked=False;i.reason="Manually protected"
        self.settings["protected"]=sorted(paths)
        self.settings_save();self.apply_filter()
    def unprotect(self):
        paths={key(x) for x in self.settings.get("protected",[])}
        for i in self.selected():paths.discard(key(i.path))
        self.settings["protected"]=sorted(paths);self.settings_save()
        self.do_scan()
    def open_folder(self,index):
        i=self.model.items[index.row()]
        if i.category=="Active folder":
            self.choose_source(str(i.path))
    def show_destination(self,*_):
        rows=self.selected()
        if len(rows)==1 and not rows[0].hold and self.root.text().strip():
            try:self.detail.setText("Proposed destination: "+str(destination(self.root.text(),rows[0])))
            except Exception as exc:self.detail.setText(str(exc))

    def pin_categories(self):
        if not self.root.text().strip():return
        root=Path(self.root.text()).expanduser().absolute()
        if not root.parent.is_dir() and not root.is_dir():
            QMessageBox.warning(self,"Library","Destination drive or parent is unavailable.");return
        if not root.is_dir() and QMessageBox.question(self,"Create library",f"Create category folders under {root}?")==QMessageBox.StandardButton.No:return
        if self.source.text().strip():
            src=Path(self.source.text()).resolve()
            rr=root.resolve()
            if rr==src or rr.is_relative_to(src) or src.is_relative_to(rr):
                QMessageBox.warning(self,"Library","Choose a separate library outside the inbox.");return
        try:
            for name,rel in CATEGORIES.items():
                p=root/rel
                if not p.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Category escapes library root")
                p.mkdir(parents=True,exist_ok=True)
                if not any(key(x["Path"])==key(p) for x in self.window.state["Quick"]):
                    self.window.state["Quick"].append({"Name":"Library · "+name,"Path":str(p)})
            self.settings_save();self.window.changed()
            self.detail.setText("Library folders created and added to Quick Locations.")
        except Exception as exc:
            QMessageBox.warning(self,"Library",str(exc))

    def move_checked(self):
        if self.waiting:return
        selected=[i for i in self.rows if i.checked]
        if not selected or not self.root.text().strip():
            self.detail.setText("Choose a destination and check files individually.");self.coach.show_event("organizer-selection");return
        if Path(self.source.text()).expanduser().absolute()!=self.scanned_source:
            QMessageBox.warning(self,"Review","Source changed; scan again.");return
        root=Path(self.root.text()).expanduser().absolute()
        try:
            previews=[str(i.path.name)+" → "+str(destination(root,i)) for i in selected]
        except Exception as exc:
            QMessageBox.warning(self,"Review",str(exc));return
        self.coach.clear("organizer-selection")
        # Full preview in scrollable message details, checked files only.
        m=QMessageBox(self)
        m.setWindowTitle("Confirm move")
        m.setText(f"Move {len(selected)} checked files into {root}?")
        m.setInformativeText("Only checked files will move. Copies are verified before removing originals. Existing files are never overwritten. Review the full plan, check company storage permissions, and do not move plaintext credentials.")
        m.setDetailedText("\n".join(previews))
        m.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        m.setDefaultButton(QMessageBox.StandardButton.No)
        if m.exec()!=QMessageBox.StandardButton.Yes:return
        self.settings_save()
        protected=self.settings.get("protected",[])
        def done(result):
            journal,batch=result
            ok=sum(r["status"]=="moved" for r in batch["records"])
            for r in batch["records"]:
                if r["status"]=="moved":
                    self.settings.get("choices",{}).pop(key(r["source"]),None)
            self.settings_save()
            errors=[r for r in batch["records"] if r.get("error")]
            msg=f"Moved {ok}/{len(selected)} files. History saved locally."
            if errors:
                msg+="\n"+ "\n".join(Path(r["source"]).name+": "+r["error"] for r in errors[:10])
            QMessageBox.information(self,"Move result",msg)
            self.do_scan()
        self.work(lambda:execute(root,self.scanned_source,selected,self.journal_dir,protected),done)

    def history(self):
        files=sorted(self.journal_dir.glob("*.json"),reverse=True)
        if not files:
            QMessageBox.information(self,"History","No move history yet.");return
        labels=[p.stem for p in files]
        pick,ok=QInputDialog.getItem(self,"Move history","Select batch to inspect / undo",labels,0,False)
        if not ok:return
        from .state import read
        path=files[labels.index(pick)]
        try:batch=read(path)
        except Exception as exc:QMessageBox.warning(self,"History",str(exc));return
        if batch.get("imported_archive"):
            msg=QMessageBox(self);msg.setWindowTitle("Imported move history")
            msg.setText("Read-only archive from an imported backup. Undo is disabled for imported records.")
            msg.setDetailedText("\n".join(f'{r["status"]}: {r["destination"]} → {r["source"]}' for r in batch["records"]))
            msg.exec();return
        msg=QMessageBox(self);msg.setWindowTitle("Undo batch")
        msg.setText(f"Undo batch {pick}? Only unchanged moved files with vacant original paths can be restored.")
        msg.setDetailedText("\n".join(f'{r["status"]}: {r["destination"]} → {r["source"]} {r.get("error","")}' for r in batch["records"]))
        msg.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No);msg.setDefaultButton(QMessageBox.StandardButton.No)
        if msg.exec()!=QMessageBox.StandardButton.Yes:return
        def done(b):
            QMessageBox.information(self,"Undo result",f'{sum(r["status"]=="undone" for r in b["records"])} restored; unresolved entries remain in history.')
            self.do_scan()
        self.work(lambda:undo(path,self.settings.get("protected",[])),done)
