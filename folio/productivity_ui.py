"""Productivity dialogs; commands are explicit, never auto-executed from imports."""
from __future__ import annotations
import json, os, shutil, subprocess, sys, threading, queue, time
from pathlib import Path
from PySide6.QtCore import Qt,QDir,QTimer,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QListWidget,QPushButton,QCheckBox,QTreeWidget,QTreeWidgetItem,QInputDialog,QMessageBox,QComboBox,QWidget,QTreeView,QFileSystemModel)
from .productivity import collection_scan,rename_plan,transact,undo,journals,network_path,absolute,remap
from .organizer import load_settings

class Probe:
    """Bounded daemon probes; timed out requests never update a new navigation."""
    def __init__(self,parent):
        self.parent=parent;self.pending={};self.q=queue.Queue();self.seq=0;self.active=0
        self.timer=QTimer(parent);self.timer.setInterval(100);self.timer.timeout.connect(self.tick)
    def check(self,path,callback):
        if self.active>=2:callback(False,"Network probes busy; retry later");return
        self.seq+=1;n=self.seq;self.active+=1
        self.pending[n]=(time.monotonic()+4,callback)
        def run():
            try:ok=os.path.isdir(path);msg="" if ok else "Folder unavailable"
            except Exception as e:ok=False;msg=str(e)
            self.q.put((n,ok,msg))
        threading.Thread(target=run,daemon=True).start();self.timer.start()
    def tick(self):
        while True:
            try:n,ok,msg=self.q.get_nowait()
            except queue.Empty:break
            self.active-=1
            item=self.pending.pop(n,None)
            if item:item[1](ok,msg)
        for n,(deadline,cb) in list(self.pending.items()):
            if deadline<=time.monotonic():
                self.pending.pop(n);cb(False,"Network check timed out; retry when connected")
        if not self.active:self.timer.stop()

def palette(window):
    d=QDialog(window);d.setWindowTitle("Command Palette");d.resize(590,480);layout=QVBoxLayout(d)
    q=QLineEdit(placeholderText="Find a command / 搜尋命令…");layout.addWidget(q);lst=QListWidget();layout.addWidget(lst)
    cmds=window.productivity_commands()+[("Switch workspace · "+w["Name"],lambda i=i:window.switch_workspace(i)) for i,w in enumerate(window.state["Workspaces"])]
    visible=[];selected=[None]
    def refresh():
        visible[:]=[(n,c) for n,c in cmds if all(t.casefold() in n.casefold() for t in q.text().split())]
        lst.clear();lst.addItems([n for n,c in visible]);lst.setCurrentRow(0)
    def choose():
        i=lst.currentRow()
        if i>=0:
            selected[0]=visible[i][1];d.accept()
    q.textChanged.connect(refresh);lst.itemDoubleClicked.connect(lambda _:choose());q.returnPressed.connect(choose)
    refresh();q.setFocus();d.exec()
    if selected[0]:selected[0]()

class RenameDialog(QDialog):
    def __init__(self,w,paths):
        super().__init__(w);self.w=w;self.paths=paths;self.plan=[];self.setWindowTitle("Batch rename · preview first");self.resize(780,530)
        l=QVBoxLayout(self);l.addWidget(QLabel("Regular files only · originals will never be overwritten. Extensions are preserved."))
        from .coach_ui import CoachBar
        self.coach=CoachBar(w,lambda topic:self.guide(topic));l.addWidget(self.coach)
        self.inputs=[]
        for label in ("Prefix","Suffix","Find in stem","Replace with"):
            row=QHBoxLayout();row.addWidget(QLabel(label));e=QLineEdit();row.addWidget(e);l.addLayout(row);self.inputs.append(e);e.textChanged.connect(self.preview)
        self.number=QCheckBox("Sequential numbering (001_)");self.number.toggled.connect(self.preview);l.addWidget(self.number)
        self.tree=QTreeWidget();self.tree.setHeaderLabels(["Original","Proposed"]);l.addWidget(self.tree)
        self.notice=QLabel();l.addWidget(self.notice)
        self.go=QPushButton("Confirm rename");self.go.clicked.connect(self.apply);l.addWidget(self.go)
        self.preview()
    def guide(self,topic):
        from .coach_ui import GuideDialog
        GuideDialog(self,self.w,topic,allowed_targets=set()).exec()
    def preview(self,*_):
        if not hasattr(self,"tree"):return
        self.tree.clear()
        try:
            self.plan=rename_plan(self.paths,*[e.text() for e in self.inputs],self.number.isChecked())
            for a,b in self.plan:self.tree.addTopLevelItem(QTreeWidgetItem([a.name,b.name]))
            self.notice.setText(f"{len(self.plan)} planned changes; disk conflicts checked before execution");self.go.setEnabled(bool(self.plan))
            self.coach.clear()
        except Exception as exc:self.plan=[];self.notice.setText(str(exc));self.go.setEnabled(False);self.coach.show_event("rename-conflict")
    def apply(self):
        if not self.plan or self.w.busy:return
        if not self.w.confirm(f"Rename {len(self.plan)} files? Check all proposed names first."):return
        plans=list(self.plan);self.accept();self.w.transaction(plans)

class Collections(QDialog):
    def __init__(self,w):
        super().__init__(w);self.w=w;self.setWindowTitle("Smart Collections");self.resize(850,560);self.waiting=False
        l=QVBoxLayout(self);l.addWidget(QLabel("Saved local filename rules · immediate files only · no content search"))
        self.list=QListWidget();l.addWidget(self.list)
        row=QHBoxLayout()
        for n,cb in (("New rule",self.add),("Edit rule",self.edit),("Remove rule",self.remove),("Scan selected",self.scan)):
            b=QPushButton(n);b.clicked.connect(cb);row.addWidget(b)
        l.addLayout(row)
        self.results=QTreeWidget();self.results.setHeaderLabels(["Path","Bytes","Modified"]);l.addWidget(self.results,1)
        self.results.itemDoubleClicked.connect(lambda item,col:self.open_result(item))
        self.status=QLabel();l.addWidget(self.status)
        self.q=queue.Queue();self.timer=QTimer(self);self.timer.setInterval(100);self.timer.timeout.connect(self.poll)
        self.reload()
    @property
    def rules(self):return self.w.state["Tools"]["collections"]
    def reload(self):
        self.list.clear();self.list.addItems([r["name"]+" · "+r["pattern"]+" · "+r["root"] for r in self.rules]);self.list.setCurrentRow(0)
    def input_rule(self,r):
        name,ok=QInputDialog.getText(self,"Collection","Name",text=r.get("name",""))
        if not ok or not name.strip():return
        root,ok=QInputDialog.getText(self,"Collection","Folder path",text=r.get("root",self.w.t["Path"]))
        if not ok or not absolute(root):return
        pattern,ok=QInputDialog.getText(self,"Collection","Filename glob (e.g. *.pptx)",text=r.get("pattern","*"))
        if not ok or not pattern or len(pattern)>256:return
        days,ok=QInputDialog.getInt(self,"Collection","Modified in last N days (0 = any)",r.get("days",0),0,36500)
        if ok:return dict(name=name,root=root,pattern=pattern,days=days)
    def add(self):
        if len(self.rules)>=200:return
        r=self.input_rule({})
        if r:self.rules.append(r);self.w.save();self.reload()
    def edit(self):
        i=self.list.currentRow()
        if i>=0:
            r=self.input_rule(self.rules[i])
            if r:self.rules[i]=r;self.w.save();self.reload()
    def remove(self):
        i=self.list.currentRow()
        if i>=0:self.rules.pop(i);self.w.save();self.reload()
    def scan(self):
        i=self.list.currentRow()
        if i<0:self.w.coach_bar.show_event("collection-empty");return
        if self.waiting:return
        r=dict(self.rules[i]);protected=load_settings(self.w.path).get("protected",[]);self.waiting=True;self.started=time.monotonic();self.status.setText("Scanning…");self.results.clear()
        root=remap(r["root"],self.w.state["Tools"]["mappings"])
        def run():
            try:self.q.put((collection_scan(root,r["pattern"],r["days"],protected),None))
            except Exception as e:self.q.put((None,str(e)))
        threading.Thread(target=run,daemon=True).start();self.timer.start()
    def poll(self):
        try:data,error=self.q.get_nowait()
        except queue.Empty:
            if time.monotonic()-self.started>5:self.status.setText("Folder is slow or unavailable. You may close this dialog; scan is still waiting for the OS.")
            return
        self.timer.stop();self.waiting=False
        if error:self.status.setText(error);return
        rows,truncated=data
        for p,size,mtime in rows:self.results.addTopLevelItem(QTreeWidgetItem([p,str(size),time.strftime("%Y-%m-%d",time.localtime(mtime))]))
        self.status.setText(f"{len(rows)} matches"+(" · scan capped at 5000 entries" if truncated else ""))
    def open_result(self,item):
        self.accept();self.w.navigate(str(Path(item.text(0)).parent))

def mapping_dialog(w):
    rows=w.state["Tools"]["mappings"]
    opts=[f"{r['source']} → {r['target']}" for r in rows]+["Add mapping…"]
    value,ok=QInputDialog.getItem(w,"Path mappings","Select to remove, or add",opts,len(opts)-1,False)
    if not ok:return
    i=opts.index(value)
    if i<len(rows):
        if w.confirm("Remove this mapping?"):rows.pop(i);w.save()
        return
    if len(rows)>=200:return
    src=w.ask("Mapping","Original absolute folder")
    dst=w.ask("Mapping","Replacement absolute folder") if src else None
    if absolute(src) and absolute(dst):
        rows.append({"source":src,"target":dst});w.save();w.message("Mapping saved; applies on navigation only")
    else:w.coach_bar.show_event("mapping-invalid")

def quick_access():
    if sys.platform!="win32":raise OSError("Windows Quick Access is available only on Windows")
    from .shell import resolve_powershell
    # Shell namespace returns currently exposed Quick Access folders; not guaranteed pinned-only.
    script="$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $s=New-Object -ComObject Shell.Application; $f=$s.NameSpace('shell:::{679f85cb-0220-4080-b29b-5540cc05aab6}'); if($null -eq $f){throw 'Quick Access unavailable'}; @($f.Items() | Where-Object {$_.IsFolder -and $_.IsFileSystem} | ForEach-Object {@{Name=$_.Name;Path=$_.Path}}) | ConvertTo-Json -Compress"
    raw=subprocess.run([resolve_powershell(),"-NoProfile","-NonInteractive","-Command",script],capture_output=True,timeout=12,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    items=json.loads(raw.stdout.decode("utf-8-sig") or "[]");items=[items] if isinstance(items,dict) else items
    return [x for x in items if isinstance(x.get("Name"),str) and absolute(x.get("Path"))][:200]

def launch_tool(kind,folder):
    if kind=="PowerShell":
        from .shell import launch_powershell
        return launch_powershell(folder)
    if sys.platform!="win32":raise OSError("This shortcut currently supports Windows only")
    # No arbitrary executable or command from a backup.
    if kind=="WSL":
        exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"wsl.exe"
        args=[str(exe),"--cd",folder]
    elif kind=="VS Code":
        candidates=[Path(os.environ.get("LOCALAPPDATA",""))/"Programs"/"Microsoft VS Code"/"Code.exe",Path(os.environ.get("ProgramFiles",""))/"Microsoft VS Code"/"Code.exe"]
        exe=next((p for p in candidates if p.is_absolute() and p.is_file()),None)
        if not exe:raise FileNotFoundError("VS Code desktop executable not found")
        args=[str(exe),folder]
    else:raise ValueError("Unsupported app")
    subprocess.Popen(args,cwd=folder,shell=False,creationflags=getattr(subprocess,"CREATE_NEW_CONSOLE",0) if kind=="WSL" else 0)
