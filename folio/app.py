from __future__ import annotations
import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QDir, QItemSelectionModel, QLockFile, QMimeData, QRunnable, QThreadPool, Qt, QUrl, QObject, Signal, QTimer, QSize
from PySide6.QtGui import QAction, QColor, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFileSystemModel, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QListWidget, QMainWindow, QMenu, QMessageBox, QPushButton, QSplitter, QTabBar, QTextBrowser, QTreeView,
    QVBoxLayout, QWidget, QToolButton, QSizePolicy, QStyle, QScrollArea)
from . import __version__
from .state import HOME, COLORS, atomic_write, export_scope, import_scope, load, read, state_path, tab, uid, validate, workspace
from .style import STYLE, DARK_STYLE
from .tabbar import GroupTabBar
from .tabs import units, is_group, group_key, group_id, move


class Preview(QTextBrowser):
    def loadResource(self, kind, url):
        # A local Markdown file must never trigger network requests or load arbitrary images.
        return None


class WorkerSignals(QObject):
    done = Signal(str)


class Worker(QRunnable):
    def __init__(self, job):
        super().__init__()
        self.job = job
        self.signals = WorkerSignals()

    def run(self):
        try:
            self.job()
            self.signals.done.emit("")
        except Exception as exc:
            self.signals.done.emit(str(exc))


class PreviewSignals(QObject):
    result = Signal(int, bool, str)


class PreviewWorker(QRunnable):
    def __init__(self, path, generation):
        super().__init__()
        self.path, self.generation = path, generation
        self.signals = PreviewSignals()

    def run(self):
        try:
            with self.path.open("rb") as f:
                data = f.read(100001)
            content = data[:100000].decode("utf-8-sig", errors="replace")
            if len(data) > 100000:
                content += "\n\n[Preview truncated]"
            self.signals.result.emit(self.generation, self.path.suffix.lower() in (".md", ".markdown"), content)
        except OSError as exc:
            self.signals.result.emit(self.generation, False, str(exc))


class Window(QMainWindow):
    def __init__(self, path=None):
        super().__init__()
        self.path = Path(path or state_path())
        self.state, notice = load(self.path)
        validate(self.state)
        self.updating = False
        self.filter_group = None
        self.cut_paths = set()
        self.busy = False
        self.worker = None
        self._sidebar_cache = {}
        self._tab_signature = None
        self._shown_path = None
        self._model_started = False
        self._saved_state = None
        self._preview_generation = 0
        self._memo_shown = set()
        from .coach import CoachPolicy
        self.coach_policy=CoachPolicy()
        self.preview_pool = QThreadPool(self)
        self.preview_pool.setMaxThreadCount(1)
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.start_preview)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self.apply_search)
        self.coach_search_timer=QTimer(self);self.coach_search_timer.setSingleShot(True)
        self.coach_search_timer.timeout.connect(self.check_search_results)
        self.setWindowTitle(f"Folio · {__version__}")
        self.resize(1330, 800)
        self.setMinimumSize(880, 520)
        self.build()
        self.render()
        self.apply_theme()
        if self.state.get("PreviewHidden"):
            self.preview_panel.hide()
        self.statusBar().showMessage(notice)

    @property
    def w(self):
        return self.state["Workspaces"][self.state["ActiveWorkspace"]]

    @property
    def t(self):
        return next(t for t in self.w["Tabs"] if t["Id"] == self.w["ActiveTab"])

    def button(self, text, cb, layout, tip=""):
        b = QPushButton(text)
        b.clicked.connect(lambda checked=False: cb())
        if tip:
            b.setToolTip(tip)
        layout.addWidget(b)
        return b

    def section(self, txt, layout, add=None):
        row = QHBoxLayout()
        label = QLabel(txt)
        label.setObjectName("section")
        row.addWidget(label)
        row.addStretch()
        if add:
            self.button("+", add, row)
        layout.addLayout(row)

    def build(self):
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setCentralWidget(central)
        top = QWidget(objectName="top")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(16, 10, 16, 10)
        tl.addWidget(QLabel("FOLIO", objectName="brand"))
        tl.addWidget(QLabel("Your files. Your focus.", objectName="muted"))
        tl.addStretch()
        self.button("Context", self.open_context, tl, "Context Center · Ctrl+Shift+C")
        self.button("Living Docs", self.open_living, tl, "Document families · Ctrl+Shift+D")
        self.button("Organize", self.open_organizer, tl, "Desktop Inbox · Ctrl+Shift+O")
        self.button("Import", self.do_import, tl)
        self.button("Export", self.do_export, tl)
        self.button("Preview", self.toggle_preview, tl, "Toggle preview · Ctrl+P")
        self.button("Theme", self.toggle_theme, tl)
        self.button("Coach", self.open_guide, tl, "Find a goal or get contextual help · Ctrl+Shift+H")
        root.addWidget(top)
        from .coach_ui import CoachBar
        self.coach_bar=CoachBar(self,self.open_guide)
        root.addWidget(self.coach_bar)
        split = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(split, 1)
        side = QWidget(objectName="sidebar")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 15, 12, 12)
        self.section("WORKSPACES", sl, self.new_workspace)
        self.workspaces = QListWidget()
        self.workspaces.currentRowChanged.connect(self.switch_workspace)
        self.workspaces.setMaximumHeight(160)
        self.workspaces.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        sl.addWidget(self.workspaces)
        wr = QHBoxLayout()
        self.button("Rename", self.rename_workspace, wr)
        self.button("Remove", self.remove_workspace, wr)
        sl.addLayout(wr)
        self.locations = {}
        for key, label in (("Bookmarks", "BOOKMARKS"), ("Quick", "QUICK LOCATIONS")):
            self.section(label, sl, lambda k=key: self.add_location(k))
            box = QListWidget()
            box.itemDoubleClicked.connect(lambda item, k=key: self.open_location(k))
            box.setMaximumHeight(150)
            box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
            sl.addWidget(box)
            self.locations[key] = box
            edit = QHBoxLayout()
            self.button("Edit", lambda k=key: self.edit_location(k), edit)
            self.button("Remove", lambda k=key: self.remove_location(k), edit)
            sl.addLayout(edit)
        self.section("DEVICES", sl)
        self.drives = QListWidget()
        self.drives.addItems([d.absoluteFilePath() for d in QDir.drives()])
        self.drives.itemDoubleClicked.connect(lambda item: self.navigate(item.text()))
        sl.addWidget(self.drives)
        sl.addStretch(1)
        sidebar_scroll = QScrollArea()
        sidebar_scroll.setWidgetResizable(True)
        sidebar_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        sidebar_scroll.setWidget(side)
        sidebar_scroll.setMinimumWidth(180)
        split.addWidget(sidebar_scroll)

        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(13, 12, 13, 8)
        group_row = QHBoxLayout()
        self.groups = QComboBox()
        self.groups.currentIndexChanged.connect(self.switch_group)
        group_row.addWidget(self.groups, 1)
        self.button("New group", self.new_group, group_row)
        self.button("Group tab", self.assign_group, group_row)
        self.button("Manage", self.manage_group, group_row)
        cl.addLayout(group_row)
        tr = QHBoxLayout()
        self.tabs = GroupTabBar()
        self.tabs.setTabsClosable(True)
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.currentChanged.connect(self.switch_tab)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.groupClicked.connect(self.toggle_group)
        self.tabs.dropped.connect(self.tab_dropped)
        self.tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self.tab_menu)
        tr.addWidget(self.tabs, 1)
        self.button("+", self.new_tab, tr, "New tab · Ctrl+T")
        cl.addLayout(tr)
        nr = QHBoxLayout()
        for label, cb, tip in (("←", self.back, "Back"), ("→", self.forward, "Forward"), ("↑", self.up, "Parent"), ("⟳", self.refresh, "Refresh")):
            self.button(label, cb, nr, tip)
        self.address = QLineEdit()
        self.address.returnPressed.connect(lambda: self.navigate(self.address.text()))
        nr.addWidget(self.address, 1)
        self.button("Go", lambda: self.navigate(self.address.text()), nr)
        self.button("PowerShell", self.open_powershell, nr, "Open PowerShell here · Ctrl+Shift+P")
        cl.addLayout(nr)
        ar = QHBoxLayout()
        for label, cb in (("New folder", self.new_folder), ("Copy", self.copy), ("Cut", self.cut), ("Paste", self.paste), ("Rename", self.rename_file), ("Recycle", self.recycle)):
            self.button(label, cb, ar)
        self.search = QLineEdit(placeholderText="Filter files…")
        self.search.textChanged.connect(self.search_changed)
        ar.addWidget(self.search, 1)
        cl.addLayout(ar)
        self.model = QFileSystemModel(self)
        self.model.setReadOnly(True)
        # Avoid expensive custom folder icon lookup (especially UNC/network paths).
        self.model.setOption(QFileSystemModel.Option.DontUseCustomDirectoryIcons, True)
        self.model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot | QDir.Filter.AllDirs)
        self.model.setNameFilterDisables(False)
        self.model.directoryLoaded.connect(self.directory_loaded)
        self.files = QTreeView()
        self.files.setModel(self.model)
        self.files.setRootIsDecorated(False)
        self.files.setItemsExpandable(False)
        self.files.setUniformRowHeights(True)
        self.files.setAlternatingRowColors(True)
        self.files.setSortingEnabled(True)
        self.files.setIconSize(QSize(16, 16))
        self.files.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.files.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)
        self.files.selectionModel().selectionChanged.connect(self.select_file)
        self.files.doubleClicked.connect(lambda i: self.open_index(i))
        self.files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.files.customContextMenuRequested.connect(self.file_menu)
        self.files.setColumnWidth(0, 320)
        self.files.setColumnWidth(1, 100)
        self.files.setColumnWidth(2, 125)
        self.files.setColumnWidth(3, 155)
        cl.addWidget(self.files, 1)
        split.addWidget(center)

        right = QWidget(objectName="previewPanel")
        self.preview_panel = right
        rl = QVBoxLayout(right)
        rl.setContentsMargins(13, 15, 13, 12)
        self.section("QUICK LOOK", rl)
        self.preview_title = QLabel("Select a file")
        self.preview_title.setWordWrap(True)
        self.preview_title.setStyleSheet("font-size:16px; font-weight:600;")
        rl.addWidget(self.preview_title)
        self.future_banner = QLabel();self.future_banner.setTextFormat(Qt.TextFormat.PlainText);self.future_banner.setWordWrap(True);self.future_banner.hide();rl.addWidget(self.future_banner)
        self.preview = Preview()
        self.preview.setOpenLinks(False)
        self.preview.setOpenExternalLinks(False)
        rl.addWidget(self.preview, 1)
        split.addWidget(right)
        split.setSizes([220, 740, 310])
        split.setStretchFactor(1, 1)
        self.split = split
        self.shortcuts = []
        for shortcut, label, handler in (
            ("Ctrl+T", "New tab", self.new_tab), ("Ctrl+W", "Close tab", lambda: self.close_tab(self.tabs.currentIndex())),
            ("Ctrl+Tab", "Next tab", lambda: self.cycle(1)), ("Ctrl+Shift+Tab", "Previous tab", lambda: self.cycle(-1)),
            ("Ctrl+L", "Address", lambda: (self.address.setFocus(), self.address.selectAll())),
            ("Ctrl+K", "Filter files", self.search.setFocus), ("Alt+Left", "Back", self.back), ("Alt+Right", "Forward", self.forward),
            ("Alt+Up", "Parent", self.up), ("F5", "Refresh", self.refresh), ("F2", "Rename", self.rename_file),
            ("Ctrl+C", "Copy", self.copy), ("Ctrl+X", "Cut", self.cut), ("Ctrl+V", "Paste", self.paste),
            ("Ctrl+Shift+N", "New folder", self.new_folder), ("Delete", "Recycle", self.recycle), ("Return", "Open", self.open_selected),
            ("Ctrl+Shift+H", "Folio Coach", self.open_guide), ("Ctrl+Shift+C", "Context Center", self.open_context), ("Ctrl+Shift+S", "Capture workspace", self.capture_context), ("Ctrl+Shift+P", "Open PowerShell here", self.open_powershell), ("Ctrl+Shift+D", "Living Documents", self.open_living), ("Ctrl+Shift+O", "Desktop organizer", self.open_organizer), ("Ctrl+P", "Toggle preview", self.toggle_preview), ("Ctrl+Shift+W", "New workspace", self.new_workspace), ("Ctrl+Shift+G", "New group", self.new_group), ("F1", "Shortcuts", self.help)):
            sc = QShortcut(QKeySequence(shortcut), self.files if shortcut in ("Ctrl+C", "Ctrl+X", "Ctrl+V", "Delete", "Return") else self)
            if shortcut in ("Ctrl+C", "Ctrl+X", "Ctrl+V", "Delete", "Return"):
                sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(handler)
            self.shortcuts.append((shortcut, label, sc))

    def message(self, text):
        self.statusBar().showMessage(str(text))

    def save(self):
        try:
            import json
            validate(self.state)
            signature = json.dumps(self.state, ensure_ascii=False, sort_keys=True)
            if signature != self._saved_state:
                atomic_write(self.path, self.state, backup=True)
                self._saved_state = signature
        except Exception as exc:
            self.message(f"Session save failed: {exc}")

    def changed(self):
        self.save()
        self.render()

    def sync_list(self, box, key, values):
        signature = tuple((name, tip) for name, tip in values)
        if self._sidebar_cache.get(key) != signature:
            box.clear()
            for name, tip in values:
                box.addItem(name)
                box.item(box.count()-1).setToolTip(tip)
            box.setFixedHeight(min(160, max(34, len(values)*35 + 5)))
            self._sidebar_cache[key] = signature

    def render(self):
        self.updating = True
        try:
            self.sync_list(self.workspaces, "workspaces", [(w["Name"], w["Name"]) for w in self.state["Workspaces"]])
            self.workspaces.setCurrentRow(self.state["ActiveWorkspace"])
            for key, box in self.locations.items():
                self.sync_list(box, key, [(loc["Name"], loc["Path"]) for loc in self.state[key]])
            gsig = tuple((g["Id"], g["Name"]) for g in self.w["Groups"])
            if self._sidebar_cache.get("groups") != gsig:
                self.groups.clear()
                self.groups.addItem("All tabs", None)
                for g in self.w["Groups"]:
                    self.groups.addItem("● " + g["Name"], g["Id"])
                self._sidebar_cache["groups"] = gsig
            gi = self.groups.findData(self.filter_group)
            if gi < 0 or (self.filter_group and self.t["GroupId"] != self.filter_group):
                self.filter_group = None
                gi = 0
            self.groups.setCurrentIndex(gi)
            self.render_tabs()
            self.show_path()
        finally:
            self.updating = False

    def render_tabs(self):
        groups = {g["Id"]: g for g in self.w["Groups"]}
        tabs = {t["Id"]: t for t in self.w["Tabs"]}
        members = {gid: [] for gid in groups}
        for t in self.w["Tabs"]:
            if t["GroupId"] in members:
                members[t["GroupId"]].append(t)
        specs = []
        def add(t):
            g = groups.get(t["GroupId"])
            specs.append((t["Id"], Path(t["Path"]).name or t["Path"], t["Path"], g["Color"] if g else "", False))
        for key in units(self.w):
            if is_group(key):
                gid = group_id(key)
                if self.filter_group and gid != self.filter_group:
                    continue
                g = groups[gid]
                collapsed = g["Collapsed"] and self.filter_group != gid
                specs.append((key, ("▸ " if collapsed else "▾ ") + g["Name"] + f"  {len(members[gid])}", "Click to collapse or expand", g["Color"], True))
                if not collapsed:
                    for t in members[gid]:
                        add(t)
            elif not self.filter_group:
                add(tabs[key])
        signature = tuple(specs)
        if signature != self._tab_signature:
            self.tabs.setUpdatesEnabled(False)
            try:
                while self.tabs.count():
                    self.tabs.removeTab(0)
                self.tabs.colors.clear()
                for key, label, tip, color, header in specs:
                    i = self.tabs.addTab(label)
                    self.tabs.setTabData(i, key)
                    self.tabs.setTabToolTip(i, tip)
                    if color:
                        self.tabs.colors[key] = color
                    if header:
                        for side in (QTabBar.ButtonPosition.LeftSide, QTabBar.ButtonPosition.RightSide):
                            btn = self.tabs.tabButton(i, side)
                            if btn:
                                self.tabs.setTabButton(i, side, None)
                                btn.hide()
                                btn.deleteLater()
                    else:
                        # Replace platform-dependent close artwork with compact text control.
                        for side in (QTabBar.ButtonPosition.LeftSide, QTabBar.ButtonPosition.RightSide):
                            old = self.tabs.tabButton(i, side)
                            if old:
                                self.tabs.setTabButton(i, side, None)
                                old.hide()
                                old.deleteLater()
                        btn = QToolButton()
                        btn.setText("×")
                        btn.setObjectName("tabClose")
                        btn.setToolTip("Close tab")
                        btn.clicked.connect(lambda checked=False, tid=key: self.close_id(tid))
                        self.tabs.setTabButton(i, QTabBar.ButtonPosition.RightSide, btn)
                self._tab_signature = signature
            finally:
                self.tabs.setUpdatesEnabled(True)
        active = self.t["Id"]
        keys = [self.tabs.tabData(i) for i in range(self.tabs.count())]
        if active not in keys:
            active = group_key(self.t["GroupId"])
        if active in keys:
            self.tabs.setCurrentIndex(keys.index(active))
        self.tabs.update()

    def show_path(self):
        p = self.t["Path"]
        self.address.setText(p)
        if p == self._shown_path:
            return
        self._shown_path = p
        self.search_timer.stop()
        self.search.clear()
        if self.model.nameFilters():
            self.model.setNameFilters([])
        # Keep the filesystem model's cached directory tree across tabs.
        # setRootPath on every switch restarts population/watching on some platforms.
        idx = self.model.index(p) if self._model_started else self.model.setRootPath(p)
        if not idx.isValid():
            idx = self.model.setRootPath(p)
        self._model_started = True
        self.files.setRootIndex(idx)
        if idx.isValid() and self.model.canFetchMore(idx):
            self.model.fetchMore(idx)
        self.files.setEnabled(bool(idx.isValid()))
        self._preview_generation += 1
        self.preview_timer.stop()
        self.preview.clear()
        self.preview_title.setText("Select a file")
        self.future_banner.hide()
        self.message(p if self.files.isEnabled() else "Folder unavailable: " + p)

    def directory_loaded(self, path):
        if os.path.normcase(path) == os.path.normcase(self.t["Path"]):
            self.message(f"{self.model.rowCount(self.files.rootIndex()):,} items · {path}")

    def search_changed(self, value):
        if not self.updating:
            self.coach_search_timer.stop()
            self.coach_bar.clear("no-results")
            self.search_timer.start(150)

    def apply_search(self):
        self.model.setNameFilters(["*" + self.search.text() + "*"] if self.search.text() else [])
        if self.search.text().strip():self.coach_search_timer.start(1000)

    def check_search_results(self):
        if self.search.text().strip() and self.files.rootIndex().isValid() and self.model.rowCount(self.files.rootIndex())==0:
            self.coach_bar.show_event("no-results")

    def navigate(self, path):
        p = os.path.abspath(os.path.expanduser(os.path.expandvars(path.strip().strip('"'))))
        if not os.path.isdir(p):
            self.message("Folder unavailable: " + p)
            self.coach_bar.show_event("invalid-path")
            return
        self.coach_bar.clear("invalid-path")
        self.coach_bar.clear("no-results")
        self.coach_search_timer.stop()
        t = self.t
        if p == t["Path"]:
            return
        t["Back"] = (t["Back"] + [t["Path"]])[-100:]
        t["Forward"] = []
        t["Path"] = p
        self.changed()

    def back(self):
        if self.t["Back"]:
            self.t["Forward"].append(self.t["Path"])
            self.t["Path"] = self.t["Back"].pop()
            self.changed()

    def forward(self):
        if self.t["Forward"]:
            self.t["Back"].append(self.t["Path"])
            self.t["Path"] = self.t["Forward"].pop()
            self.changed()

    def up(self):
        self.navigate(str(Path(self.t["Path"]).parent))

    def refresh(self):
        # QFileSystemModel watches paths; rebuilding its root requests a fresh listing.
        p = self.t["Path"]
        self.model.setRootPath("")
        self.files.setRootIndex(self.model.setRootPath(p))
        self.message("Refreshed " + p)

    def ask(self, title, text, default=""):
        value, ok = QInputDialog.getText(self, title, text, text=default)
        return value.strip() if ok else ""

    def confirm(self, message):
        return QMessageBox.question(self, "Folio", message) == QMessageBox.StandardButton.Yes

    def new_workspace(self):
        name = self.ask("New workspace", "Name")
        if name:
            self.auto_snapshot("Before new workspace")
            self.state["Workspaces"].append(workspace(name, self.t["Path"]))
            self.state["ActiveWorkspace"] = len(self.state["Workspaces"])-1
            self.filter_group = None
            self.changed()

    def switch_workspace(self, i):
        if not self.updating and i >= 0 and i != self.state["ActiveWorkspace"]:
            self.auto_snapshot("Workspace switch")
            self.state["ActiveWorkspace"] = i
            self.filter_group = None
            self.changed()

    def rename_workspace(self):
        name = self.ask("Rename workspace", "Name", self.w["Name"])
        if name:
            self.w["Name"] = name
            self.changed()

    def remove_workspace(self):
        if len(self.state["Workspaces"]) > 1 and self.confirm("Remove this workspace? No files are deleted."):
            self.auto_snapshot("Before workspace removal")
            self.state["Workspaces"].pop(self.state["ActiveWorkspace"])
            self.state["ActiveWorkspace"] = 0
            self.filter_group = None
            self.changed()

    def new_tab(self):
        gid = self.filter_group or self.t["GroupId"]
        t = tab(self.t["Path"], gid)
        for g in self.w["Groups"]:
            if g["Id"] == gid:
                g["Collapsed"] = False
        self.w["Tabs"].append(t)
        self.w["ActiveTab"] = t["Id"]
        self.changed()

    def switch_tab(self, i):
        if not self.updating and i >= 0:
            key = self.tabs.tabData(i)
            if key and not is_group(key) and key != self.w["ActiveTab"]:
                self.w["ActiveTab"] = key
                self.save()
                self.show_path()

    def close_id(self, tid):
        for i in range(self.tabs.count()):
            if self.tabs.tabData(i) == tid:
                self.close_tab(i)
                return

    def close_tab(self, i):
        if i < 0 or len(self.w["Tabs"]) <= 1:
            return
        tid = self.tabs.tabData(i)
        if is_group(tid):
            return
        self.w["Tabs"] = [t for t in self.w["Tabs"] if t["Id"] != tid]
        if self.w["ActiveTab"] == tid:
            self.w["ActiveTab"] = self.w["Tabs"][-1]["Id"]
        self.changed()

    def cycle(self, delta):
        keys = [self.tabs.tabData(i) for i in range(self.tabs.count())]
        indices = [i for i, k in enumerate(keys) if not is_group(k)]
        if indices:
            try:
                i = indices.index(self.tabs.currentIndex())
            except ValueError:
                i = -1 if delta > 0 else 0
            self.tabs.setCurrentIndex(indices[(i + delta) % len(indices)])

    def toggle_group(self, gid):
        g = next((g for g in self.w["Groups"] if g["Id"] == gid), None)
        if g:
            if self.filter_group == gid:
                self.filter_group = None
            g["Collapsed"] = not g["Collapsed"]
            self.changed()

    def tab_dropped(self, source, target, after):
        if move(self.w, source, target, after):
            if source == self.w["ActiveTab"]:
                g = next((g for g in self.w["Groups"] if g["Id"] == self.t["GroupId"]), None)
                if g:
                    g["Collapsed"] = False
            self.filter_group = None
            self.changed()

    def tab_menu(self, point):
        i = self.tabs.tabAt(point)
        if i < 0:
            return
        key = self.tabs.tabData(i)
        m = QMenu(self)
        if is_group(key):
            gid = group_id(key)
            m.addAction("Collapse / expand", lambda: self.toggle_group(gid))
            m.addAction("Group settings…", lambda: self.manage_group(gid))
        else:
            self.tabs.setCurrentIndex(i)
            m.addAction("Assign to group…", self.assign_group)
            m.addAction("Close tab", lambda: self.close_id(key))
        m.exec(self.tabs.mapToGlobal(point))

    def new_group(self):
        name = self.ask("New group", "Group name")
        if name:
            g = {"Id": uid(), "Name": name, "Color": COLORS[len(self.w["Groups"]) % len(COLORS)], "Collapsed": False}
            self.w["Groups"].append(g)
            self.t["GroupId"] = g["Id"]
            self.filter_group = None
            self.changed()

    def assign_group(self):
        gs = self.w["Groups"]
        options = ["No group"] + [f"{i+1}. {g['Name']}" for i,g in enumerate(gs)]
        choice, ok = QInputDialog.getItem(self, "Group tab", "Group", options, 0, False)
        if ok:
            i = options.index(choice)
            self.t["GroupId"] = gs[i-1]["Id"] if i else None
            self.filter_group = None
            self.changed()

    def switch_group(self, i):
        if self.updating or i < 0:
            return
        gid = self.groups.itemData(i)
        if gid is not None:
            matching = [t for t in self.w["Tabs"] if t["GroupId"] == gid]
            if not matching:
                self.message("This group has no tabs")
                self.groups.setCurrentIndex(0)
                return
            if self.t not in matching:
                self.w["ActiveTab"] = matching[0]["Id"]
        self.filter_group = gid
        self.changed()

    def manage_group(self, gid=None):
        gid = gid or self.groups.currentData()
        g = next((g for g in self.w["Groups"] if g["Id"] == gid), None)
        if not g:
            self.message("Select a group first")
            return
        action, ok = QInputDialog.getItem(self, "Group", g["Name"], ["Rename", "Change color", "Remove group"], 0, False)
        if not ok:
            return
        if action == "Rename":
            name = self.ask("Rename group", "Name", g["Name"])
            if not name:
                return
            g["Name"] = name
        elif action == "Change color":
            color, ok = QInputDialog.getItem(self, "Color", "Choose color", list(COLORS), COLORS.index(g["Color"]), False)
            if not ok:
                return
            g["Color"] = color
        elif self.confirm("Remove group? Tabs remain."):
            self.w["Groups"].remove(g)
            for t in self.w["Tabs"]:
                if t["GroupId"] == gid:
                    t["GroupId"] = None
            self.filter_group = None
        self.changed()

    def add_location(self, key):
        name = self.ask("New location", "Name", Path(self.t["Path"]).name or self.t["Path"])
        if name:
            p = self.ask("New location", "Folder path", self.t["Path"])
            if p:
                self.state[key].append({"Name": name, "Path": p})
                self.changed()

    def edit_location(self, key):
        i = self.locations[key].currentRow()
        if i < 0:
            return
        l = self.state[key][i]
        name = self.ask("Edit location", "Name", l["Name"])
        if name:
            p = self.ask("Edit location", "Path", l["Path"])
            if p:
                l.update(Name=name, Path=p)
                self.changed()

    def remove_location(self, key):
        i = self.locations[key].currentRow()
        if i >= 0:
            self.state[key].pop(i)
            self.changed()

    def open_location(self, key):
        i = self.locations[key].currentRow()
        if i >= 0:
            self.navigate(self.state[key][i]["Path"])

    def selected(self):
        return [self.model.filePath(i) for i in self.files.selectionModel().selectedRows(0) if i.isValid()]

    def open_index(self, i):
        if i.isValid():
            p = self.model.filePath(i)
            if os.path.isdir(p):
                self.navigate(p)
            else:
                from .context import record_for
                from .organizer import protected_path,load_settings
                fid,intent=record_for(self.state["Context"],p)
                if fid and fid not in self._memo_shown and intent["memo"] and not protected_path(p,load_settings(self.path).get("protected",[])):
                    self._memo_shown.add(fid)
                    msg=QMessageBox(self);msg.setWindowTitle("Message to Future Me");msg.setTextFormat(Qt.TextFormat.PlainText);msg.setText(intent["memo"]);msg.exec()
                QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    def open_selected(self):
        self.open_index(self.files.currentIndex())

    def apply_theme(self):
        QApplication.instance().setStyleSheet(DARK_STYLE if self.state.get("Theme") == "dark" else STYLE)

    def toggle_theme(self):
        self.state["Theme"] = "light" if self.state.get("Theme") == "dark" else "dark"
        self.apply_theme()
        self.save()

    def toggle_preview(self):
        hidden = not self.preview_panel.isHidden()
        self.state["PreviewHidden"] = hidden
        self.preview_panel.setVisible(not hidden)
        self.save()
        self.select_file()

    def file_menu(self, point):
        idx=self.files.indexAt(point)
        if idx.isValid() and not self.files.selectionModel().isSelected(idx):
            self.files.setCurrentIndex(idx)
        menu=QMenu(self)
        menu.addAction("Open", self.open_selected)
        # The clicked folder, or its parent for a file; empty space uses current tab.
        clicked = Path(self.model.filePath(idx)) if idx.isValid() else Path(self.t["Path"])
        target = clicked.parent if idx.isValid() and not self.model.isDir(idx) else clicked
        menu.addAction("Open PowerShell here", lambda: self.open_powershell(str(target)))
        menu.addAction("Add to Context Lens", self.add_context_selection)
        menu.addAction("Living Documents…", self.open_living)
        menu.addAction("Create next version…", lambda: self.open_living("version"))
        menu.addAction("Create next occurrence…", lambda: self.open_living("occurrence"))
        menu.exec(self.files.viewport().mapToGlobal(point))

    def open_context(self,page=None):
        from .context_ui import ContextCenter
        dialog=ContextCenter(self,self.selected())
        if isinstance(page,int) and not isinstance(page,bool):dialog.tabs.setCurrentIndex(page)
        dialog.exec()
        self.select_file()

    def add_context_selection(self):
        from .context import add
        from .organizer import load_settings
        paths=self.selected()
        if not paths:self.coach_bar.show_event("no-context-selection");return
        for p in paths:
            try:add(self.state["Context"],self.w["Id"],p,load_settings(self.path).get("protected",[]))
            except Exception as exc:self.message(str(exc));continue
        self.save()

    def auto_snapshot(self,label):
        from .context import snapshot
        try:snapshot(self.state["Context"],self.w,label,automatic=True)
        except Exception as exc:self.message(str(exc))

    def capture_context(self):
        from .context import snapshot
        label=self.ask("Context Capture","Snapshot name","Work session")
        if label:
            self.add_context_selection()
            try:snapshot(self.state["Context"],self.w,label);self.save();self.message("Context captured")
            except Exception as exc:self.message(str(exc))

    def open_powershell(self, directory=None):
        from .shell import launch_powershell
        target = directory or self.t["Path"]
        try:
            executable = launch_powershell(target)
            self.message(f"Started {executable} in {target}")
        except (OSError, ValueError) as exc:
            self.message(f"PowerShell: {exc}")
            self.coach_bar.show_event("shell-error")
            QMessageBox.warning(self, "PowerShell", str(exc))

    def open_living(self, action=None):
        from .living_ui import LivingDocuments
        ps=self.selected()
        source=ps[0] if len(ps)==1 and Path(ps[0]).is_file() else None
        try:
            dialog=LivingDocuments(self,source)
            if action in ("version","occurrence"):
                def begin():
                    if source and not dialog.store.for_path(source):
                        if not dialog.new_family():return
                    dialog.copy_dialog(action)
                QTimer.singleShot(0,begin)
            dialog.exec()
        except Exception as exc:self.message(str(exc))

    def open_organizer(self):
        from .organizer_ui import Organizer
        dialog = Organizer(self)
        dialog.exec()
        self.select_file()

    def select_file(self, *_):
        if not hasattr(self, "preview_panel"):
            return
        self._preview_generation += 1
        self.preview_timer.stop()
        ps = self.selected()
        self.preview.clear()
        self.preview_title.setText("Select a file" if not ps else Path(ps[0]).name)
        self.future_banner.hide()
        if len(ps) == 1 and not self.preview_panel.isHidden():
            p = Path(ps[0])
            from .organizer import protected_path, load_settings
            if protected_path(p, load_settings(self.path).get("protected", [])):
                self.preview.setPlainText("Protected file — preview suppressed. Use your approved password manager for credentials.")
                return
            from .context import record_for
            _,intent=record_for(self.state["Context"],p)
            if intent and (intent["memo"] or intent["next"] or intent["due"]):
                self.future_banner.setText("Future Me: "+intent["memo"]+"\nNext: "+intent["next"]+" · Review: "+intent["due"]);self.future_banner.show()
            if p.suffix.lower() in (".md", ".markdown", ".txt", ".log", ".json", ".py", ".yaml", ".yml", ".csv"):
                self.preview_timer.start(100)

    def start_preview(self):
        ps = self.selected()
        if len(ps) != 1 or self.preview_panel.isHidden():
            return
        if self.preview_pool.activeThreadCount():
            self.preview_timer.start(100)
            return
        worker = PreviewWorker(Path(ps[0]), self._preview_generation)
        worker.signals.result.connect(self.finish_preview)
        self.preview_pool.start(worker)

    def finish_preview(self, generation, markdown, content):
        if generation != self._preview_generation or self.preview_panel.isHidden():
            return
        if markdown:
            self.preview.setMarkdown(content)
        else:
            self.preview.setPlainText(content)

    def safe_name(self, name):
        if not name or name in (".", "..") or any(c in name for c in '/\\:*?"<>|'):
            raise ValueError("Invalid file name")
        return name

    def new_folder(self):
        n = self.ask("New folder", "Name")
        if n:
            try:
                (Path(self.t["Path"]) / self.safe_name(n)).mkdir()
            except Exception as exc:
                self.message(exc)

    def rename_file(self):
        ps = self.selected()
        if len(ps) != 1:
            return
        p = Path(ps[0])
        n = self.ask("Rename", "Name", p.name)
        if n and n != p.name:
            try:
                dst = p.with_name(self.safe_name(n))
                if dst.exists():
                    raise FileExistsError(str(dst))
                p.rename(dst)
            except Exception as exc:
                self.message(exc)

    def copy(self):
        ps = self.selected()
        if not ps:
            return
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(p) for p in ps])
        QApplication.clipboard().setMimeData(mime)
        self.cut_paths = set()
        self.message(f"Copied {len(ps)} items")

    def cut(self):
        self.copy()
        self.cut_paths = set(self.selected())
        self.message(f"Cut {len(self.cut_paths)} items")

    def run_job(self, action, message):
        if self.busy:
            self.message("Another file operation is in progress")
            return
        self.busy = True
        self.message(message)
        self.worker = Worker(action)
        self.worker.signals.done.connect(self.job_done)
        QThreadPool.globalInstance().start(self.worker)

    def job_done(self, error):
        self.busy = False
        self.worker = None
        self.message(error or "File operation completed")

    def paste(self):
        mime = QApplication.clipboard().mimeData()
        if mime is None or not mime.hasUrls():
            return
        sources = [Path(u.toLocalFile()) for u in mime.urls() if u.isLocalFile()]
        target = Path(self.t["Path"])
        moving = set(self.cut_paths)
        def job():
            plans = [(src, target / src.name) for src in sources]
            for src, dst in plans:
                if dst.exists() or dst.is_symlink():
                    raise FileExistsError(f"Destination exists: {dst}")
                if src.is_dir() and src.resolve() in dst.resolve().parents:
                    raise ValueError("Cannot copy a folder into itself")
            for src, dst in plans:
                if str(src) in moving:
                    shutil.move(str(src), str(dst))
                elif src.is_symlink():
                    dst.symlink_to(os.readlink(src), target_is_directory=src.is_dir())
                elif src.is_dir():
                    shutil.copytree(src, dst, symlinks=True)
                else:
                    shutil.copy2(src, dst)
        if self.busy:
            self.message("Another file operation is in progress")
            return
        self.cut_paths.clear()
        self.run_job(job, f"Processing {len(sources)} items…")

    def recycle(self):
        ps = self.selected()
        if ps and self.confirm(f"Move {len(ps)} items to the Recycle Bin?"):
            from send2trash import send2trash
            self.run_job(lambda: send2trash(ps), "Moving to Recycle Bin…")

    def scope(self):
        from .backup import SCOPES
        labels=list(SCOPES)
        value, ok = QInputDialog.getItem(self, "Folio Import / Export", "Scope", labels, 0, False)
        return SCOPES[value] if ok else None

    def do_export(self):
        from .backup import bundle
        scope = self.scope()
        if scope:
            path, _ = QFileDialog.getSaveFileName(self, "Export metadata (contains local paths and notes)", f"folio-{scope}.json", "JSON (*.json)")
            if path:
                try:
                    atomic_write(path,bundle(self.state,self.path,scope))
                    self.message("Exported " + scope)
                except Exception as exc:
                    self.message(str(exc))

    def do_import(self):
        from .backup import import_backup
        scope = self.scope()
        if scope:
            path, _ = QFileDialog.getOpenFileName(self, "Import metadata", "", "JSON (*.json)")
            if path:
                try:
                    data=read(path)
                    if scope in ("all","session","context","living","organizer") and not self.confirm("Restore selected metadata scope? Existing settings in that scope may be replaced. No actual files are moved or deleted."):
                        return
                    candidate,recovery=import_backup(self.state,self.path,data,scope)
                    self.state=candidate
                    self.filter_group=None
                    self._shown_path=None
                    self.changed()
                    self.apply_theme()
                    self.preview_panel.setVisible(not self.state.get("PreviewHidden",False))
                    self.coach_bar.clear("import-error")
                    self.message("Imported "+scope+(f" · Recovery: {recovery.name}" if recovery else ""))
                except Exception as exc:
                    self.message(f"Invalid import: {exc}")
                    self.coach_bar.show_event("import-error")

    def open_guide(self,topic=None):
        from .coach_ui import GuideDialog
        dialog=GuideDialog(self,self,topic)
        dialog.exec()
        target=dialog.action
        if target and target.startswith("context:"):self.open_context(int(target.split(":")[1]))
        elif target=="living":self.open_living()
        elif target=="organizer":self.open_organizer()
        elif target=="backup":
            choice,ok=QInputDialog.getItem(self,"Backup","What would you like to do?",["Export metadata","Import metadata"],0,False)
            if ok:(self.do_export if choice=="Export metadata" else self.do_import)()
        elif target=="shell":self.open_powershell()
        elif target=="main":self.address.setFocus()

    def help(self):
        QMessageBox.information(self, "Keyboard shortcuts", "\n".join(f"{key:22} {name}" for key,name,_ in self.shortcuts))

    def closeEvent(self, event):
        if self.busy:
            self.message("Please wait for the file operation to finish")
            event.ignore()
            return
        self.preview_timer.stop()
        self.search_timer.stop()
        self.coach_search_timer.stop()
        self.auto_snapshot("Session closed")
        self.save()
        super().closeEvent(event)


def main():
    if "--software-rendering" in sys.argv:
        os.environ.setdefault("QT_OPENGL", "software")
    app = QApplication(sys.argv)
    app.setApplicationName("Folio")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    smoke = "--smoke-test" in sys.argv
    if smoke:
        from tempfile import TemporaryDirectory
        from PySide6.QtCore import QTimer
        temp = TemporaryDirectory()
        path = Path(temp.name) / "session.json"
    else:
        path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(path.with_suffix(".lock")))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None, "Folio", "Folio is already running, or its session is locked.")
        return 1
    window = Window(path)
    window.show()
    if smoke:
        QTimer.singleShot(400, window.close)
    try:
        return app.exec()
    finally:
        lock.unlock()
        if smoke:
            temp.cleanup()
