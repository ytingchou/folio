STYLE = """
QMainWindow, QWidget { background:#fbfcfe; color:#27364b; font-family:'Segoe UI', 'Noto Sans', sans-serif; font-size:13px; }
QWidget#sidebar { background:#eef2f7; }
QWidget#top { background:#ffffff; border-bottom:1px solid #e1e7ef; }
QLabel#brand { font-size:23px; font-weight:800; color:#15263d; }
QLabel#muted { color:#65758a; }
QLabel#section { color:#65758a; font-size:11px; font-weight:700; }
QPushButton, QToolButton { border:0; border-radius:7px; padding:7px 11px; background:#edf1f7; }
QPushButton:hover, QToolButton:hover { background:#dce7fa; }
QPushButton:pressed, QToolButton:pressed { background:#bdd3f8; }
QLineEdit, QComboBox { border:1px solid #d8e1ec; border-radius:7px; background:white; padding:7px; }
QLineEdit:focus, QComboBox:focus { border:1px solid #6d9de9; }
QListWidget, QTreeView, QTextBrowser { border:0; background:transparent; outline:0; }
QListWidget::item { padding:8px 9px; border-radius:6px; }
QListWidget::item:selected, QTreeView::item:selected { background:#dbe9ff; color:#174687; }
QTreeView::item { height:29px; border:0; }
QTreeView::item:hover { background:#eef3fb; }
QHeaderView::section { background:#f2f5fa; color:#63738a; border:0; padding:7px; }
QTabBar::tab { background:#edf1f7; padding:9px 13px; margin:2px; border-radius:7px; min-width:72px; }
QTabBar::tab:selected { background:#dbe8ff; color:#194985; font-weight:600; }
QTabBar::tab:hover { background:#e0e9f6; }
QSplitter::handle { background:#e2e8f0; width:1px; }
QStatusBar { background:#f1f4f8; color:#65758a; }
QMenu { background:white; border:1px solid #dce3ed; padding:4px; }
QMenu::item { padding:7px 22px; border-radius:5px; }
QMenu::item:selected { background:#dbe8ff; color:#174687; }
"""

STYLE += """
QLabel { background:transparent; }
QWidget#sidebar, QScrollArea { background:#eef2f7; }
QWidget#previewPanel { background:#f4f7fb; }
QTabBar::tab { min-width:48px; padding:9px 10px; margin:2px; }
QToolButton#tabClose { background:transparent; border:0; padding:0px; font-size:15px; color:#64748b; }
QToolButton#tabClose:hover { background:#d7e1ef; color:#17263c; }
QScrollBar:vertical { background:transparent; width:9px; margin:0; }
QScrollBar::handle:vertical { background:#bdc9d9; border-radius:4px; min-height:20px; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical { background:transparent; }
QTreeView { alternate-background-color:#f4f7fb; }
QTreeView::item { padding:2px; }
"""
DARK_STYLE = STYLE
for light, dark in (
    ("#fbfcfe","#18202c"), ("#ffffff","#202b3a"), ("#eef2f7","#202b3a"),
    ("#f4f7fb","#1d2735"), ("#27364b","#dce7f5"), ("#15263d","#f2f6fc"),
    ("#edf1f7","#2a3747"), ("#dce7fa","#374d69"), ("#bdd3f8","#3c5674"),
    ("#dbe9ff","#304c70"), ("#dbe8ff","#304c70"), ("#194985","#c9e0ff"),
    ("#174687","#c9e0ff"), ("#65758a","#a7b7cb"), ("#64748b","#a7b7cb"),
    ("#63738a","#a7b7cb"), ("#f2f5fa","#263445"), ("#f1f4f8","#202b3a"),
    ("#e1e7ef","#334457"), ("#e2e8f0","#334457"), ("#d8e1ec","#43536a"),
    ("#dce3ed","#43536a"), ("#eef3fb","#29394e"), ("#e0e9f6","#35465e"),
    ("background:white","background:#202b3a"),
):
    DARK_STYLE = DARK_STYLE.replace(light,dark)
