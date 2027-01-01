"""PDF-HT — cửa sổ chính."""
import json
import os
import subprocess
import sys
import traceback

from pdfht.phienban import VERSION


def job():
    """Tiến trình con cho việc nặng (chạy ngầm, không mở cửa sổ)."""
    a = sys.argv[sys.argv.index("--job") + 1:]
    if a[0] == "word":
        from pdfht import wordout
        pages = [int(x) for x in a[3].split(",") if x] if len(a) > 3 else []
        if sys.stdout is None:             # Windows: ứng dụng cửa sổ không có chỗ in ra
            sys.stdout = open(os.devnull, "w")
        wordout.convert(a[1], a[2], pages, lambda k, n, p: print(f"({k}/{n}) Page {p}", flush=True))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__" and "--job" in sys.argv:
    job()

import pymupdf as fitz
from PySide6.QtCore import Qt, QRectF, QPointF, QSize, QTimer, QSettings, QEvent, Signal, QPoint, QVariantAnimation, QObject
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QFont, QPen, QAction, QKeySequence, QShortcut, QIcon, QPixmap, QActionGroup
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QLabel, QTabBar, QSplitter, QComboBox, QSpinBox,
                               QScrollArea, QFrame, QFileDialog, QMessageBox, QMenu, QInputDialog, QLineEdit, QColorDialog, QDoubleSpinBox, QGridLayout, QSizePolicy, QBoxLayout)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from pdfht import theme, icons, ops, fonts, annots, macos, nen, oli
from pdfht.capnhat import Updater
from pdfht.theme import PopButton, ColorDot, ProgressBar
from pdfht.progress import run_task
from pdfht.document import Document, open_any, NeedPassword, Locked, IMG
from pdfht.view import PdfView, THEMES, PX
from pdfht.panels import Side, FindBar, Welcome
from pdfht import dialogs as D
from pdfht.printing import PrintDialog
from pdfht.teach import Casio, Ruler, Protractor, PenBar
from pdfht.feat import Feat, TIPS
from pdfht.gadgets import PageGrid, LockBar
from pdfht import cuaso
from pdfht.cuaso import CuaSo
from pdfht import more, vi, camon, chup, dongho


class Opts:
    """Tuỳ chọn bút, nền, lưới… dùng chung mọi tab."""

    def __init__(self):
        self.s = QSettings("PDF-HT", "PDF-HT")
        self.theme = self.s.value("theme", "Nền trắng")
        if self.theme not in THEMES:
            self.theme = "Nền trắng"
        self.grid, self.grid_size = False, 16
        self.hide = False             # ẩn nét vẽ, chú thích
        k, o, m = (str(self.s.value("oli", "ly4 0 xanh")).split() + ["", "", ""])[:3]      # ô viết: kiểu, cỡ ô mm (0 = tự động), màu
        self.ke = [k if k in oli.KIEU else "ly4", int(o) if o.isdigit() and int(o) in oli.CO else 0, m if m in oli.MAU else "xanh"]
        self.qcolor = QColor(self.s.value("color", "#0B57D0"))
        self.width, self.dash, self.fill = float(self.s.value("width", 2.6)), False, None
        self.hcolor = (1.0, .88, .2)
        self.snap_pt, self.snap_angle = True, False
        self.family, self.fsize, self.bold, self.italic, self.under, self.fcolor = "Times New Roman", 12.0, False, False, False, (0, 0, 0)

    def oli(self, pg):
        """(kiểu, cỡ ô pt, màu) dùng cho trang pg."""
        k, o, m = self.ke
        return k, (o or oli.co_tu_dong(pg)) * oli.MM, m

    @property
    def color(self):
        c = self.qcolor
        return (c.redF(), c.greenF(), c.blueF())


class Header(QWidget):
    H = 48

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setFixedHeight(self.H)
        self.inset = 14
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 8, 10, 0)
        h.setSpacing(0)
        self.sp = QWidget()
        self.sp.setFixedWidth(190)
        self.sp.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        h.addWidget(self.sp)
        self.tabs = []
        self.small = False                      # hẹp quá thì chỉ còn biểu tượng, không ghi tên và số bản
        self.hl = h

    def minimumSizeHint(self):
        return QSize(300, self.H)

    def add_tab(self, t, on):
        b = PopButton(t, None, "tab", checkable=True, on=on)
        b.installEventFilter(self)
        self.tabs.append(b)
        self.hl.addWidget(b)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.MouseButtonDblClick and o in self.tabs:   # nháy đúp tên thẻ: thu gọn / mở lại (như Word)
            self.win.toggle_collapse()
            return True
        return super().eventFilter(o, e)

    def done(self):
        self.more = PopButton("»", None, "tab", "Các thẻ khác", on=self._more)
        self.more.setFixedSize(38, 36)
        self.more.hide()
        self.hl.addWidget(self.more)
        self.hl.addStretch()
        self.mode = PopButton("", "up", "tab", "Thu gọn / mở rộng thanh công cụ", menu=self.win.rmode_menu)
        self.mode.setFixedSize(40, 36)
        self.hl.addWidget(self.mode)

    def _more(self):
        m = QMenu(self)
        for b in self.tabs:
            if b.isHidden():
                m.addAction(b.text(), b.click)
        m.popup(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def set_inset(self, x):
        self.inset = x
        self.fit()
        self.update()

    def fit(self):
        """Cửa sổ hẹp dần: thu khoảng cách giữa các thẻ → bỏ tên phần mềm → thẻ không đủ chỗ gom vào nút »."""
        if not self.tabs or not hasattr(self, "mode"):
            return
        ws = [b.sizeHint().width() - b.pad for b in self.tabs]
        n = len(ws)
        room = lambda small: self.width() - self.inset - (40 if small else 158) - 40 - 16
        self.small = sum(ws) + 10 * n > room(False)
        self.sp.setFixedWidth(self.inset + (40 if self.small else 158))
        have = room(self.small)
        pad = max(10, min(30, (have - sum(ws)) // n))
        show = set(range(n))
        if sum(ws) + pad * n > have:
            have -= self.more.width()
            on = next((k for k, b in enumerate(self.tabs) if b.isChecked()), 0)
            show, used = {on}, ws[on] + pad                  # thẻ đang dùng luôn thấy được
            for k in range(n):
                if k == on:
                    continue
                if used + ws[k] + pad > have:
                    break
                show.add(k)
                used += ws[k] + pad
        for k, b in enumerate(self.tabs):
            if b.pad != pad:
                b.pad = pad
                b.updateGeometry()
            b.setVisible(k in show)
        self.more.setVisible(len(show) < n)

    def cho_ten(self, can=60):
        """Còn chỗ ghi tên tệp ở bên phải các thẻ không."""
        return not self.small and bool(self.tabs) and self.mode.x() - self.tabs[-1].geometry().right() >= can

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QColor(theme.BUR_DD))
        g.setColorAt(.35, QColor(theme.BUR))
        g.setColorAt(1, QColor("#A62B4E"))
        p.fillRect(self.rect(), g)
        x = self.inset
        theme.logo(p, QRectF(x, 11, 28, 28))
        f = QFont(self.font())
        f.setPixelSize(17)
        f.setWeight(QFont.Weight.Black)
        p.setFont(f)
        if self.small:
            return
        p.setPen(QColor("#fff"))
        p.drawText(QPointF(x + 36, 31), "PDF")
        w = p.fontMetrics().horizontalAdvance("PDF")
        p.setPen(QColor("#F4C763"))
        p.drawText(QPointF(x + 36 + w, 31), "-HT")
        w += p.fontMetrics().horizontalAdvance("-HT")
        f.setPixelSize(10)
        p.setFont(f)
        r = QRectF(x + 44 + w, 17, 34, 18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 38))
        p.drawRoundedRect(r, 9, 9)
        p.setPen(QColor("#F9DDA2"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, "v" + VERSION)
        v = self.win.view()
        right = self.tabs[-1].geometry().right() if self.tabs else 0
        if v and self.cho_ten():
            f.setPixelSize(12)
            f.setWeight(QFont.Weight.Medium)
            p.setFont(f)
            p.setPen(QColor(255, 235, 240, 210))
            r = QRectF(right + 16, 0, self.width() - right - 34 - 44, self.height() + 4)
            t = p.fontMetrics().elidedText(("• " if v.doc.dirty else "") + v.doc.title, Qt.TextElideMode.ElideMiddle, int(r.width()))
            p.drawText(r, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, t)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        w = self.window()
        w.showNormal() if w.isMaximized() else w.showMaximized()


class RibbonPage(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rows = []
        self.w = QWidget()
        self.h = QHBoxLayout(self.w)
        self.h.setContentsMargins(8, 2, 8, 0)
        self.h.setSpacing(0)
        self.setWidget(self.w)
        # mũi tên cuộn khi cửa sổ không đủ chỗ cho hết nút
        self.arr = []
        for ic, k, tip in (("prev", -1, "Xem các nút phía trước"), ("next", 1, "Xem các nút còn lại")):
            b = PopButton("", ic, "soft", tip, lambda k=k: self._slide(k), parent=self, size=14)
            b.resize(38, 40)
            b.hide()
            self.arr.append(b)
        sb = self.horizontalScrollBar()
        sb.valueChanged.connect(self._arrows)
        sb.rangeChanged.connect(self._arrows)
        self.an = QVariantAnimation(self)
        self.an.setDuration(260)
        self.an.valueChanged.connect(lambda x: sb.setValue(int(x)))

    def _slide(self, k):
        sb = self.horizontalScrollBar()
        self.an.stop()
        self.an.setStartValue(sb.value())
        self.an.setEndValue(max(0, min(sb.maximum(), sb.value() + k * int(self.width() * .6))))
        self.an.start()

    def _arrows(self, *_):
        sb = self.horizontalScrollBar()
        for b, on, x in ((self.arr[0], sb.value() > 0, 2), (self.arr[1], sb.value() < sb.maximum(), self.width() - 40)):
            b.move(x, 20)
            b.setVisible(on)
            b.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._arrows()

    def group(self, title, *items):
        if self.h.count():
            ln = QFrame()
            ln.setFixedWidth(1)
            ln.setStyleSheet(f"background:{theme.LINE};")
            self.h.addWidget(ln)
        g = QWidget()
        v = QVBoxLayout(g)
        v.setContentsMargins(5, 0, 5, 3)
        v.setSpacing(0)
        h = QHBoxLayout()
        h.setSpacing(0)
        for it in items:
            h.addLayout(it) if isinstance(it, (QGridLayout, QHBoxLayout, QVBoxLayout)) else h.addWidget(it)
        v.addLayout(h)
        self.rows.append(h)
        lb = QLabel(title)
        lb.setObjectName("nhan_nhom")
        lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lb.setStyleSheet(f"color:{theme.MUTED}; font-size:11px;")
        v.addWidget(lb)
        self.h.addWidget(g)

    def done(self):
        self.h.addStretch()

    def set_gon(self, on):
        """Kiểu gọn: nút xếp hai tầng thì dàn thành một hàng (và ngược lại)."""
        def walk(lay):
            for i in range(lay.count()):
                c = lay.itemAt(i).layout()
                if c is None:
                    continue
                if isinstance(c, QGridLayout):
                    flat(c)
                elif isinstance(c, QVBoxLayout) or getattr(c, "was_v", False):
                    if not getattr(c, "was_v", False):
                        c.was_v, c.orig_m, c.orig_s = True, c.contentsMargins(), c.spacing()
                    m = c.orig_m
                    c.setDirection(QBoxLayout.Direction.LeftToRight if on else QBoxLayout.Direction.TopToBottom)
                    c.setSpacing(4 if on else c.orig_s)
                    c.setContentsMargins(m.left(), 0, m.right(), 0) if on else c.setContentsMargins(m)
                walk(c)

        def flat(g):
            if not hasattr(g, "orig"):
                g.orig = [(g.itemAt(i), g.getItemPosition(i)) for i in range(g.count())]
            end = {}
            for _, (r, c, rs, cs) in g.orig:
                end[r] = max(end.get(r, 0), c + cs)
            off, k = {}, 0
            for r in sorted(end):
                off[r], k = k, k + end[r]
            while g.count():
                g.takeAt(0)
            for it, (r, c, rs, cs) in g.orig:
                g.addItem(it, 0, off[r] + c, 1, cs) if on else g.addItem(it, r, c, rs, cs)
            walk(g)
        for h in self.rows:
            walk(h)

    def wheelEvent(self, e):
        d = e.pixelDelta().x() or e.pixelDelta().y() or e.angleDelta().y() / 2
        self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - d))


class PeekWatch(QObject):
    """Theo dõi cú bấm khi thanh nút đang tạm hiện (chế độ chỉ tên thẻ)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def eventFilter(self, o, e):
        t = e.type()
        if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease) and isinstance(o, QWidget) and o.window() is self.win:
            rb, hd = self.win.ribbon, self.win.header
            inside = o is rb or rb.isAncestorOf(o)
            if t == QEvent.Type.MouseButtonPress and not inside and not (o is hd or hd.isAncestorOf(o)):
                QTimer.singleShot(0, lambda: self.win.peek(False))
            elif t == QEvent.Type.MouseButtonRelease and isinstance(o, PopButton) and inside and o._menu is None:
                QTimer.singleShot(120, lambda: self.win.peek(False))
        return False


class RibbonBox(QWidget):
    def paintEvent(self, e):
        p = QPainter(self)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor("#FFF9FA"))
        g.setColorAt(1, QColor("#F8E9EC"))
        p.fillRect(self.rect(), g)
        p.setPen(QColor(theme.LINE))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)


class DocTabs(QTabBar):
    def __init__(self):
        super().__init__()
        self.setTabsClosable(False)
        self.setMovable(False)
        self.setExpanding(False)
        self.setDrawBase(False)
        self.setElideMode(Qt.TextElideMode.ElideMiddle)
        self.hov = -1
        self.keo, self.dang_keo, self.goi_y = None, False, None      # kéo thẻ ra ngoài để tách
        self.nhan = QLabel(self, Qt.WindowType.ToolTip)
        self.nhan.setStyleSheet(f"background:{theme.BUR_D}; color:#fff; padding:7px 12px; font-size:13px; font-weight:600;")
        self.nhan.hide()
        self.setMouseTracking(True)

    closeReq = Signal(int)
    menuReq = Signal(int, QPoint)
    thaReq = Signal(int, QPoint)

    def tabSizeHint(self, i):
        return QSize(min(260, self.fontMetrics().horizontalAdvance(self.tabText(i)) + 96), 34)

    def _x(self, i):
        r = self.tabRect(i)
        return QRectF(r.right() - 25, r.center().y() - 6, 17, 17)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i in range(self.count()):
            r = QRectF(self.tabRect(i)).adjusted(3, 4, -2, 0)
            on = i == self.currentIndex()
            p.setPen(QPen(QColor(theme.LINE), 1))
            p.setBrush(QColor("#FFFFFF" if on else "#F1DFE3"))
            p.drawRoundedRect(r.adjusted(0, 0, 0, 14), 12, 12)
            if on:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.BUR))
                p.drawRoundedRect(QRectF(r.left() + 14, r.top(), r.width() - 28, 3), 1.5, 1.5)
            theme.logo(p, QRectF(r.left() + 9, r.center().y() - 8, 17, 17))
            p.setPen(QColor(theme.BUR_D if on else theme.MUTED))
            t = self.fontMetrics().elidedText(self.tabText(i), Qt.TextElideMode.ElideMiddle, int(r.width() - 62))
            p.drawText(r.adjusted(32, 0, -28, 0), Qt.AlignmentFlag.AlignVCenter, t)
            x = self._x(i)
            if self.hov == i:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.BUR_L))
                p.drawEllipse(x)
            p.drawPixmap(x.topLeft() + QPointF(3.5, 3.5), icons.pixmap("close", 10, "#fff" if self.hov == i else theme.MUTED, "#fff", w=3))

    def mouseMoveEvent(self, e):
        k = next((i for i in range(self.count()) if self._x(i).contains(e.position())), -1)
        if k != self.hov:
            self.hov = k
            self.update()
        if self.keo is not None and e.buttons() & Qt.MouseButton.LeftButton:
            q, g = e.position(), e.globalPosition().toPoint()
            on = not self.rect().adjusted(-30, -30, 30, 30).contains(q.toPoint())
            if on != self.dang_keo:
                self.dang_keo = on
                self.setCursor(Qt.CursorShape.ClosedHandCursor) if on else self.unsetCursor()
                self.nhan.setVisible(on)
            if on:
                self.nhan.setText(self.goi_y(g) if self.goi_y else "")
                self.nhan.adjustSize()
                self.nhan.move(g + QPoint(16, 18))
            return
        super().mouseMoveEvent(e)

    def _thoi_keo(self):
        k, on = self.keo, self.dang_keo
        self.keo, self.dang_keo = None, False
        self.nhan.hide()
        self.unsetCursor()
        return k if on else None

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if e.button() == Qt.MouseButton.LeftButton:
            k = self._thoi_keo()
            if k is not None and k < self.count():
                g = e.globalPosition().toPoint()
                QTimer.singleShot(0, self, lambda: self.thaReq.emit(k, g))

    def contextMenuEvent(self, e):
        k = self.tabAt(e.pos())
        if k >= 0:
            self.menuReq.emit(k, e.globalPos())

    def leaveEvent(self, e):
        self.hov = -1
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            return
        for i in range(self.count()):
            if self._x(i).contains(e.position()) or (e.button() == Qt.MouseButton.MiddleButton and self.tabRect(i).contains(e.position().toPoint())):
                self.closeReq.emit(i)
                return
        super().mousePressEvent(e)
        k = self.tabAt(e.position().toPoint())
        self.keo = k if e.button() == Qt.MouseButton.LeftButton and k >= 0 else None


class Main(CuaSo, Feat, QMainWindow):
    gom, gom_tm, gom_dlg = {}, {}, {}            # tệp gửi tới từ menu chuột phải (chung mọi cửa sổ)

    def __init__(self):
        super().__init__()
        self.o = Opts()
        self.setWindowTitle("PDF-HT")
        self.setMinimumSize(460, 400)          # đủ hẹp để đặt cạnh Word khi chia đôi, chia ba màn hình
        self.resize(1360, 880)
        self.views = []
        self.feat_init()
        self.updater = Updater.chung()
        self.full = False
        self.native_top = False
        try:
            if not nen.MAC:
                raise AttributeError
            self.setWindowFlag(Qt.WindowType.ExpandedClientAreaHint, True)
            self.setWindowFlag(Qt.WindowType.NoTitleBarBackgroundHint, True)
            self.native_top = True
        except AttributeError:
            pass
        c = QWidget()
        c.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        self.setCentralWidget(c)
        self.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        v = QVBoxLayout(c)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.header = Header(self)
        self.header.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        v.addWidget(self.header)
        self.ribbon = RibbonBox()
        rl = QVBoxLayout(self.ribbon)
        rl.setContentsMargins(0, 0, 0, 1)
        self.rstack = QStackedWidget()
        self.rstack.setFixedHeight(102)
        rl.addWidget(self.rstack)
        v.addWidget(self.ribbon)
        self.tabs = DocTabs()
        self.tabs.currentChanged.connect(self._tab)
        self.tabs.closeReq.connect(self.dong_the)
        self.tabs.menuReq.connect(self._menu_the)
        self.tabs.thaReq.connect(self._tha_the)
        self.tabs.goi_y = self._goi_y_keo
        v.addWidget(self.tabs)
        self.lockbar = LockBar(self)
        v.addWidget(self.lockbar)
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setHandleWidth(1)
        self.side = Side()
        self.split.addWidget(self.side)
        self.stack = QStackedWidget()
        self.stack.setMinimumWidth(140)
        self.split.addWidget(self.stack)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([244, 1100])
        self.split.setCollapsible(0, False)
        v.addWidget(self.split, 1)
        self.welcome = Welcome(self)
        self.stack.addWidget(self.welcome)
        self._status(v)
        self.toolbtn = {}
        self._lenh_cua_so()
        self._ribbons()
        self._menus()
        self._keys()
        self.pgrid = PageGrid(self, self.stack)
        self.find = FindBar(self, self.stack)
        self.ntm = QTimer(self)
        self.ntm.setSingleShot(True)
        self.ntm.timeout.connect(self._notes)
        self.side.shown.connect(lambda k: k == 3 and self._notes())
        self.side.goNote.connect(self._go_note)
        self.side.delNote.connect(lambda i, x: self.view() and self.view()._del_annot(i, x))
        self.casio = self.ruler = self.prot = self.penbar = None
        self.side.goHit.connect(lambda k: self.view() and self.view().show_hit(k))
        self.side.goPage.connect(lambda i: self.view() and self.view().goto(i))
        th = self.side.thumbs
        th.go.connect(lambda i: self.view() and self.view().goto(i))
        th.reorder.connect(self.reorder)
        th.menu.connect(self._thumb_menu)
        self.side.b_addmark.clicked.connect(self.add_bookmark)
        self.side.b_delmark.clicked.connect(self.del_bookmark)
        self.setAcceptDrops(True)
        self.reading_on = False
        self.rprev = "day"
        self._watch = PeekWatch(self)
        self.set_ribbon(0)
        self.set_rmode(self.o.s.value("rmode", "day"), save=False)
        self.side.opened.connect(self._side_changed)
        if self.o.s.value("cot_trai", "hien") == "an":
            self.side.set_open(False)
        g = self.o.s.value("geo")
        if g:
            self.restoreGeometry(g)
        self._insets()
        self.stack.setFocus()

    def _insets(self):
        # chừa chỗ cho 3 nút đỏ-vàng-xanh của macOS
        self.header.set_inset(84 if self.native_top and not self.isFullScreen() else 16)
        if self.native_top and self.isVisible():
            macos.hide_title(self)

    def showEvent(self, e):
        super().showEvent(e)
        self._vao()
        QTimer.singleShot(0, self, self._insets)

    # ------------------------------------------------------------------ dựng giao diện
    def _status(self, v):
        w = QWidget()
        w.setFixedHeight(40)
        w.setStyleSheet(f"background:{theme.PANEL};")
        self.status = w
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 0, 12, 0)
        h.setSpacing(4)
        self.msg = QLabel("Sẵn sàng.")
        self.msg.setStyleSheet(f"color:{theme.MUTED}; font-size:12px;")
        self.msg.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)      # câu báo dài không được đẩy rộng cửa sổ
        h.addWidget(self.msg, 1)
        self.b_dh = PopButton("", "timer", "icon", "Đồng hồ đang đếm. Bấm để mở lại.", lambda: dongho.vao(self), size=16)
        self.b_dh.hide()
        h.addWidget(self.b_dh)
        dongho.DongHo.chung().doi.connect(self._dong_ho)
        self.mini = ProgressBar(height=10, text=False)
        self.mini.setFixedWidth(130)
        self.mini.hide()
        h.addWidget(self.mini)
        go = lambda f: (lambda: self.view() and self.view().goto(f(self.view())))
        self.b_first = PopButton("", "first", "icon", "Trang đầu", go(lambda v: 0), size=14)
        self.b_last = PopButton("", "last", "icon", "Trang cuối", go(lambda v: 10 ** 6), size=14)
        h.addWidget(self.b_first)
        h.addWidget(PopButton("", "prev", "icon", "Trang trước (←)", go(lambda v: v.cur - 1), size=14))
        self.pg = QSpinBox()
        self.pg.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.pg.setFixedWidth(54)
        self.pg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pg.setStyleSheet("padding:3px 2px;")
        self.pg.setKeyboardTracking(False)
        self.pg.valueChanged.connect(lambda k: self.view() and k - 1 != self.view().cur and self.view().goto(k - 1))
        h.addWidget(self.pg)
        self.pgn = QLabel("/ 0")
        h.addWidget(self.pgn)
        h.addWidget(PopButton("", "next", "icon", "Trang sau (→)", go(lambda v: v.cur + 1), size=14))
        h.addWidget(self.b_last)
        h.addSpacing(8)
        h.addWidget(PopButton("", "zoomout", "icon", "Thu nhỏ (⌘−)", lambda: self.zoom(1 / 1.15), size=16))
        self.zb = QComboBox()
        self.zb.setEditable(True)
        self.zb.setFixedWidth(98)
        self.zb.addItems(["50%", "75%", "100%", "125%", "150%", "200%", "300%", "400%"])
        self.zb.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.zb.textActivated.connect(self._zoom_text)
        self.zb.lineEdit().returnPressed.connect(lambda: self._zoom_text(self.zb.currentText()))
        h.addWidget(self.zb)
        h.addWidget(PopButton("", "zoomin", "icon", "Phóng to (⌘+)", lambda: self.zoom(1.15), size=16))
        h.addSpacing(6)
        self.thb = QComboBox()
        self.thb.addItems(list(THEMES))
        self.thb.setCurrentText(self.o.theme)
        self.thb.setFixedWidth(124)
        self.thb.currentTextChanged.connect(self.set_theme)
        h.addWidget(self.thb)
        v.addWidget(w)

    def rb(self, text, ic, fn, tip="", tool=None, menu=None, check=False):
        b = PopButton(text, ic, "ribbon", tip or text.replace("\n", " "), fn if menu is None else None, checkable=tool is not None or check, menu=menu)
        if tool:
            self.toolbtn.setdefault(tool, []).append(b)
        return b

    def duo(self, *rows):
        """Nút nhỏ xếp hai hàng."""
        v = QVBoxLayout()
        v.setSpacing(0)
        v.setContentsMargins(0, 0, 0, 0)
        for r in rows:
            t, ic, fn, *k = r
            tip, tool, menu, check = k + ["", None, None, False][len(k):]
            b = PopButton(t, ic, "mini", tip or t, fn if menu is None else None, checkable=tool is not None or check, menu=menu)
            b.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
            if tool:
                self.toolbtn.setdefault(tool, []).append(b)
            v.addWidget(b)
        return v

    def menu_of(self, *items):
        m = QMenu(self)
        for it in items:
            if it is None:
                m.addSeparator()
            else:
                m.addAction(it[0], lambda f=it[1]: f())
        return m

    def _ribbons(self):
        self.rmode_menu = QMenu(self)
        self.rmode_acts = {}
        g = QActionGroup(self)
        for m, t in self.RMODES.items():
            a = self.rmode_menu.addAction(t, lambda m=m: self.set_rmode(m))
            a.setCheckable(True)
            g.addAction(a)
            self.rmode_acts[m] = a
        self.rmode_menu.addSeparator()
        self.side_act = self.rmode_menu.addAction("Ẩn khung bên trái", self.toggle_side)
        self.rmode_menu.addAction(nen.keys("Chế độ đọc (ẩn cả cột trang)   ⌘R"), self.reading)
        R, M = self.rb, self.duo
        T = lambda k: (lambda: self.tool(k))
        V = lambda f: (lambda: self.view() and f(self.view()))
        names = ["Trang chủ", "Chỉnh sửa", "Vẽ & Chú thích", "Công cụ trang", "Biểu mẫu", "Chuyển đổi", "Bảo vệ", "Tiện ích", "Dạy học", "Trợ giúp"]
        pages = []
        # --- Trang chủ
        p = RibbonPage()
        self.rec_menu = QMenu(self)
        self.b_undo, self.b_redo = R("Hoàn tác", "undo", self.undo, "Hoàn tác (⌘Z)"), R("Làm lại", "redo", self.redo, "Làm lại (⇧⌘Z)")
        p.group("Tệp", R("Mở", "open", self.open_dialog, "Mở tệp (⌘O)"), R("Lưu", "save", self.save, "Lưu (⌘S)"),
                R("In", "print", self.print_, "In (⌘P)"),
                M(("Lưu thành", "saveas", self.save_as, "Lưu thành (⇧⌘S)"),
                  ("Tạo mới", "blank", None, "Tạo tệp PDF mới", None, self.menu_of(("Trang trắng, giấy ô li, phiếu trắc nghiệm…", self.new_pdf), ("Bảng trắng", self.whiteboard), ("Từ bộ nhớ tạm (ảnh, chữ vừa chép)", self.from_clipboard),
                                                        None, ("Từ Word, Excel, PowerPoint…", self.to_pdf), ("Từ ảnh…", self.img2pdf), ("Ghép nhiều tệp…", self.merge))))
                )
        p.group("Công cụ", R("Chọn", "select", T("select"), "Chọn, bôi đen chữ (Q)", "select"), R("Bàn tay", "hand", T("hand"), "Kéo trang (W)", "hand"),
                R("Chỉnh sửa", "edit", T("edit"), "Sửa nội dung (E)", "edit"),
                R("Chụp vùng", "camera", self.chup_vung, "Kéo chọn một vùng, ảnh vào thẳng bộ nhớ tạm để ⌘V dán sang Word, Zalo (⇧⌘X)"))
        p.group("Xem", M(("Phóng to", "zoomin", lambda: self.zoom(1.15)), ("Thu nhỏ", "zoomout", lambda: self.zoom(1 / 1.15))),
                M(("Vừa rộng", "fitw", V(lambda v: v.set_fit("width"))), ("Vừa trang", "fitp", V(lambda v: v.set_fit("page")))),
                R("Hai trang", "two", V(lambda v: v.set_two(not v.two))), R("Toàn\nmàn hình", "full", self.present, "Toàn màn hình (F11)"),
                R("Cửa sổ", "cuaso", None, "Mở theo thẻ hay mỗi tệp một cửa sổ, tách thẻ, gộp cửa sổ", menu=self.menu_cua_so(QMenu(self))))
        p.group("Trang", R("Xoay trang", "rotate", lambda: self.rotate_quick()), R("Lưới trang", "pgrid", self.toggle_pagegrid, "Xem mọi trang dạng lưới để chọn, kéo đổi thứ tự"))
        p.group("Tìm & đọc", R("Tìm", "search", lambda: self.open_find(False), "Tìm (⌘F)"), R("Thay thế", "replace", lambda: self.open_find(True), "Thay thế (⌥⌘F)"),
                R("Chế độ đọc", "read", self.reading, "Ẩn bớt thanh công cụ (⌘R)"))
        p.group("Hoàn tác", self.b_undo, self.b_redo)
        pages.append(p)
        # --- Chỉnh sửa
        p = RibbonPage()
        f = QComboBox()
        for t, k in (("Tất cả", "all"), ("Chữ", "text"), ("Ảnh", "image"), ("Hình vẽ", "shape")):
            f.addItem(t, k)
        f.currentIndexChanged.connect(lambda *_: [setattr(v, "filter", f.currentData()) for v in self.views])
        self.filt = f
        fv = QVBoxLayout()
        fv.setContentsMargins(4, 10, 4, 10)
        fl = QLabel("Đối tượng:")
        fl.setStyleSheet("font-size:11px;")
        fv.addWidget(fl)
        fv.addWidget(f)
        p.group("Chỉnh sửa", R("Sửa\nnội dung", "edit", T("edit"), "Bấm chọn, kéo di chuyển, nháy đúp để sửa chữ (E)", "edit"), fv,
                R("Thêm chữ", "addtext", T("addtext"), "Bấm vào trang để gõ chữ", "addtext"), R("Công thức", "formula", self.formula, "Chèn công thức LaTeX"),
                R("Chèn ảnh", "image", self.add_image), R("Liên kết", "link", T("link"), "Kéo khung để gắn liên kết tới trang web hoặc tới trang khác", "link"))
        g = QGridLayout()
        g.setContentsMargins(4, 4, 4, 2)
        g.setSpacing(3)
        self.fam = QComboBox()
        self.fam.addItem("Giữ font gốc", None)
        for x in fonts.FAMILIES:
            self.fam.addItem(x, x)
        self.fam.setFixedWidth(214)
        self.fsz = QDoubleSpinBox()
        self.fsz.setRange(4, 200)
        self.fsz.setDecimals(1)
        self.fsz.setValue(12)
        self.fsz.setFixedWidth(78)
        self.fsz_touched = False
        self.fsz.valueChanged.connect(lambda: setattr(self, "fsz_touched", True))
        g.addWidget(self.fam, 0, 0, 1, 4)
        g.addWidget(self.fsz, 0, 4)
        self.bB, self.bI, self.bU = (PopButton(t, None, "icon", tip, checkable=True, size=16) for t, tip in (("B", "Đậm (⌘B)"), ("I", "Nghiêng (⌘I)"), ("U", "Gạch chân (⌘U)")))
        self.bB.clicked.connect(lambda: self._fmt("bold"))
        self.bI.clicked.connect(lambda: self._fmt("italic"))
        self.bU.clicked.connect(lambda: self._fmt("underline"))
        self.fdot = ColorDot("#000000", lambda c: self._pick_font_color(), d=28)
        self.fdot.setToolTip("Màu chữ")
        for k, b in enumerate((self.bB, self.bI, self.bU, self.fdot)):
            g.addWidget(b, 1, k)
        self.b_apply = PopButton("Áp dụng", None, "primary", "Áp dụng định dạng cho phần đang chọn", self.apply_fmt)
        self.b_apply.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        g.addWidget(self.b_apply, 1, 4)
        p.group("Định dạng chữ", g)
        p.group("Đối tượng chọn", R("Nhân bản", "copy", V(lambda v: v.duplicate()), "Nhân bản (⌘D)"), R("Xoá", "trash", V(lambda v: v.delete_sel()), "Xoá (Delete)"))
        p.group("Chữ trên trang", R("Tô sáng", "hl", V(lambda v: v.mark("hl")), "Bôi đen chữ bằng công cụ Chọn rồi bấm"),
                M(("Gạch chân", "underline", V(lambda v: v.mark("underline"))), ("Gạch ngang", "strike", V(lambda v: v.mark("strike")))),
                M(("Gạch sóng", "wave", V(lambda v: v.mark("wave"))), ("Ghi chú", "note", T("note"), "Bấm vào trang để đặt ghi chú", "note")))
        p.group("Dấu trang & liên kết", M(("Dấu trang tự động", "bookmark", self.auto_marks, "Dò Chương, Bài… để tạo mục lục"), ("Liên kết tự động", "web", self.auto_links, "Biến địa chỉ web, email thành liên kết")))
        p.group("Hoàn tác", M(("Hoàn tác", "undo", self.undo), ("Làm lại", "redo", self.redo)))
        pages.append(p)
        # --- Viết & Vẽ
        p = RibbonPage()
        p.group("Bút", R("Bút viết", "pen", T("pen"), "Bút (B). Vẽ xong giữ yên 0,6 giây để nắn thành đường thẳng, tròn, tam giác…", "pen"),
                R("Tô sáng", "marker", T("marker"), "Bút dạ quang (M)", "marker"), R("Tẩy nét", "eraser", T("eraser"), "Tẩy (X)", "eraser"),
                R("Chọn/Sửa", "select", T("edit"), "Chọn để di chuyển, co giãn", "edit"), R("Ô viết", "oli", None, self.OLI_TIP, menu=self.menu_oli()))
        g = QGridLayout()
        g.setContentsMargins(4, 5, 4, 2)
        g.setSpacing(1)
        self.dots = []
        for k, c in enumerate(("#0B57D0", "#D32F2F", "#111111", "#0E9F6E", "#E08A00", "#7B1FA2")):
            d = ColorDot(c, self.set_color, d=26)
            self.dots.append(d)
            g.addWidget(d, 0, k)
        g.addWidget(PopButton("", "palette", "icon", "Màu khác…", self._pick_color, size=17), 0, 6)
        hw = QHBoxLayout()
        hw.setSpacing(0)
        self.wb = {}
        for w in (1.5, 2.6, 4.5):
            b = PopButton(f"{w:g}", None, "icon", f"Nét {w:g} pt", lambda w=w: self.set_width(w), checkable=True, size=10)
            hw.addWidget(b)
            self.wb[w] = b
        self.b_dash = PopButton("", "dash", "icon", "Nét đứt", lambda: self._flag("dash"), checkable=True, size=16)
        self.b_fill = PopButton("", "fill", "icon", "Tô màu bên trong hình", lambda: self._flag("fill"), checkable=True, size=16)
        hw.addWidget(self.b_dash)
        hw.addWidget(self.b_fill)
        g.addLayout(hw, 1, 0, 1, 7)
        p.group("Màu & nét", g)
        m = QMenu(self)
        for nm in annots.SHAPES:
            m.addAction(nm, lambda nm=nm: self.tool("shape:" + nm))
        self.shape_btn = R("Hình\nđặc biệt", "star", None, "Oxy, parabol, hình khối, hình học…", menu=m)
        p.group("Hình", R("Đoạn thẳng", "line", T("line"), "", "line"), M(("Mũi tên", "arrow", T("arrow"), "", "arrow"), ("Hai đầu", "darrow", T("darrow"), "", "darrow")),
                M(("Tròn", "oval", T("oval"), "Giữ Shift để vẽ tròn đều", "oval"), ("Chữ nhật", "rect", T("rect"), "", "rect")), 
                M(("Tam giác", "tri", T("tri"), "", "tri"), ("Bình hành", "para", T("para"), "", "para")), R("Đa giác", "poly", T("poly"), "Bấm từng đỉnh; bấm lại đỉnh đầu để khép kín", "poly"), self.shape_btn)
        sy = QMenu(self)
        for gname, cs in more.SYMBOLS.items():
            sm = sy.addMenu(gname)
            for ch in cs.split():
                sm.addAction(ch, lambda ch=ch: self.symbol(ch))
        sy.addSeparator()
        sy.addAction("Số thứ tự 1, 2, 3…", lambda: self.badge(False))
        sy.addAction("Chữ cái A, B, C…", lambda: self.badge(True))
        p.group("Chú thích", R("Con dấu", "stamp", self.stamp, "Đóng dấu: Đã duyệt, Đã chấm, dấu ảnh…"), R("Chữ kí", "signature", self.signature, "Kí tay bằng chuột hoặc ảnh chữ kí"),
                M(("Ghi chú", "note", T("note"), "Bấm vào trang để đặt ghi chú", "note"), ("Lời chú", "callout", T("callout"), "Mũi tên kèm chữ", "callout")),
                M(("Tô vùng", "area", T("area"), "Kéo khung tô sáng (dùng cho bản scan)", "area"), ("Tô kết quả tìm", "hl", self.mark_hits, "Tô sáng mọi chỗ vừa tìm thấy")),
                M(("Kí hiệu", "omega", None, "Kí hiệu toán, số thứ tự, chữ cái", None, sy),
                  ("Đo", "measure", None, "Đo độ dài", None, self.menu_of(("Đo độ dài", T("measure")), ("Đặt tỉ lệ…", self.set_scale)))))
        sn = M(("Hút điểm", "snap", lambda: self._flag("snap_pt"), "Bắt dính vào đầu mút, trung điểm, lưới", None, None, True), ("Hút góc", "angle", lambda: self._flag("snap_angle"), "Bắt góc bội 15°", None, None, True))
        self.b_snap, self.b_ang = sn.itemAt(0).widget(), sn.itemAt(1).widget()
        self.b_snap.setChecked(True)
        self.b_hide = R("Ẩn nét", "eye", self.hide_annots, "Ẩn/hiện mọi nét vẽ, chú thích", check=True)
        p.group("Hỗ trợ", sn, self.b_hide, M(("Danh sách", "comments", self.list_comments, "Danh sách chú thích ở cột trái"), ("Tổng hợp", "pdf2txt", self.sum_comments, "Gom mọi chú thích thành văn bản")))
        m = QMenu(self)
        m.addAction("Xoá nét vẽ trang này", lambda: self.clear_drawing(False))
        m.addAction("Xoá nét vẽ cả tệp…", lambda: self.clear_drawing(True))
        p.group("Xoá", M(("Hoàn tác", "undo", self.undo), ("Làm lại", "redo", self.redo)), R("Xoá\nnét vẽ", "trash", None, "Xoá nét vẽ, chú thích", menu=m))
        pages.append(p)
        # --- Công cụ trang
        p = RibbonPage()
        p.group("Kết hợp", R("Ghép tệp", "merge", self.merge), R("Chèn từ tệp", "insert", lambda: self.insert(False)), M(("Trang trắng", "blank", lambda: self.insert(True)), ("Trộn xen kẽ", "mix", self.mix_pages, "Ghép mặt trước với mặt sau khi quét hai lượt")))
        p.group("Tách", R("Tách PDF", "split", self.split_pdf), M(("Trích xuất", "extract", self.extract), ("Theo dấu trang", "splitmark", self.split_marks, "Tách theo dấu trang")))
        self.b_pgrid = R("Lưới trang", "pgrid", self.toggle_pagegrid, "Xem mọi trang dạng lưới để chọn, kéo đổi thứ tự", check=True)
        p.group("Sắp xếp", self.b_pgrid, R("Xoay trang", "rotate", self.rotate), R("Xoá trang", "trash", self.del_pages), R("Thay thế", "replacepg", self.replace_pages, "Thay trang bằng trang của tệp khác"),
                M(("Di chuyển", "move", self.move_pages), ("Nhân bản", "pages", self.dup_pages)), M(("Đảo ngược", "reverse", self.reverse_pages, "Trang cuối lên đầu"), ("Hoán đổi", "swap", self.swap_pages, "Đổi chỗ hai trang")))
        p.group("Khổ trang", M(("Cắt lề", "crop", self.crop), ("Khổ giấy", "fitp", self.page_size, "Đổi khổ A4, A5, A3…")))
        p.group("Trang trí", R("Đánh số\ntrang", "number", self.number), R("Đầu & chân\ntrang", "headfoot", self.headfoot), R("Hình mờ", "watermark", self.watermark, "Đóng chữ hoặc logo chìm"),
                M(("Nền trang", "fill", self.background), ("Số Bates", "bates", self.bates, "Đánh mã số trang liên tục HT000001")),
                M(("Gỡ bỏ", "broom", None, "Gỡ hình mờ, nền, đầu/chân trang", None, self.menu_of(("Gỡ hình mờ", lambda: self.peel("Watermark", "hình mờ")), ("Gỡ nền trang", lambda: self.peel("Background", "nền trang")),
                   ("Gỡ đầu & chân trang", lambda: self.peel("HeadFoot", "đầu & chân trang")), ("Gỡ số Bates", lambda: self.peel("Bates", "số Bates")))),
                  ("Nén tệp", "compress", self.compress, "Giảm dung lượng")), M(("Làm phẳng", "flatten", self.flatten, "Gắn chết nét vẽ, con dấu, ô biểu mẫu vào trang")))
        pages.append(p)
        # --- Biểu mẫu
        p = RibbonPage()
        F = lambda k, t, tip: R(t, "field_" + k, T("field:" + k), tip, "field:" + k)
        p.group("Điền mẫu", R("Đánh ✓", "check", lambda: self.mark_tool("check"), "Bấm vào trang để đánh dấu ✓"), M(("Dấu ✗", "cross", lambda: self.mark_tool("cross")), ("Ô vuông", "box", lambda: self.mark_tool("box"))),
                M(("Gạch —", "minus", lambda: self.mark_tool("dash")), ("Chấm ●", "dot", lambda: self.mark_tool("dot"))), R("Thêm chữ", "addtext", T("addtext"), "Bấm vào trang để gõ chữ", "addtext"),
                R("Chữ kí", "signature", self.signature), M(("Ngày hôm nay", "date", self.date_tool), ("Chữ nhanh", "quick", None, "Các câu hay dùng", None, self.quick_menu())))
        p.group("Đặt ô biểu mẫu", F("text", "Ô chữ", "Kéo khung để tạo ô gõ chữ"), F("check", "Ô đánh\ndấu", "Kéo khung để tạo ô đánh dấu"), F("radio", "Nút chọn", "Chỉ chọn một trong nhóm"),
                F("combo", "Danh sách\nthả", "Bấm để xổ danh sách"), F("list", "Danh sách", "Danh sách hiện sẵn"), R("Dò ô\ntự động", "field_auto", self.detect_fields, "Biến chỗ chấm …… thành ô gõ chữ"),
                R("Sửa ô", "edit", T("edit"), "Di chuyển, co giãn, xoá ô", "edit"))
        p.group("Dữ liệu", R("Xoá phần\nđã điền", "broom", self.reset_form), R("Gộp phiếu\n→ Excel", "excel", self.forms_excel, "Gom câu trả lời từ nhiều tệp PDF vào một bảng"), R("Làm phẳng", "flatten", self.flatten))
        p.group("Giấy mẫu", R("Phiếu trắc\nnghiệm", "blank", self.new_pdf, "Giấy ô li, kẻ ngang, phiếu trả lời trắc nghiệm"))
        pages.append(p)
        # --- Chuyển đổi
        p = RibbonPage()
        p.group("Sang PDF", R("Word, Excel\n→ PDF", "word2pdf", self.to_pdf, "Chuyển hàng loạt sang PDF"), R("Ảnh → PDF", "img2pdf", self.img2pdf), R("Từ bộ nhớ\ntạm", "clip", self.from_clipboard, "Ảnh hoặc chữ vừa sao chép → PDF"))
        E = lambda k: (lambda: self.export(k))
        p.group("Từ PDF", R("PDF → Word", "pdf2word", self.pdf2word), R("PDF → Excel", "excel", E("excel"), "Lấy bảng trong PDF ra Excel"), R("PDF →\nPowerPoint", "ppt", E("pptx")), R("PDF → Ảnh", "pdf2img", self.pdf2img),
                R("PDF → Chữ", "pdf2txt", self.pdf2txt), R("Trang web", "web", E("html"), "PDF → HTML"),
                R("Loại khác", "more", None, "RTF, CSV, Markdown, JSON", menu=self.menu_of(("RTF (mở bằng Word, Pages)", E("rtf")), ("CSV (bảng)", E("csv")), ("Markdown", E("md")), ("JSON", E("json")))))
        p.group("Khác", R("Lấy ảnh\ntrong tệp", "image", self.save_images, "Lưu riêng các ảnh nằm trong PDF"), R("Nhận dạng\nchữ (OCR)", "ocr", self.ocr, "Biến bản scan thành tìm được, chép được"), R("Hàng loạt", "batch", self.batch, "Làm một việc cho nhiều tệp"))
        pages.append(p)
        # --- Bảo vệ
        p = RibbonPage()
        rm = self.menu_of(("Từ khoá…", lambda: self.redact_find()), None, *[(n, lambda n=n, x=x: self.redact_find(x, n)) for n, x in more.PRIVATE.items()])
        p.group("Che nội dung", R("Che vùng", "redact", T("redact"), "Kéo khung quanh phần cần che", "redact"), R("Che theo\ntừ khoá", "search", None, "Tìm và đánh dấu để che", menu=rm),
                R("Xoá hẳn", "trash", self.redact_apply, "Xoá vĩnh viễn nội dung đã đánh dấu"), M(("Bỏ đánh dấu", "undo", self.redact_cancel), ("Phủ trắng", "white", T("white"), "Phủ trắng lên trang (chỉ che mắt, không xoá chữ bên dưới)", "white")))
        p.group("Mật khẩu", R("Đặt\nmật khẩu", "lock", self.password, "Mật khẩu mở tệp, mật khẩu quyền (khoá in, chép, sửa)"), R("Gỡ\nmật khẩu", "unlock", self.unpassword), R("Nhập mật\nkhẩu quyền", "verify", self.unlock, "Mở khoá tệp bị cấm sửa, in, chép"))
        p.group("Riêng tư", R("Xoá thông\ntin ẩn", "broom", self.scrub, "Xoá tên tác giả, ngày tạo, tệp đính kèm… trước khi gửi"))
        p.group("Chữ kí", R("Chữ kí tay", "signature", self.signature), R("Kí số", "sign", self.sign, "Kéo khung chỗ hiện chữ kí số", "sign"), R("Kiểm tra\nchữ kí", "verify", self.verify, "Xem tệp có bị sửa sau khi kí số không"))
        pages.append(p)
        # --- Tiện ích
        p = RibbonPage()
        p.group("Chữ", R("Nhận dạng\nchữ (OCR)", "ocr", self.ocr, "Biến bản scan thành tìm được, chép được"), R("Lấy chữ\nvùng chọn", "area", T("region"), "Kéo khung để lấy chữ, kể cả trên ảnh", "region"),
                R("Đọc to", "speak", self.read_aloud, "Đọc bằng giọng Việt"), M(("Xem dạng chữ", "textview", self.text_view), ("Đếm từ", "count", self.count_words)))
        p.group("Nhiều tệp", R("So sánh", "compare", self.compare, "Tìm chỗ khác nhau giữa hai tệp"), R("Hàng loạt", "batch", self.batch, "Làm một việc cho nhiều tệp"), R("In nhiều\ntệp", "crossprint", self.print_many))
        p.group("Xem", R("Kính lúp", "loupe", self.magnifier), R("Tự cuộn", "scroll", None, "Trang tự chạy xuống", menu=self.menu_of(("Chậm", lambda: self.autoscroll(1)), ("Vừa", lambda: self.autoscroll(2)), ("Nhanh", lambda: self.autoscroll(4)), None, ("Dừng", lambda: self.autoscroll(0)))),
                R("Chụp vùng", "camera", self.chup_vung, "Kéo chọn một vùng, ảnh vào thẳng bộ nhớ tạm để ⌘V dán sang Word, Zalo (⇧⌘X)"))
        p.group("Tệp", R("Thuộc tính", "info", self.props, "Tiêu đề, tác giả, khổ giấy…"), R("Đính kèm", "attach", self.attach, "Tệp đính kèm trong PDF"), R("Khôi phục", "revert", self.revert, "Lấy lại bản đã lưu"), R("Nén tệp", "compress", self.compress))
        pages.append(p)
        # --- Dạy học
        p = RibbonPage()
        self.b_grid = R("Lưới nền", "grid", self.toggle_grid, "Lưới mờ phủ lên màn hình để canh nét, không lưu vào tệp, không in ra", check=True)
        gs = QComboBox()
        for x in (12, 16, 20, 25, 40):
            gs.addItem(f"Ô {x}", x)
        gs.setCurrentIndex(1)
        gs.currentIndexChanged.connect(lambda: (setattr(self.o, "grid_size", gs.currentData()), self._repaint()))
        gv = QVBoxLayout()
        gv.setContentsMargins(2, 22, 4, 18)
        gv.addWidget(gs)
        p.group("Trình chiếu", R("Trình chiếu", "present", self.present, "Toàn màn hình kèm thanh bút (F11)"), R("Con trỏ\nlaser", "laser", T("laser"), "Con trỏ laser (L)", "laser"),
                R("Thanh bút", "bar", self.toggle_penbar))
        p.group("Bảng", R("Bảng trắng", "board", self.whiteboard, "Mở bảng trắng mới"), R("Thêm trang", "plus", self.board_page, "Thêm trang trắng sau trang này"), R("Ô viết", "oli", None, self.OLI_TIP, menu=self.menu_oli()), self.b_grid, gv)
        p.group("Dụng cụ", R("Kính lúp", "loupe", self.magnifier), R("Đọc to", "speak", self.read_aloud), R("Thước kẻ", "ruler", lambda: self.gadget("ruler")), R("Thước\nđo góc", "protractor", lambda: self.gadget("prot")),
                R("Máy tính", "calc", lambda: self.gadget("casio")), R("Đồng hồ", "timer", lambda: dongho.bat_tat(self), "Đếm ngược theo giờ, phút, giây; đóng bảng vẫn chạy"))
        bg = QMenu(self)
        for t in THEMES:
            bg.addAction(t, lambda t=t: self.thb.setCurrentText(t))
        p.group("Nền", R("Màu nền", "palette", None, "Đổi màu nền trang", menu=bg))
        pages.append(p)
        # --- Trợ giúp
        p = RibbonPage()
        p.group("Hướng dẫn", R("Cách dùng", "help", self.help), R("Phím tắt", "keys", self.keys_help))
        if nen.MAC:
            p.group("Tích hợp máy Mac", R("Cài menu\nchuột phải", "menu", self.install_services, "Menu chuột phải trong Finder + nút PDF trong hộp thoại in"),
                    R("Đặt làm\nmặc định", "default", self.set_default, "Nháy đúp tệp PDF là mở bằng PDF-HT"))
        else:
            p.group("Tích hợp Windows", R("Đặt làm\nmặc định", "default", self.set_default, "Nháy đúp tệp PDF là mở bằng PDF-HT"))
        p.group("PDF-HT", R("Kiểm tra\ncập nhật", "update", lambda: self.updater.check(), "Tìm và cài bản PDF-HT mới nhất"), R("Giới thiệu", "info", self.about),
                R("Ủng hộ\nly cà phê", "cafe", lambda: camon.mo(self), "Lời cảm ơn và mã QR ủng hộ tác giả, không bắt buộc"))
        pages.append(p)
        for k, (n, p) in enumerate(zip(names, pages)):
            p.done()
            self.rstack.addWidget(p)
            self.header.add_tab(n, lambda k=k: self.set_ribbon(k))
        self.header.done()

    def set_ribbon(self, k):
        again = self.rstack.currentIndex() == k
        self.rstack.setCurrentIndex(k)
        for j, b in enumerate(self.header.tabs):
            b.setChecked(j == k)
        self.header.fit()
        if getattr(self, "rmode", "day") == "an" and not self.reading_on:      # đang thu gọn: bấm tên thẻ thì tạm hiện
            self.peek(not (again and self.ribbon.isVisible()))

    # ------------------------------------------------------------------ thanh công cụ: đầy đủ / gọn / chỉ tên thẻ
    RMODES = {"day": "Đầy đủ (biểu tượng và chữ)", "gon": "Gọn (chỉ biểu tượng, thấp hơn)", "an": "Chỉ hiện tên thẻ (bấm tên thẻ mới hiện nút)"}

    def set_rmode(self, m, save=True):
        if m not in self.RMODES:
            m = "day"
        self.rmode = m
        if m != "an":
            self.rprev = m
        gon = self.rprev == "gon"
        for b in self.ribbon.findChildren(PopButton):
            if b.gon != gon:
                b.gon = gon
                b.updateGeometry()
                b.update()
        for lb in self.ribbon.findChildren(QLabel, "nhan_nhom"):
            lb.setVisible(not gon)
        if getattr(self, "_gon_layout", False) != gon:
            self._gon_layout = gon
            for k in range(self.rstack.count()):
                self.rstack.widget(k).set_gon(gon)
        self.rstack.setFixedHeight(56 if gon else 102)
        self.rmode_acts[m].setChecked(True)
        self.header.mode.ic = "down" if m == "an" else "up"
        self.header.mode.update()
        self._peeking = False
        self.ribbon.setVisible(m != "an" and not self.reading_on and not self.full)
        if save:
            self.o.s.setValue("rmode", m)
            if m == "an":
                self.say("Thanh công cụ đã thu gọn. Bấm tên thẻ để hiện nút; nháy đúp tên thẻ để mở lại.")
        self._sync()

    def toggle_side(self):
        """Ẩn / hiện khung bên trái (trang thu nhỏ, dấu trang…); dải biểu tượng luôn còn."""
        if self.reading_on:
            self.reading()
            self.side.set_open(True)
        else:
            self.side.set_open(not self.side.is_open)

    def _side_changed(self, on):
        self.side_act.setText("Ẩn khung bên trái" if on else "Hiện khung bên trái")
        self.o.s.setValue("cot_trai", "hien" if on else "an")
        if not on and self.view():
            self.view().setFocus()

    def toggle_collapse(self):
        self.set_rmode(self.rprev if self.rmode == "an" else "an")

    def peek(self, on):
        """Chế độ chỉ tên thẻ: tạm hiện thanh nút, tự ẩn khi bấm ra ngoài hoặc bấm xong một nút."""
        self._peeking = on
        self.ribbon.setVisible(on)
        if on:
            QApplication.instance().installEventFilter(self._watch)
        else:
            QApplication.instance().removeEventFilter(self._watch)

    def _menus(self):
        mb = self.menuBar()

        def menu(t, items):
            m = mb.addMenu(t)
            for it in items:
                if it is None:
                    m.addSeparator()
                    continue
                a = QAction(it[0], self)
                if len(it) > 2 and it[2]:
                    a.setShortcuts([QKeySequence(x) for x in ([it[2]] if isinstance(it[2], str) else it[2])])
                a.setMenuRole(QAction.MenuRole.NoRole)
                a.triggered.connect(lambda *_, f=it[1]: f())
                m.addAction(a)
            return m
        V = lambda f: (lambda: self.view() and f(self.view()))
        menu("Tệp", [("Mở…", self.open_dialog, "Ctrl+O"), ("Bảng trắng mới", self.whiteboard, "Ctrl+N"), None, ("Lưu", self.save, "Ctrl+S"), ("Lưu thành…", self.save_as, "Ctrl+Shift+S"),
                     ("In…", self.print_, "Ctrl+P"), None, ("Ghép tệp…", self.merge), ("Tạo mới…", self.new_pdf), ("Từ bộ nhớ tạm", self.from_clipboard), ("In nhiều tệp…", self.print_many), ("Hàng loạt…", self.batch), None,
                     ("Thuộc tính…", self.props), ("Khôi phục bản đã lưu", self.revert), ("Đóng thẻ", lambda: self.dong_the(self.tabs.currentIndex()), "Ctrl+W")])
        menu("Sửa", [("Hoàn tác", self.undo, "Ctrl+Z"), ("Làm lại", self.redo, "Ctrl+Shift+Z"), None, ("Sao chép", self.copy, "Ctrl+C"), ("Chọn tất cả chữ", V(lambda v: v.select_all()), "Ctrl+A"),
                     ("Nhân bản đối tượng", V(lambda v: v.duplicate()), "Ctrl+D"), None, ("Tìm…", lambda: self.open_find(False), "Ctrl+F"),
                     ("Tìm và thay thế…", lambda: self.open_find(True), ["Ctrl+Alt+F", "Meta+H"])])
        menu("Xem", [("Phóng to", lambda: self.zoom(1.15), ["Ctrl++", "Ctrl+="]), ("Thu nhỏ", lambda: self.zoom(1 / 1.15), "Ctrl+-"), ("100%", V(lambda v: v.set_zoom(1)), "Ctrl+0"),
                     ("Vừa rộng", V(lambda v: v.set_fit("width")), "Ctrl+1"), ("Vừa trang", V(lambda v: v.set_fit("page")), "Ctrl+2"), None,
                     ("Chế độ đọc", self.reading, "Ctrl+R"), ("Thu gọn / mở thanh công cụ", self.toggle_collapse, "Ctrl+Alt+R"),
                     ("Ẩn / hiện khung bên trái", self.toggle_side, ["F4", "Ctrl+Alt+L"]), ("Trình chiếu toàn màn hình", self.present, ["F11", "Ctrl+Meta+F"])])
        menu("Trang", [("Chèn từ tệp…", lambda: self.insert(False)), ("Trang trắng…", lambda: self.insert(True)), ("Tách PDF…", self.split_pdf), ("Trích xuất…", self.extract),
                       ("Thay thế…", self.replace_pages), ("Lưới trang", self.toggle_pagegrid, "Ctrl+G"), ("Đảo ngược", self.reverse_pages), ("Khổ giấy…", self.page_size), None, ("Đánh số trang…", self.number),
                       ("Đầu & chân trang…", self.headfoot), ("Hình mờ…", self.watermark), ("Nền trang…", self.background), None, ("Xoay trang…", self.rotate), ("Xoá trang…", self.del_pages)])
        menu("Công cụ", [("Chụp vùng", self.chup_vung, "Ctrl+Shift+X"), ("Kẻ ô viết", lambda: self.ke_o(), "Ctrl+Shift+K"), ("Đồng hồ đếm ngược", lambda: dongho.bat_tat(self)), None, ("Nhận dạng chữ (OCR)…", self.ocr), ("So sánh hai tệp…", self.compare), ("Đọc to", self.read_aloud), None, ("Con dấu…", self.stamp), ("Chữ kí tay…", self.signature), ("Kí số…", self.sign),
                         ("Kiểm tra chữ kí số", self.verify), None, ("Đặt mật khẩu…", self.password), ("Gỡ mật khẩu", self.unpassword), ("Xoá thông tin ẩn…", self.scrub)])
        self.menu_cua_so(mb.addMenu("Cửa sổ"))
        menu("Trợ giúp", [("Cách dùng", self.help), ("Phím tắt", self.keys_help), ("Kiểm tra cập nhật…", lambda: self.updater.check()), ("Giới thiệu PDF-HT", self.about), None, ("Ủng hộ tác giả ly cà phê…", lambda: camon.mo(self))])

    def _keys(self):
        """Phím một chữ (Q/W/E…) chỉ khi không gõ trong ô nhập."""
        self.single = {Qt.Key.Key_Q: "select", Qt.Key.Key_W: "hand", Qt.Key.Key_E: "edit", Qt.Key.Key_B: "pen", Qt.Key.Key_M: "marker", Qt.Key.Key_X: "eraser",
                       Qt.Key.Key_L: "laser", Qt.Key.Key_T: "addtext"}

    def keyPressEvent(self, e):
        if not e.modifiers() and e.key() in self.single and self.view() and not isinstance(QApplication.focusWidget(), (QLineEdit, QSpinBox, QComboBox)):
            self.tool(self.single[e.key()])
        elif e.key() == Qt.Key.Key_Escape:
            if self.asc.isActive():
                self.asc.stop()
            elif self.full:
                self.present()
            elif self.pgrid.isVisible():
                self.toggle_pagegrid(False)
            elif self.find.isVisible():
                self.find.close_()
            elif self.reading_on:
                self.reading()
            elif getattr(self, "_peeking", False):
                self.peek(False)
            elif self.view():
                self.tool("select")
        else:
            super().keyPressEvent(e)

    # ------------------------------------------------------------------ tiện ích
    def view(self) -> PdfView | None:
        w = self.stack.currentWidget() if hasattr(self, "stack") else None
        return w if isinstance(w, PdfView) else None

    def say(self, t):
        self.msg.setText(nen.keys(t))

    def need(self):
        v = self.view()
        if not v:
            self.say("Thầy hãy mở một tệp PDF trước.")
            return None
        v.commit_editor()
        return v

    def _sync(self):
        v = self.view()
        on = v is not None
        self.side.setVisible(on and not self.full and not self.reading_on)
        self._hien_the()
        if on:
            n = len(v.doc)
            self.pg.blockSignals(True)
            self.pg.setRange(1, n)
            self.pg.setValue(v.cur + 1)
            self.pg.blockSignals(False)
            self.pgn.setText(f"/ {n}")
            self._zoomed(v.z / PX)
            k = self.views.index(v)
            self.tabs.setTabText(k, ("• " if v.doc.dirty else "") + v.doc.title)
            self.setWindowTitle(("• " if v.doc.dirty else "") + f"{v.doc.title} — PDF-HT")
            self.setWindowModified(False)
        else:
            self.setWindowTitle("PDF-HT")
        self.lockbar.setVisible(on and bool(v.doc.lock) and not self.full)
        if on:
            self.lockbar.set(v.doc.lock)
        self.b_undo.setEnabled(on and bool(v.doc.undo_s))
        self.b_redo.setEnabled(on and bool(v.doc.redo_s))
        t = v.tool if on else "select"
        for k, bs in self.toolbtn.items():
            for b in bs:
                b.setChecked(k == t)
        c = self.o.qcolor.name()
        for d in self.dots:
            d.setChecked(d.color.name() == c)
        for w, b in self.wb.items():
            b.setChecked(abs(w - self.o.width) < .01)
        self.b_dash.setChecked(self.o.dash)
        self.b_fill.setChecked(self.o.fill is not None)
        if self.penbar:
            self.penbar.sync(t)
        self.header.update()

    def _repaint(self):
        for v in self.views:
            v.viewport().update()

    def _zoomed(self, z):
        self.zb.lineEdit().setText(f"{round(z * 100)}%")

    def _zoom_text(self, t):
        import re
        m = re.search(r"\d+", t)
        if m and self.view():
            self.view().set_zoom(int(m.group()) / 100)

    def zoom(self, k):
        v = self.view()
        if v:
            v.set_zoom(v.z / PX * k)

    def tool(self, t):
        v = self.need()
        if v:
            v.set_tool(t)
            v.setFocus()
            tips = {"edit": "Bấm chọn chữ/ảnh/hình; kéo để di chuyển; ô vuông để co giãn; nháy đúp vào chữ để sửa.", "pen": "Vẽ xong giữ yên 0,6 giây để nắn thành hình chuẩn.",
                    "poly": "Bấm từng đỉnh; bấm lại đỉnh đầu để khép kín; nháy đúp để kết thúc.", "addtext": "Bấm vào chỗ muốn thêm chữ.", "select": "Kéo để bôi đen chữ."}
            self.say(tips.get(t) or TIPS.get(t) or ("Kéo khung để đặt ô." if t.startswith("field:") else f"Kéo trên trang để vẽ: {t[6:]}." if t.startswith("shape:") else ""))
            if t != "place":
                self._placer = None

    def set_color(self, c):
        self.o.qcolor = QColor(c)
        self.o.s.setValue("color", self.o.qcolor.name())
        if self.o.fill is not None:
            self._set_fill()
        v = self.view()
        if v and v.tool not in ("pen", "line", "arrow", "darrow", "rect", "oval", "tri", "para", "poly", "edit") and not v.tool.startswith("shape:"):
            v.set_tool("pen")
        elif v:
            v.set_tool(v.tool) if v.tool == "pen" else (v.apply_style(color=self.o.color) if v.sel and v.tool == "edit" else None)
        self._sync()

    def _set_fill(self):
        c = self.o.qcolor
        self.o.fill = tuple(1 - .28 * (1 - x) for x in (c.redF(), c.greenF(), c.blueF()))

    def _flag(self, k):
        if k == "fill":
            if self.o.fill is None:
                self._set_fill()
            else:
                self.o.fill = None
        else:
            setattr(self.o, k, not getattr(self.o, k))
        self._sync()

    def set_width(self, w):
        self.o.width = w
        self.o.s.setValue("width", w)
        self._sync()

    def _pick_color(self):
        c = QColorDialog.getColor(self.o.qcolor, self, "Chọn màu")
        if c.isValid():
            self.set_color(c)

    def _pick_font_color(self):
        c = QColorDialog.getColor(self.fdot.color, self, "Màu chữ")
        if c.isValid():
            self.fdot.color = c
            self.o.fcolor = (c.redF(), c.greenF(), c.blueF())
            self.fcolor_set = True
            v = self.view()
            if v and v.editor:
                v.editor.set_style(color=self.o.fcolor)
        self.fdot.setChecked(False)

    def _fmt(self, k):
        v = self.view()
        b = {"bold": self.bB, "italic": self.bI, "underline": self.bU}[k]
        setattr(self.o, {"bold": "bold", "italic": "italic", "underline": "under"}[k], b.isChecked())
        if v and v.editor:
            v.editor.toggle(k)

    def apply_fmt(self):
        v = self.view()
        if not v:
            return
        kw = {}
        if self.fam.currentData():
            kw["family"] = self.fam.currentData()
        if self.fsz_touched:
            kw["size"] = self.fsz.value()
        if getattr(self, "fcolor_set", False):
            kw["color"] = self.o.fcolor
        self.o.family, self.o.fsize = self.fam.currentData() or "Times New Roman", self.fsz.value()
        if not v.editor:
            p = [s.ref for s in v.sel if s.kind == "para"]
            toks = [t for x in p for t in x.toks if not t.space and not t.math]
            if toks:
                b0, i0 = sum(t.bold for t in toks) > len(toks) / 2, sum(t.italic for t in toks) > len(toks) / 2
                if self.bB.isChecked() != b0:
                    kw["bold"] = self.bB.isChecked()
                if self.bI.isChecked() != i0:
                    kw["italic"] = self.bI.isChecked()
                if self.bU.isChecked():
                    kw["underline"] = True
        if not kw:
            self.say("Thầy hãy đổi font, cỡ, kiểu hoặc màu trước khi bấm Áp dụng.")
            return
        v.apply_style(**kw)

    def _sel_changed(self):
        v = self.view()
        if not v or v.editor:
            return
        p = [s.ref for s in v.sel if s.kind == "para"]
        if p:
            t = [x for x in p[0].toks if not x.space and not x.math]
            if t:
                self.fsz.blockSignals(True)
                self.fsz.setValue(round(t[0].size, 1))
                self.fsz.blockSignals(False)
                self.fsz_touched = False
                self.fam.setCurrentIndex(0)
                self.fam.setItemText(0, f"Giữ font gốc ({t[0].font[:18]})")
                self.bB.setChecked(sum(x.bold for x in t) > len(t) / 2)
                self.bI.setChecked(sum(x.italic for x in t) > len(t) / 2)
                self.bU.setChecked(False)
                self.fcolor_set = False

    def set_theme(self, t):
        self.o.theme = t
        self.o.s.setValue("theme", t)
        for v in self.views:
            v.viewport().update()
            v.rt.start(0)

    # ------------------------------------------------------------------ mở / lưu
    def recent(self):
        r = self.o.s.value("recent") or []
        return [r] if isinstance(r, str) else list(r)

    def _remember(self, path):
        r = [path] + [x for x in self.recent() if x != path]
        self.o.s.setValue("recent", r[:15])
        self.welcome.refresh()

    def open_dialog(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Mở tệp", D.last_dir(), f"PDF và ảnh ({ops.filt(('.pdf',), IMG)});;Mọi tệp chuyển được ({ops.filt(ops.ALL)})")
        for f in fs:
            D.last_dir(os.path.dirname(f))
            self.open_path(f)

    def open_path(self, path):
        """Mở tệp (đang mở sẵn thì đưa nó ra trước). Trả về cửa sổ chứa tệp."""
        path = os.path.abspath(path)
        nc = os.path.normcase
        for v in self.moi_the():
            if v.doc.path and nc(v.doc.path) == nc(path):
                w = next(w for w in [self] + cuaso.MO if v in w.views)
                w.tabs.setCurrentIndex(w.views.index(v))
                if w is not self:
                    w.len_truoc()
                return w
        ext = os.path.splitext(path)[1].lower()
        if ext in ops.OFFICE + ops.TXT:
            def g():
                d = yield from ops.load(path, 0, 1)
                return Document(d, None, os.path.splitext(os.path.basename(path))[0] + ".pdf")
            ok, doc = run_task(self, "Mở tệp Office", g(), quiet=True)
            if ok:
                doc.dirty = True
                w = self.dich()
                w.add_doc(doc)
                return w
            return
        pw = None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            while True:
                try:
                    d = open_any(path, pw)
                    break
                except NeedPassword:
                    QApplication.restoreOverrideCursor()
                    pw, ok = QInputDialog.getText(self, "Tệp có mật khẩu", f"Mật khẩu của “{os.path.basename(path)}”:", QLineEdit.EchoMode.Password)
                    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                    if not ok:
                        return
        except Exception as ex:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "PDF-HT", f"Không mở được tệp:\n{path}\n\n{ex}")
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            return
        finally:
            QApplication.restoreOverrideCursor()
        self._remember(path)
        is_img = ext in IMG
        doc = Document(d, None if is_img else path, os.path.splitext(os.path.basename(path))[0] + ".pdf" if is_img else None)
        w = self.dich()
        w.add_doc(doc)
        w.say(f"Đã mở {doc.title} — {len(doc)} trang.")
        return w

    def add_doc(self, doc):
        v = PdfView(doc, self.o)
        v.filter = self.filt.currentData()
        v.pageChanged.connect(lambda i, v=v: self._page(v, i))
        v.zoomChanged.connect(lambda z, v=v: v is self.view() and self._zoomed(z))
        v.message.connect(self.say)
        v.toolChanged.connect(lambda *_: self._sync())
        v.selChanged.connect(self._sel_changed)
        v.hitChanged.connect(self._hit_label)
        v.fileDropped.connect(self._dropped)
        self.hook(v)
        doc.stateChanged.connect(self._sync)
        doc.pagesChanged.connect(lambda pages, v=v: self._doc_pages(v, pages))
        self.views.append(v)
        self.stack.addWidget(v)
        self.tabs.blockSignals(True)
        k = self.tabs.addTab(doc.title)
        self.tabs.setCurrentIndex(k)
        self.tabs.blockSignals(False)
        self._tab(k)
        return v

    def _tab(self, k):
        old = self.view()
        if old:
            old.commit_editor()
        if 0 <= k < len(self.views):
            v = self.views[k]
            self.stack.setCurrentWidget(v)
            self.side.thumbs.set_doc(v.doc, v.cur)
            self._toc(v)
            self.ntm.start(60)
            self.pgrid.hide()
            self.b_pgrid.setChecked(False)
            if self.reader and self.reader.on and self.reader.view is not v:
                self.reader.stop()
            for g in (self.casio, self.timer, self.penbar, self.reader, self.loupe):
                if g and g.isVisible():
                    g.raise_()
            for n in ("ruler", "prot"):
                if getattr(self, n):
                    getattr(self, n).deleteLater()
                    setattr(self, n, None)
            v.setFocus()
            if self.find.isVisible():
                self.find.raise_()
                self.search()
        else:
            self.stack.setCurrentWidget(self.welcome)
            self.welcome.refresh()
            for g in (self.pgrid, self.reader, self.loupe):
                if g:
                    g.hide()
        self._sync()

    def _notes(self):
        v = self.view()
        if v and self.side.is_open and self.side.st.currentIndex() == 3:
            self.side.set_notes(more.comments(v.doc.d))

    def _go_note(self, i, x):
        v = self.view()
        if not v:
            return
        h = next((a for a in v.annots_of(i) if a[0] == x), None)
        r = h[2] if h else None
        v.goto(i, (fitz.Point(r.x0, r.y0) * v.doc.d[i].rotation_matrix).y * v.z if r is not None else None)
        if r is not None:
            from pdfht.view import Sel
            v.set_tool("select")
            v.sel = [Sel(i, "annot", r, x)]
            v.viewport().update()

    def _toc(self, v):
        try:
            self.side.set_toc(v.doc.d.get_toc())
        except Exception:
            self.side.set_toc([])

    def _doc_pages(self, v, pages):
        if v is not self.view():
            return
        if pages is None:
            self.side.thumbs.reload()
            self._toc(v)
        else:
            self.side.thumbs.viewport().update()
        self.ntm.start(250)
        if self.pgrid.isVisible():
            self.pgrid.th.reload() if pages is None else self.pgrid.th.viewport().update()
            self.pgrid._count()
        if self.find.isVisible():
            self.find.tm.start(350)
        self._sync()

    def _page(self, v, i):
        if v is self.view():
            self.side.thumbs.set_cur(i)
            self.pg.blockSignals(True)
            self.pg.setValue(i + 1)
            self.pg.blockSignals(False)

    def _dropped(self, files):
        for f in files:
            if os.path.splitext(f)[1].lower() in ops.ALL:
                self.open_path(f)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._dropped([u.toLocalFile() for u in e.mimeData().urls()])

    def save(self):
        v = self.need()
        if not v:
            return False
        if not v.doc.path:
            return self.save_as()
        return self._save(v, v.doc.path)

    def save_as(self):
        v = self.need()
        if not v:
            return False
        p = v.doc.path or os.path.join(D.last_dir(), v.doc.title)
        f, _ = QFileDialog.getSaveFileName(self, "Lưu thành", p, "PDF (*.pdf)")
        if not f:
            return False
        return self._save(v, f if f.lower().endswith(".pdf") else f + ".pdf")

    def _save(self, v, path):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        self.mini.show()
        self.mini.set(-1)
        self.say("Đang lưu…")
        QApplication.processEvents()
        try:
            v.doc.save_to(path)
            D.last_dir(os.path.dirname(path))
            self._remember(path)
            self.say(f"✓ Đã lưu {os.path.basename(path)}" + (f" ({os.path.getsize(path) / 1024:.0f} KB)"))
            return True
        except Exception as ex:
            traceback.print_exc()
            QMessageBox.warning(self, "PDF-HT", f"Chưa lưu được:\n{ex}")
            return False
        finally:
            self.mini.hide()
            QApplication.restoreOverrideCursor()
            self._sync()

    def close_tab(self, k):
        if not 0 <= k < len(self.views):
            return True
        v = self.views[k]
        v.commit_editor()
        if self.reader and self.reader.view is v:
            self.reader.stop()
            self.reader.view = None
        if v.doc.dirty:
            self.tabs.setCurrentIndex(k)
            b = QMessageBox(self)
            b.setIcon(QMessageBox.Icon.Question)
            b.setText(f"Lưu thay đổi của “{v.doc.title}”?")
            s, n, c = b.addButton("Lưu", QMessageBox.ButtonRole.AcceptRole), b.addButton("Không lưu", QMessageBox.ButtonRole.DestructiveRole), b.addButton("Huỷ", QMessageBox.ButtonRole.RejectRole)
            b.exec()
            if b.clickedButton() is c or (b.clickedButton() is s and not self.save()):
                return False
        self._go_the(k)
        return True

    def _go_the(self, k):
        """Bỏ thẻ k khỏi cửa sổ này (không hỏi lưu)."""
        v = self.views.pop(k)
        if self.reader and self.reader.view is v:
            self.reader.stop()
            self.reader.view = None
        self.tabs.blockSignals(True)
        self.tabs.removeTab(k)
        self.tabs.blockSignals(False)
        self.stack.removeWidget(v)
        v.deleteLater()
        self.find.hide()
        for n in ("ruler", "prot"):
            setattr(self, n, None)
        self._tab(self.tabs.currentIndex())

    def closeEvent(self, e):
        d = dongho.DongHo.chung()
        if d.run and len(cuaso.MO) <= 1 and QMessageBox.question(
                self, "PDF-HT", f"Đồng hồ còn đếm {dongho.doc_gio(d.left)}. Đóng PDF-HT thì đồng hồ dừng theo.\n\nVẫn đóng?") != QMessageBox.StandardButton.Yes:
            e.ignore()
            return
        while self.views:
            if not self.close_tab(len(self.views) - 1):
                e.ignore()
                return
        self.o.s.setValue("geo", self.saveGeometry())
        dongho.roi(self)
        if len(cuaso.MO) <= 1 and dongho.bang() is not None:
            dongho.bang().hide()
        e.accept()
        self._ra()

    def changeEvent(self, e):
        if e.type() == QEvent.Type.WindowStateChange:
            self._insets()
        super().changeEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "thb"):
            self.thb.setVisible(self.width() >= 700)
            for b in (self.b_first, self.b_last):
                b.setVisible(self.width() >= 560)
        if hasattr(self, "find"):
            self._hien_the()
        if hasattr(self, "pgrid") and self.pgrid.isVisible():
            QTimer.singleShot(0, self.pgrid.place)
        if hasattr(self, "find") and self.find.isVisible():
            QTimer.singleShot(0, self.find.place)

    @property
    def timer(self):
        b = dongho.bang()
        return b if b is not None and b.parentWidget() is self.stack else None

    def _dong_ho(self):
        """Nhãn giờ còn lại ở thanh dưới, hiện khi đồng hồ đang đếm mà bảng đã đóng."""
        d, b = dongho.DongHo.chung(), dongho.bang()
        on = d.do_dang and not (b is not None and b.isVisible())
        if on and self.b_dh.text() != dongho.doc_gio(d.left):
            self.b_dh.setText(dongho.doc_gio(d.left))
            self.b_dh.updateGeometry()
            self.b_dh.update()
        if self.b_dh.isHidden() == on:
            self.b_dh.setVisible(on)

    def chup_vung(self):
        chup.chup(self)

    def undo(self):
        v = self.need()
        if v and not v.doc.undo():
            self.say("Không còn gì để hoàn tác.")

    def redo(self):
        v = self.need()
        if v:
            v.doc.redo()

    def copy(self):
        w = QApplication.focusWidget()
        if hasattr(w, "copy") and not isinstance(w, PdfView):
            w.copy()
        elif self.view():
            self.view().copy()

    # ------------------------------------------------------------------ tìm & thay
    def open_find(self, rep):
        v = self.need()
        if v:
            t = v.sel_text()
            self.find.open(rep, t if t and "\n" not in t and len(t) < 60 else "")
            self.search()

    def clear_hits(self):
        v = self.view()
        self._gen = None
        if v:
            v.hits, v.hit_i = [], -1
            v.viewport().update()
            v.setFocus()
        self.side.set_hits([])

    def search(self, keep=None):
        v = self.view()
        q = self.find.q.text()
        self._gen = None
        if not v:
            return
        v.hits, v.hit_i = [], -1
        v.viewport().update()
        if not q.strip():
            self.find.n.setText("")
            self.side.set_hits([])
            return
        case, word = self.find.case.isChecked(), self.find.word.isChecked()
        n = len(v.doc)
        start = v.cur

        def gen():
            acc = []
            for i in range(n):
                for h in v.doc.light(i).find(q, case, word):
                    h["page"] = i
                    acc.append(h)
                yield (i + 1) / n
            v.hits = acc
            if acc:
                v.hit_i = next((k for k, h in enumerate(acc) if h["page"] >= start), 0) if keep is None else min(keep, len(acc) - 1)
        self._gen = g = gen()
        self.find.bar.setVisible(n > 30)

        def step():
            if self._gen is not g:
                return
            import time
            t = time.time()
            try:
                while time.time() - t < .02:
                    self.find.bar.set(next(g))
            except StopIteration:
                self._gen = None
                self.find.bar.hide()
                self.side.set_hits(v.hits)
                if v.hits:
                    self.side.show_tab(2, mo=False)
                    v.show_hit(v.hit_i)
                self._hit_label()
                return
            self.find.n.setText("đang tìm…")
            QTimer.singleShot(0, step)
        step()

    def _hit_label(self):
        v = self.view()
        if v:
            self.find.n.setText(f"{v.hit_i + 1}/{len(v.hits)}" if v.hits else "không thấy")

    def step_hit(self, d):
        v = self.view()
        if v and v.hits:
            v.show_hit(v.hit_i + d)

    def _replace(self, v, todo, label):
        """todo: {trang: None (tất cả) | [thứ tự trên trang]}"""
        q, new = self.find.q.text(), self.find.r.text()
        case, word = self.find.case.isChecked(), self.find.word.isChecked()
        v.doc.begin("Thay thế")
        st = dict(n=0, skip=0)

        def g():
            for k, (i, which) in enumerate(todo.items()):
                yield k, len(todo), f"Đang thay trên trang {i + 1}"
                tp = v.doc.fresh_text(i)
                hits = tp.find(q, case, word)
                if which is not None:
                    hits = [h for j, h in enumerate(hits) if j in which]
                st["skip"] += sum(1 for h in hits if not h["ok"])
                if any(h["ok"] for h in hits):
                    tp.prepare()
                    st["n"] += tp.replace_hits(hits, new)
                    tp.finish()
        ok, _ = run_task(self, label, g(), quiet=True)
        if not ok:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
            return
        if not st["n"]:
            v.doc.cancel()
            v.doc._invalidate(list(todo))
        else:
            v.doc.end(list(todo))
        self.say(f"Đã thay {st['n']} chỗ." + (f" {st['skip']} chỗ nằm trong công thức được giữ nguyên." if st["skip"] else ""))

    def replace_one(self):
        v = self.need()
        if not v or not v.hits:
            return
        k = max(0, v.hit_i)
        h = v.hits[k]
        j = k - next(a for a, x in enumerate(v.hits) if x["page"] == h["page"])
        self._replace(v, {h["page"]: [j]}, "Thay thế")
        self.find.tm.stop()
        self.search(keep=k)

    def replace_all(self):
        v = self.need()
        if not v or not v.hits:
            return
        self._replace(v, {i: None for i in sorted({h["page"] for h in v.hits})}, "Thay thế trên toàn bộ tệp")
        self.find.tm.stop()
        self.search(keep=0)

    # ------------------------------------------------------------------ chèn
    def formula(self):
        v = self.need()
        if v:
            d = D.FormulaDlg(self)
            if d.exec():
                v.insert_pdf_object(d.pdf)
                self.say("Đã chèn công thức. Kéo để đặt vị trí, kéo ô vuông để phóng to/thu nhỏ.")

    def add_image(self):
        v = self.need()
        if v:
            f, _ = QFileDialog.getOpenFileName(self, "Chọn ảnh", D.last_dir(), f"Ảnh ({ops.filt(IMG)})")
            if f:
                try:
                    v.insert_image(f)
                except Exception as ex:
                    QMessageBox.warning(self, "PDF-HT", f"Không chèn được ảnh: {ex}")

    def clear_drawing(self, every):
        v = self.need()
        if v:
            if every and QMessageBox.question(self, "PDF-HT", "Xoá mọi nét vẽ và chú thích trong cả tệp?") != QMessageBox.StandardButton.Yes:
                return
            v.clear_annots(range(len(v.doc)) if every else [v.cur])

    # ------------------------------------------------------------------ công cụ trang
    def _sel(self):
        if self.pgrid.isVisible():
            return self.pgrid.th.selected()
        s = self.side.thumbs.selected()
        return s if len(s) > 1 else []

    def _edit(self, label, fn):
        v = self.view()
        v.doc.begin(label)
        try:
            fn(v.doc.d)
        except Exception as ex:
            traceback.print_exc()
            v.doc.abort()
            v.doc.pagesChanged.emit(None)
            QMessageBox.warning(self, "PDF-HT", f"Chưa làm được: {ex}")
            return False
        v.doc.end(None)
        return True

    def reorder(self, order):
        if self.need():
            self._edit("Sắp xếp trang", lambda d: d.select(order))
            self.say("Đã sắp xếp lại trang.")

    def _thumb_menu(self, pos):
        v = self.view()
        if not v:
            return
        s = (self.pgrid.th if self.pgrid.isVisible() else self.side.thumbs).selected() or [v.cur]
        m = QMenu(self)
        n = f"{len(s)} trang" if len(s) > 1 else f"trang {s[0] + 1}"
        m.addAction(f"Xoay phải {n}", lambda: self._rot(s, 90))
        m.addAction(f"Xoay trái {n}", lambda: self._rot(s, -90))
        m.addAction(f"Nhân bản {n}", lambda: self._dup(s))
        m.addAction(f"Trích xuất {n}…", lambda: self._extract(s))
        m.addSeparator()
        m.addAction("Chèn trang trắng…", lambda: self.insert(True))
        m.addAction("Chèn từ tệp…", lambda: self.insert(False))
        m.addSeparator()
        m.addAction(f"Xoá {n}", lambda: self._del(s))
        m.exec(pos)

    def _rot(self, pages, deg):
        def f(d):
            for i in pages:
                d[i].set_rotation((d[i].rotation + deg) % 360)
        if self._edit("Xoay", f):
            self.say(f"Đã xoay {len(pages)} trang.")

    def rotate_quick(self):
        v = self.need()
        if v:
            self._rot(self._sel() or [v.cur], 90)

    def rotate(self):
        v = self.need()
        if not v:
            return
        a = QComboBox()
        for t, k in (("Phải 90°", 90), ("Trái 90°", -90), ("180°", 180)):
            a.addItem(t, k)
        d = D.PagesDlg(self, "Xoay trang", v.doc, v.cur, self._sel(), "Xoay", "rotate", extra=lambda d: d.row("Chiều xoay:", a))
        if d.exec():
            self._rot(d.pages(), a.currentData())

    def _dup(self, s):
        def f(d):
            src = fitz.open(stream=d.tobytes(), filetype="pdf")
            for i in sorted(s, reverse=True):
                d.insert_pdf(src, from_page=i, to_page=i, start_at=i + 1)
        if self._edit("Nhân bản trang", f):
            self.say(f"Đã nhân bản {len(s)} trang.")

    def dup_pages(self):
        v = self.need()
        if v:
            d = D.PagesDlg(self, "Nhân bản trang", v.doc, v.cur, self._sel(), "Nhân bản", "pages")
            if d.exec():
                self._dup(d.pages())

    def _del(self, s):
        v = self.view()
        if len(set(s)) >= len(v.doc):
            QMessageBox.warning(self, "PDF-HT", "Không thể xoá hết mọi trang.")
            return
        keep = [i for i in range(len(v.doc)) if i not in set(s)]
        if self._edit("Xoá trang", lambda d: d.select(keep)):
            self.say(f"Đã xoá {len(set(s))} trang. Bấm ⌘Z nếu muốn lấy lại.")

    def del_pages(self):
        v = self.need()
        if v:
            d = D.PagesDlg(self, "Xoá trang", v.doc, v.cur, self._sel(), "Xoá", "trash")
            if d.exec():
                self._del(d.pages())

    def move_pages(self):
        v = self.need()
        if v:
            d = D.MoveDlg(self, v.doc, v.cur, self._sel())
            if d.exec():
                self.reorder(d.order())

    def insert(self, blank):
        v = self.need()
        if not v:
            return
        d = D.InsertDlg(self, v.doc, v.cur, blank)
        if not d.exec():
            return
        at = d.at()
        if blank:
            r = v.doc.d[v.cur].rect
            w, h = {0: (r.width, r.height), 1: (595.28, 841.89), 2: (841.89, 595.28)}[d.sz.currentIndex()]

            def f(doc):
                for _ in range(d.k.value()):
                    doc.new_page(at if at < len(doc) else -1, width=w, height=h)
            ok = self._edit("Chèn trang trắng", f)
        else:
            path, rng = d.f.text(), d.rng.text()

            def g():
                yield 0, 1, f"Đang đọc “{os.path.basename(path)}”"
                src = yield from ops.load(path, 0, 1)
                return src
            ok, src = run_task(self, "Chèn trang", g(), quiet=True)
            if not ok:
                return
            try:
                pages = ops.parse_ranges(rng, len(src)) if rng.strip() else list(range(len(src)))
            except ValueError as ex:
                QMessageBox.warning(self, "PDF-HT", str(ex))
                return

            def f(doc):
                for k, p in enumerate(pages):
                    doc.insert_pdf(src, from_page=p, to_page=p, start_at=at + k)
            ok = self._edit("Chèn trang", f)
        if ok:
            v.goto(at)
            self.say("Đã chèn trang.")

    def number(self):
        v = self.need()
        if not v:
            return
        d = D.NumberDlg(self, v.doc, v.cur, self._sel())
        if not d.exec():
            return
        pages = d.rp.pages()
        v.doc.begin("Đánh số trang")
        ok, _ = run_task(self, "Đánh số trang", ops.number_pages(v.doc.d, pages, d.fmt.currentText(), d.pos.currentData(), d.size.value(), (0, 0, 0), d.start.value(),
                                                                fonts.family_file(d.fam.currentText())), quiet=True)
        if ok:
            v.doc.end(pages)
            self.say(f"Đã đánh số {len(pages)} trang.")
        else:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)

    def crop(self):
        v = self.need()
        if not v:
            return
        d = D.CropDlg(self, v.doc, v.cur, self._sel())
        if not d.exec():
            return
        pages = d.rp.pages()
        if d.draw.isChecked():
            v.set_tool("crop_pick")
            self.say("Kéo một khung quanh phần muốn giữ lại.")

            def cb(i, r):
                def f(doc):
                    for p in pages:
                        ops.set_crop(doc[p], r)
                self._edit("Cắt lề", f)
                self.tool("select")
            v.crop_cb = cb
            return
        v.doc.begin("Cắt lề")
        if d.auto.isChecked():
            g = ops.autocrop(v.doc.d, pages)
        else:
            t, b, l, r = [s.value() * 72 / 25.4 for s in d.m]

            def gen():
                for k, i in enumerate(pages):
                    yield k, len(pages), f"Đang cắt trang {i + 1}"
                    pg = v.doc.d[i]
                    if d.reset.isChecked():
                        pg.set_cropbox(pg.mediabox)
                    else:
                        q = pg.rect
                        box = fitz.Rect(q.x0 + l, q.y0 + t, q.x1 - r, q.y1 - b)
                        if box.width > 20 and box.height > 20:
                            ops.set_crop(pg, box * pg.derotation_matrix)
            g = gen()
        ok, _ = run_task(self, "Cắt lề trang", g, quiet=True)
        if ok:
            v.doc.end(None)
            self.say("Đã cắt lề.")
        else:
            v.doc.abort()
            v.doc.pagesChanged.emit(None)

    def _out(self, title, suffix, ext="pdf", f="PDF (*.pdf)"):
        v = self.view()
        b = os.path.splitext(v.doc.path or os.path.join(D.last_dir(), v.doc.title))[0]
        p, _ = QFileDialog.getSaveFileName(self, title, f"{b}{suffix}.{ext}", f)
        if p:
            D.last_dir(os.path.dirname(p))
        return p

    def _base(self):
        return os.path.splitext(self.view().doc.title)[0]

    def merge(self, files=()):
        d = D.MergeDlg(self, files)
        self.gom_dlg["merge"] = d
        try:
            if not d.exec():
                return
        finally:
            self.gom_dlg.pop("merge", None)
        items = [(r[0], r[1]) for r in d.t.rows()]
        out, _ = QFileDialog.getSaveFileName(self, "Lưu tệp ghép", os.path.join(os.path.dirname(items[0][0]), "Tệp ghép.pdf"), "PDF (*.pdf)")
        if not out:
            return
        ok, r = run_task(self, f"Ghép {len(items)} tệp", ops.merge(items, out, d.bm.isChecked()))
        if ok and d.op.isChecked():
            self.open_path(r)

    def split_pdf(self):
        v = self.may("copy")
        if v:
            d = D.SplitDlg(self, v.doc, v.cur)
            if d.exec():
                self._split(d.parts())

    def _split(self, parts):
        v = self.view()
        f = QFileDialog.getExistingDirectory(self, "Lưu các tệp vào thư mục", os.path.dirname(v.doc.path) if v.doc.path else D.last_dir())
        if f:
            run_task(self, f"Tách thành {len(parts)} tệp", ops.split(v.doc.snap(), parts, f, self._base()))

    def split_marks(self):
        v = self.may("copy")
        if not v:
            return
        top = [(t, p - 1) for l, t, p in v.doc.d.get_toc() if l == 1 and p > 0]
        if not top:
            QMessageBox.information(self, "PDF-HT", "Tệp này chưa có dấu trang. Thầy thêm dấu trang ở cột trái (biểu tượng dấu trang) rồi tách.")
            return
        parts = []
        if top[0][1] > 0:
            top.insert(0, ("Phần đầu", 0))
        for k, (t, p) in enumerate(top):
            e = top[k + 1][1] if k + 1 < len(top) else len(v.doc)
            if e > p:
                parts.append((t, list(range(p, e))))
        self._split(parts)

    def extract(self):
        v = self.need()
        if v:
            d = D.PagesDlg(self, "Trích xuất trang", v.doc, v.cur, self._sel(), "Trích xuất", "extract", "range")
            if d.exec():
                self._extract(d.pages())

    def _extract(self, pages):
        v = self.may("copy")
        if not v:
            return
        out = self._out("Lưu trang trích xuất", f" - trang {D.to_ranges(pages).replace(', ', '_')}")
        if out:
            ok, r = run_task(self, "Trích xuất trang", ops.extract(v.doc.snap(), pages, out))
            if ok:
                self.open_path(r)

    def compress(self):
        v = self.may("edit")
        if v:
            out = self._out("Lưu tệp nén", " - nén")
            if out:
                a = len(v.doc.snap())
                ok, r = run_task(self, "Nén tệp PDF", ops.compress(v.doc.snap(), out))
                if ok:
                    self.say(f"Đã nén: {a / 1024:.0f} KB → {os.path.getsize(r) / 1024:.0f} KB.")

    def add_bookmark(self):
        v = self.need()
        if not v:
            return
        t, ok = QInputDialog.getText(self, "Thêm dấu trang", f"Tên dấu trang cho trang {v.cur + 1}:", text=f"Trang {v.cur + 1}")
        if ok and t.strip():
            toc = v.doc.d.get_toc()
            k = next((j for j, x in enumerate(toc) if x[2] > v.cur + 1), len(toc))
            v.doc.begin("Dấu trang")
            toc.insert(k, [1, t.strip(), v.cur + 1])
            lv = 0
            for x in toc:
                x[0] = min(x[0], lv + 1)
                lv = x[0]
            v.doc.d.set_toc(toc)
            v.doc.end([v.cur])
            self._toc(v)

    def del_bookmark(self):
        v = self.need()
        it = self.side.toc.currentItem()
        if v and it:
            toc = v.doc.d.get_toc()
            toc.pop(it.data(0, Qt.ItemDataRole.UserRole + 1))
            lv = 0
            for x in toc:
                x[0] = min(x[0], lv + 1)
                lv = x[0]
            v.doc.begin("Dấu trang")
            v.doc.d.set_toc(toc)
            v.doc.end([v.cur])
            self._toc(v)

    # ------------------------------------------------------------------ in & chuyển đổi
    def print_(self):
        v = self.may("print")
        if v and PrintDialog(self, v.doc, v.cur).exec():
            self.say("✓ Đã gửi bản in tới máy in.")

    def to_pdf(self, files=()):
        d = D.BatchPdfDlg(self, files)
        self.gom_dlg["topdf"] = d
        try:
            ok = d.exec()
        finally:
            self.gom_dlg.pop("topdf", None)
        if ok:
            fs = [r[0] for r in d.t.rows()]
            ok, r = run_task(self, f"Chuyển {len(fs)} tệp sang PDF", ops.to_pdf_batch(fs, d.dir.text() if d.other.isChecked() else None, d.over.isChecked()))
            if ok and r and len(r) == 1:
                self.open_path(r[0])

    def img2pdf(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Chọn ảnh", D.last_dir(), f"Ảnh ({ops.filt(IMG)})")
        if fs:
            out, _ = QFileDialog.getSaveFileName(self, "Lưu PDF", os.path.join(os.path.dirname(fs[0]), "Ảnh.pdf"), "PDF (*.pdf)")
            if out:
                ok, r = run_task(self, "Ảnh → PDF", ops.images_job(fs, out))
                if ok:
                    self.open_path(r)

    def pdf2word(self):
        v = self.may("copy")
        if v:
            out = self._out("Lưu tệp Word", "", "docx", "Word (*.docx)")
            if out:
                run_task(self, "PDF → Word", ops.pdf_to_word(v.doc.snap(), out))

    def pdf2img(self):
        v = self.may("copy")
        if v:
            d = D.ImagesDlg(self, v.doc, v.cur, self._sel())
            if d.exec():
                f = QFileDialog.getExistingDirectory(self, "Lưu ảnh vào thư mục", D.last_dir())
                if f:
                    run_task(self, "PDF → Ảnh", ops.pdf_to_images(v.doc.snap(), f, self._base(), d.dpi.currentData(), d.fmt.currentText(), d.rp.pages()))

    def pdf2txt(self):
        v = self.may("copy")
        if v:
            out = self._out("Lưu văn bản", "", "txt", "Văn bản (*.txt)")
            if out:
                run_task(self, "PDF → Chữ", ops.pdf_to_text(v.doc.snap(), out))

    # ------------------------------------------------------------------ dạy học
    def reading(self):
        self.reading_on = not self.reading_on
        self.peek(False)
        self.ribbon.setVisible(not self.reading_on and self.rmode != "an" and not self.full)
        self._sync()
        if self.reading_on:
            self.say("Chế độ đọc — nhấn Esc hoặc ⌘R để hiện lại.")

    def present(self):
        self.full = not self.full
        f = self.full
        for w in (self.header, self.status):
            w.setVisible(not f)
        self.peek(False)
        self.ribbon.setVisible(not f and self.rmode != "an" and not self.reading_on)
        self._sync()
        if f:
            self._was_max = self.isMaximized()
            self.showFullScreen()
            if self.view():
                self.toggle_penbar(True)
                QTimer.singleShot(400, lambda: self.view() and self.view().set_fit("width"))
        else:
            self.showMaximized() if getattr(self, "_was_max", False) else self.showNormal()
            if self.penbar:
                self.penbar.hide()

    def toggle_penbar(self, show=None):
        if not self.penbar:
            self.penbar = PenBar(self, self.stack)
            self.penbar.hide()
        on = self.penbar.isHidden() if show is None else show
        self.penbar.setVisible(on)
        if on:
            self.penbar.adjustSize()
            self.penbar.move(14, max(10, (self.stack.height() - self.penbar.height()) // 2))
            self.penbar.raise_()
            self.penbar.sync(self.view().tool if self.view() else "select")

    def toggle_grid(self):
        self.o.grid = self.b_grid.isChecked()
        self._repaint()

    def gadget(self, n):
        if n == "timer":
            return dongho.bat_tat(self)
        v = self.need()
        if not v:
            return
        w = getattr(self, n)
        if w is None:
            w = {"casio": lambda: Casio(self.stack), "ruler": lambda: Ruler(v), "prot": lambda: Protractor(v)}[n]()
            setattr(self, n, w)
            w.hide()
        w.setVisible(w.isHidden())
        if w.isVisible():
            if n == "casio":
                w.adjustSize()
                w.move(self.stack.width() - w.width() - 30, 24)
            else:
                self.say("Kéo để di chuyển, kéo chấm vàng để xoay, nháy đúp để cất.")
            w.raise_()

    def whiteboard(self):
        d = fitz.open()
        d.new_page(width=960, height=600)
        doc = Document(d, None, "Bảng trắng.pdf")
        w = self.dich()
        w.add_doc(doc).set_tool("pen")
        w.set_ribbon(2)

    def board_page(self):
        v = self.need()
        if v:
            r = v.doc.d[v.cur].rect
            k = v.cur + 1
            self._edit("Thêm trang", lambda d: d.new_page(k if k < len(d) else -1, width=r.width, height=r.height))
            v.goto(k)

    # ------------------------------------------------------------------ trợ giúp
    def install_services(self):
        if QMessageBox.question(self, "PDF-HT", "Cài thêm vào máy Mac:\n\n• Menu chuột phải trong Finder: “Ghép thành 1 PDF”, “Chuyển sang PDF”\n"
                                "• Trong mọi hộp thoại in: nút PDF → “Mở bằng PDF-HT”\n\nThầy có muốn cài không?") != QMessageBox.StandardButton.Yes:
            return
        try:
            macos.install()
            QMessageBox.information(self, "PDF-HT", "Đã cài. Trong Finder, chọn nhiều tệp → chuột phải → Tác vụ nhanh (hoặc Dịch vụ).\n\nNếu chưa thấy, bật tại: "
                                    "Cài đặt hệ thống → Cài đặt chung → Mục đăng nhập & Phần mở rộng → Finder.")
        except Exception as ex:
            QMessageBox.warning(self, "PDF-HT", f"Chưa cài được: {ex}")

    def set_default(self):
        if nen.WIN:
            QMessageBox.information(self, "PDF-HT", "Windows sẽ mở trang Ứng dụng mặc định.\n\nThầy gõ “.pdf” vào ô tìm, bấm vào ứng dụng đang hiện, chọn PDF-HT rồi bấm Đặt mặc định.\n\n"
                                    "Cách khác: chuột phải một tệp PDF → Mở bằng → Chọn ứng dụng khác → PDF-HT → Luôn dùng.")
            try:
                os.startfile("ms-settings:defaultapps?registeredAppUser=PDF-HT")
            except OSError:
                os.startfile("ms-settings:defaultapps")
            return
        if QMessageBox.question(self, "PDF-HT", "Đặt PDF-HT làm ứng dụng mở tệp PDF mặc định?") != QMessageBox.StandardButton.Yes:
            return
        ok = macos.set_default()
        QMessageBox.information(self, "PDF-HT", ("Đã gửi yêu cầu. Nếu macOS hỏi, thầy chọn dùng PDF-HT.\n\n" if ok else "macOS không cho đặt tự động.\n\n") +
                                "Cách làm tay: chuột phải một tệp PDF → Lấy thông tin → Mở bằng: PDF-HT → Thay đổi tất cả.")

    def help(self):
        D.info(self, "Cách dùng PDF-HT", """
<h3 style='color:#7B1230'>Sửa chữ ngay trên PDF</h3><ol><li>Bấm <b>Chỉnh sửa</b> (phím E), rê chuột thấy khung nét đứt quanh đoạn chữ.</li>
<li><b>Nháy đúp</b> vào chữ để sửa. Công thức hiện thành ảnh nhỏ nên không bao giờ vỡ. Xong thì bấm ra ngoài.</li>
<li>Muốn sửa một kí hiệu <i>trong</i> công thức: nháy đúp đúng vào công thức đó.</li><li>Kéo để di chuyển, kéo ô vuông để co giãn, phím mũi tên nhích từng chút, Delete để xoá.</li></ol>
<h3 style='color:#7B1230'>Tìm và thay thế</h3>⌘F để tìm, ⌥⌘F để thay. <b>Thay tất cả</b> sửa cả tệp trong một lần bấm.
<h3 style='color:#7B1230'>Xử lí trang</h3>Thẻ <b>Công cụ trang</b>: ghép, tách, trích xuất, xoay, xoá, cắt lề, đánh số. Kéo thả hình trang ở cột trái để đổi thứ tự.
<h3 style='color:#7B1230'>In</h3>⌘P: nhiều trang/tờ, sách gấp, hai mặt, làm trắng nền bản scan, hoặc lưu thành PDF.
<h3 style='color:#7B1230'>Nhiều tệp cùng lúc</h3>Thẻ <b>Trang chủ</b> → <b>Cửa sổ</b>: chọn mở các tệp theo thẻ hay mỗi tệp một cửa sổ riêng. Kéo một thẻ ra ngoài (hoặc bấm chuột phải vào thẻ) để tách nó thành cửa sổ; kéo thẻ lên đầu cửa sổ khác để gộp lại.
<h3 style='color:#7B1230'>Dạy học</h3>F11 để trình chiếu kèm thanh bút. Bút vẽ xong <b>giữ yên 0,6 giây</b> sẽ tự nắn thành đường thẳng, hình tròn, tam giác, chữ nhật.
<h3 style='color:#7B1230'>Con dấu, chữ kí, chú thích</h3>Thẻ <b>Vẽ &amp; Chú thích</b>: chọn con dấu hoặc chữ kí rồi bấm vào trang; kéo để di chuyển, kéo ô vuông để phóng to. Danh sách chú thích nằm ở cột trái.
<h3 style='color:#7B1230'>Biểu mẫu</h3>Thẻ <b>Biểu mẫu</b>: đánh ✓ ✗, đặt ô gõ chữ, ô chọn cho học sinh điền. <b>Dò ô tự động</b> biến chỗ chấm …… thành ô; <b>Gộp phiếu → Excel</b> gom câu trả lời.
<h3 style='color:#7B1230'>Bản scan</h3>Thẻ <b>Tiện ích</b> → <b>Nhận dạng chữ (OCR)</b>: sau đó tìm kiếm, bôi đen, chép được như tệp thường. Chạy ngay trên máy, không gửi lên mạng.
<h3 style='color:#7B1230'>Bảo vệ</h3><b>Che vùng</b> rồi <b>Xoá hẳn</b> để xoá vĩnh viễn thông tin riêng. <b>Phủ trắng</b> chỉ che mắt, chữ bên dưới vẫn còn. <b>Đặt mật khẩu</b> có thể cấm in, chép, sửa.""")

    def keys_help(self):
        rows = [("Q / W / E", "Chọn · Bàn tay · Chỉnh sửa"), ("B / M / X", "Bút · Tô sáng · Tẩy"), ("T / L", "Thêm chữ · Con trỏ laser"), ("← →", "Trang trước / sau"),
                ("F11 hoặc ⌃⌘F", "Trình chiếu toàn màn hình"), ("⌘F / ⌥⌘F", "Tìm / Thay thế"), ("⌘O  ⌘S  ⇧⌘S  ⌘P", "Mở · Lưu · Lưu thành · In"), ("⌘Z / ⇧⌘Z", "Hoàn tác / Làm lại"),
                ("⌘B  ⌘I  ⌘U", "Đậm · Nghiêng · Gạch chân (khi đang sửa chữ)"), ("⌘↩ / Esc", "Xong / Huỷ khi đang sửa chữ"), ("⌘+  ⌘−  ⌘0", "Phóng to · Thu nhỏ · 100%"),
                ("⌘1 / ⌘2", "Vừa rộng / Vừa trang"), ("F4 hoặc ⌥⌘L", "Ẩn / hiện khung bên trái"), ("⌥⌘R / ⌘R", "Thu gọn thanh công cụ / Chế độ đọc"), ("⌘G", "Lưới trang"), ("⇧⌘K", "Kẻ ô ly, dòng chấm để viết"), ("⇧⌘X", "Chụp vùng vào bộ nhớ tạm"), ("⇧⌘N", "Cửa sổ mới"), ("⇧⌘T / ⇧⌘G", "Tách thẻ ra cửa sổ riêng / Gộp các cửa sổ"), ("⌘D", "Nhân bản đối tượng"), ("Mũi tên (khi chọn)", "Nhích 0,5 pt; giữ ⇧ nhích 5 pt"), ("Chụm 2 ngón", "Phóng to / thu nhỏ")]
        D.info(self, "Phím tắt", "<table cellpadding=7>" + "".join(f"<tr><td style='color:#7B1230; font-weight:700'>{a}</td><td>{b}</td></tr>" for a, b in rows) + "</table>", 520)

    def about(self):
        D.info(self, "Giới thiệu PDF-HT", f"""<p style='font-size:16px'><b>PDF-HT {VERSION}</b> — phần mềm đọc, sửa, ghép và in PDF cho thầy cô, chạy trên macOS và Windows.</p>
<p>Dùng thư viện mã nguồn mở: MuPDF / PyMuPDF (AGPL-3.0), Qt / PySide6 (LGPL), python-docx, font Latin Modern (GUST).</p>""", 520)


class App(QApplication):
    def __init__(self, argv):
        super().__init__(argv)
        self.san_sang, self.pending = False, []

    def event(self, e):
        if e.type() == QEvent.Type.FileOpen:
            f = e.file()
            if f:
                mo_tep([f]) if self.san_sang and cuaso.truoc() else self.pending.append(f)
            return True
        return super().event(e)


import getpass
SOCK = os.environ.get("PDFHT_SOCK") or "pdfht-" + "".join(c for c in getpass.getuser() if c.isalnum())


def _tu_nhien(p):
    """Sắp xếp tên tệp theo kiểu con người: Đề 2 đứng trước Đề 10."""
    import re
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", os.path.basename(p))]


def mo_tep(fs):
    """Mở các tệp từ bên ngoài (nháy đúp, menu chuột phải) rồi đưa cửa sổ chứa tệp ra trước."""
    w = None
    for f in fs:
        w = cuaso.truoc().open_path(f) or w
    if w:
        w.len_truoc()


def handle(win, m):
    fs = m.get("files", [])
    mode = m.get("mode")
    if fs and mode not in ("merge", "topdf"):
        return mo_tep(fs)
    win.len_truoc()
    if mode in ("merge", "topdf"):
        # Windows mở mỗi tệp được chọn bằng một lệnh riêng: gom lại trong chốc lát rồi mới mở một hộp duy nhất
        d = win.gom_dlg.get(mode)
        if d is not None:
            co = {r[0] for r in d.t.rows()}
            d.t.add([f for f in sorted(fs, key=_tu_nhien) if f not in co])
            d.raise_()
            d.activateWindow()
            return
        g = win.gom.setdefault(mode, [])
        g += [f for f in fs if f not in g]
        t = win.gom_tm.get(mode)
        if t is None:
            t = win.gom_tm[mode] = QTimer(QApplication.instance())
            t.setSingleShot(True)
            t.timeout.connect(lambda mode=mode: _mo_gom(cuaso.truoc() or win, mode))
        t.start(900 if nen.WIN else 150)


def _mo_gom(win, mode):
    fs = sorted(win.gom.pop(mode, []), key=_tu_nhien)
    (win.merge if mode == "merge" else win.to_pdf)(fs)


def main():
    if "--job" in sys.argv:
        job()
    if "--tu-kiem-tra" in sys.argv:
        from pdfht import selftest
        return selftest.run(sys.argv[-1])
    args = [a for a in sys.argv[1:] if not a.startswith("-psn")]
    mode = "merge" if "--merge" in args else "topdf" if "--topdf" in args else "open"
    files = [os.path.abspath(a) for a in args if not a.startswith("--") and os.path.exists(a)]
    app = App(sys.argv[:1])
    app.setApplicationName("PDF-HT")
    app.setApplicationDisplayName("PDF-HT")
    msg = {"mode": mode, "files": files}
    def giao():
        """Đã có PDF-HT đang chạy → giao việc cho nó."""
        s = QLocalSocket()
        s.connectToServer(SOCK)
        if not s.waitForConnected(250):
            return False
        if nen.WIN:                        # cho phép PDF-HT đang chạy tự đưa cửa sổ của nó lên trên
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        s.write(json.dumps(msg).encode() + b"\n")
        s.waitForBytesWritten(1000)
        s.disconnectFromServer()
        return True
    if giao():
        return 0
    # chọn nhiều tệp rồi bấm chuột phải: Windows chạy nhiều PDF-HT cùng lúc → chỉ một cái được mở cửa sổ
    from PySide6.QtCore import QLockFile, QThread
    lk = QLockFile(os.path.join(nen.cache_dir(), SOCK + ".lock"))
    lk.setStaleLockTime(0)
    for _ in range(3):                    # chờ cái đang mở dựng xong (tối đa ~36 giây) rồi giao việc cho nó
        if lk.tryLock(0):
            break
        for _ in range(120):
            if giao():
                return 0
            QThread.msleep(100)
        lk.removeStaleLockFile()
    app.khoa = lk
    QLocalServer.removeServer(SOCK)
    srv = QLocalServer()
    srv.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    srv.listen(SOCK)
    theme.apply(app)
    vi.install(app)
    win = Main()

    def oops(t, ex, tb):
        """Lỗi bất ngờ: báo cho người dùng, không để mất im lặng."""
        if issubclass(t, KeyboardInterrupt):
            return
        traceback.print_exception(t, ex, tb)
        w = cuaso.truoc()
        if w is None or "already deleted" in str(ex):          # việc hẹn giờ của một cửa sổ vừa đóng: bỏ qua
            return
        if issubclass(t, Locked):
            QTimer.singleShot(0, lambda: QMessageBox.information(w, "PDF-HT", str(ex)))
        else:
            w.say(f"Có lỗi: {ex}")
    sys.excepthook = oops

    def conn():
        c = srv.nextPendingConnection()

        def rd():
            while c.canReadLine():
                try:
                    handle(cuaso.truoc(), json.loads(bytes(c.readLine()).decode()))
                except ValueError:
                    pass
        c.readyRead.connect(rd)
        rd()
    srv.newConnection.connect(conn)
    if not nen.MAC:
        from PySide6.QtGui import QImage
        im = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
        im.fill(Qt.GlobalColor.transparent)
        p = QPainter(im)
        theme.logo(p, QRectF(16, 16, 224, 224))
        p.end()
        app.setWindowIcon(QIcon(QPixmap.fromImage(im)))
    win.show()
    win.updater.auto()
    camon.tu_dong(app, cuaso.truoc)
    handle(win, msg)
    del win                                # cửa sổ do cuaso.MO giữ, đóng là dọn được
    mo_tep(app.pending)
    app.san_sang = True
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
