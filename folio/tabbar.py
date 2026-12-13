"""Qt Widgets tab strip with painted colored group chips and explicit drag/drop."""
from PySide6.QtCore import QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPen
from PySide6.QtWidgets import QApplication, QTabBar, QStyle, QStyleOptionTab


class GroupTabBar(QTabBar):
    groupClicked = Signal(str)
    dropped = Signal(str, str, bool)
    MIME = "application/x-folio-tab"

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDrawBase(False)
        self.setMovable(False)
        self.setElideMode(Qt.TextElideMode.ElideRight)
        self._pressed = None
        self._start = QPoint()
        self._dragged = False
        self._target = -1
        self._after = False
        self.colors = {}

    def mousePressEvent(self, e):
        self._pressed = self.tabData(self.tabAt(e.position().toPoint())) if e.button() == Qt.MouseButton.LeftButton else None
        self._start = e.position().toPoint()
        self._dragged = False
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._pressed and e.buttons() & Qt.MouseButton.LeftButton and (e.position().toPoint()-self._start).manhattanLength() >= QApplication.startDragDistance():
            self._dragged = True
            drag = QDrag(self)
            mime = QMimeData()
            mime.setData(self.MIME, self._pressed.encode("utf-8"))
            drag.setMimeData(mime)
            drag.exec(Qt.DropAction.MoveAction)
            self._pressed = None
            self._target = -1
            self.update()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        key = self._pressed
        self._pressed = None
        super().mouseReleaseEvent(e)
        if not self._dragged and key and key.startswith("group:") and e.button() == Qt.MouseButton.LeftButton:
            self.groupClicked.emit(key[6:])

    def dragEnterEvent(self, e):
        if e.source() is self and e.mimeData().hasFormat(self.MIME):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.source() is self:
            p = e.position().toPoint()
            self._target = self.tabAt(p)
            self._after = self._target < 0 or p.x() >= self.tabRect(self._target).center().x()
            self.update()
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self._target = -1
        self.update()

    def dropEvent(self, e):
        if e.source() is not self:
            return
        p = e.position().toPoint()
        i = self.tabAt(p)
        target = self.tabData(i) if i >= 0 else ""
        after = i < 0 or p.x() >= self.tabRect(i).center().x()
        source = bytes(e.mimeData().data(self.MIME)).decode("utf-8")
        self._target = -1
        self.dropped.emit(source, target, after)
        e.acceptProposedAction()
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i in range(self.count()):
            key = self.tabData(i)
            color = self.colors.get(key)
            if not color:
                continue
            r = self.tabRect(i).adjusted(3, 3, -3, -3)
            c = QColor(color)
            if isinstance(key, str) and key.startswith("group:"):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawRoundedRect(r, 8, 8)
                p.setPen(QColor("white"))
                p.drawText(r.adjusted(5, 0, -5, 0), Qt.AlignmentFlag.AlignCenter, self.fontMetrics().elidedText(self.tabText(i), Qt.TextElideMode.ElideRight, r.width()-10))
            else:
                p.setPen(QPen(c, 3))
                p.drawLine(r.bottomLeft()+QPoint(5, -1), r.bottomRight()-QPoint(5, 1))
        if self._target >= 0:
            r = self.tabRect(self._target)
            x = r.right() if self._after else r.left()
            p.setPen(QPen(QColor("#2563eb"), 3))
            p.drawLine(x, r.top()+2, x, r.bottom()-2)
        p.end()
