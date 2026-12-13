"""Discoverable goal-based local help and non-modal, dismissible contextual suggestions."""
from __future__ import annotations
from html import escape
from PySide6.QtCore import Qt,QLocale
from PySide6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QListWidget,
    QTextBrowser,QPushButton,QComboBox,QCheckBox,QSplitter)
from .coach import BY_ID,LESSONS,TIPS,search


def preferred_language(state):
    lang=state.get("CoachLanguage")
    return lang if lang in ("en","zh") else ("zh" if QLocale.system().language()==QLocale.Language.Chinese else "en")


class GuideDialog(QDialog):
    def __init__(self,parent,window,topic=None,allowed_targets=None):
        super().__init__(parent);self.window=window;self.action=None;self.allowed_targets=allowed_targets
        self.lang=preferred_language(window.state)
        self.setWindowTitle("Folio Coach · Find help when you need it");self.resize(980,680);self.setMinimumSize(760,480)
        l=QVBoxLayout(self)
        head=QHBoxLayout();self.title=QLabel("Folio Coach");self.title.setStyleSheet("font-size:22px;font-weight:700");head.addWidget(self.title);head.addStretch()
        self.language=QComboBox();self.language.addItem("English","en");self.language.addItem("繁體中文","zh");self.language.setCurrentIndex(self.language.findData(self.lang));head.addWidget(self.language)
        l.addLayout(head)
        self.subtitle=QLabel();self.subtitle.setWordWrap(True);l.addWidget(self.subtitle)
        self.query=QLineEdit();l.addWidget(self.query)
        self.result=QLabel();l.addWidget(self.result)
        split=QSplitter(Qt.Orientation.Horizontal);l.addWidget(split,1)
        self.topics=QListWidget();split.addWidget(self.topics)
        self.content=QTextBrowser();self.content.setOpenLinks(False);self.content.setOpenExternalLinks(False);split.addWidget(self.content);split.setSizes([300,650])
        row=QHBoxLayout()
        self.enabled=QCheckBox();self.enabled.setChecked(window.state.get("CoachEnabled",True));row.addWidget(self.enabled);row.addStretch()
        self.shortcuts=QPushButton();self.prev=QPushButton();self.next=QPushButton();self.launch=QPushButton();self.closebtn=QPushButton();row.addWidget(self.shortcuts);row.addWidget(self.prev);row.addWidget(self.next);row.addWidget(self.launch);row.addWidget(self.closebtn);l.addLayout(row)
        self.query.textChanged.connect(self.refresh);self.language.currentIndexChanged.connect(self.change_language);self.topics.currentRowChanged.connect(self.show_lesson)
        self.prev.clicked.connect(lambda:self.move(-1));self.next.clicked.connect(lambda:self.move(1));self.launch.clicked.connect(self.open_lesson);self.closebtn.clicked.connect(self.reject)
        self.enabled.toggled.connect(self.change_enabled);self.shortcuts.clicked.connect(self.window.help)
        self.items=[];self.translate();self.refresh(topic=topic)

    def tr2(self,en,zh):return zh if self.lang=="zh" else en
    def translate(self):
        self.subtitle.setText(self.tr2("Describe your goal in English or Chinese, then read a short walkthrough. Matching is local and offline; no files or query are transmitted.","用中文或英文說出你想做什麼，找到對應操作教學。搜尋比對在本機執行，不會傳送檔案或查詢。"))
        self.query.setPlaceholderText(self.tr2("What are you trying to do? e.g. next weekly meeting, restore tabs","你想完成什麼？例如：複製下週會議、恢復分頁、整理桌面"))
        self.enabled.setText(self.tr2("Show contextual suggestions when needed","遇到操作問題時顯示情境提示"))
        self.shortcuts.setText(self.tr2("Shortcuts (F1)","快捷鍵 (F1)"));self.prev.setText(self.tr2("Previous","上一項"));self.next.setText(self.tr2("Next","下一項"));self.launch.setText(self.tr2("Open relevant feature","直接前往功能"));self.closebtn.setText(self.tr2("Close","關閉"))
    def change_language(self,*_):
        selected=self.items[self.topics.currentRow()].id if self.items and self.topics.currentRow()>=0 else None
        self.lang=self.language.currentData();self.window.state["CoachLanguage"]=self.lang;self.window.save()
        self.translate();self.refresh(topic=selected)
    def change_enabled(self,checked):
        self.window.state["CoachEnabled"]=checked;self.window.save()
        if not checked:
            for bar in self.window.findChildren(CoachBar):bar.clear()
    def refresh(self,*_,topic=None):
        q=self.query.text();results=search(q);fallback=not results
        self.items=results or list(LESSONS)
        self.topics.blockSignals(True);self.topics.clear()
        for lesson in self.items:self.topics.addItem(self.tr2(lesson.en,lesson.zh))
        idx=next((i for i,l in enumerate(self.items) if l.id==topic),0)
        self.topics.setCurrentRow(idx);self.topics.blockSignals(False)
        self.result.setText(self.tr2("No exact match — browse all topics" if fallback else f"{len(self.items)} topic(s)","沒有完全符合的結果，請瀏覽全部主題" if fallback else f"{len(self.items)} 個主題"))
        self.show_lesson(idx)
    def show_lesson(self,i):
        if i<0 or i>=len(self.items):return
        lesson=self.items[i];steps=self.tr2(lesson.steps_en,lesson.steps_zh);safety=self.tr2(lesson.safety_en,lesson.safety_zh)
        html="<h1>"+escape(self.tr2(lesson.en,lesson.zh))+"</h1><p>"+escape(self.tr2("Follow these steps:","照著這些步驟操作："))+"</p><ol>"
        html+="".join("<li style='margin-bottom:14px'>"+escape(step)+"</li>" for step in steps)+"</ol>"
        if safety:html+="<p><b>"+escape(self.tr2("Keep in mind:","注意："))+"</b> "+escape(safety)+"</p>"
        self.content.setHtml(html)
        self.prev.setEnabled(i>0);self.next.setEnabled(i<len(self.items)-1)
        self.launch.setEnabled(self.allowed_targets is None or lesson.target in self.allowed_targets)
    def move(self,delta):
        i=self.topics.currentRow()+delta
        if 0<=i<len(self.items):self.topics.setCurrentRow(i)
    def open_lesson(self):
        i=self.topics.currentRow()
        if i<0:return
        target=self.items[i].target
        if self.allowed_targets is not None and target not in self.allowed_targets:return
        self.action=target;self.accept()


class CoachBar(QWidget):
    """A single inline message. Shown only after an explicit context signal."""
    def __init__(self,window,help_callback,parent=None):
        super().__init__(parent);self.window=window;self.help_callback=help_callback;self._event_key=None
        row=QHBoxLayout(self);row.setContentsMargins(7,4,7,4)
        label=QLabel("COACH");label.setStyleSheet("font-weight:700;color:#5279aa");row.addWidget(label)
        self.hint=QLabel();self.hint.setTextFormat(Qt.TextFormat.PlainText);self.hint.setWordWrap(True);row.addWidget(self.hint,1)
        self.how=QPushButton("Show steps");self.how.clicked.connect(self.open_help);row.addWidget(self.how)
        close=QPushButton("×");close.setToolTip("Dismiss for this session");close.clicked.connect(self.dismiss);row.addWidget(close)
        self.hide()
    def show_event(self,event):
        if not self.window.coach_policy.allow(event,self.window.state.get("CoachEnabled",True)):return False
        self._event_key=event;_,en,zh=TIPS[event]
        chinese=preferred_language(self.window.state)=="zh"
        self.hint.setText(zh if chinese else en);self.how.setText("查看步驟" if chinese else "Show steps");self.show()
        return True
    def open_help(self):
        if self._event_key:self.help_callback(TIPS[self._event_key][0])
    def dismiss(self):
        self.window.coach_policy.dismiss(self._event_key);self._event_key=None;self.hide()
    def clear(self,event=None):
        if event is None or event==self._event_key:self._event_key=None;self.hide()
