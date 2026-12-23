"""Cột trái (trang thu nhỏ, dấu trang, kết quả tìm), thanh tìm kiếm, màn hình chào."""
import os
import pymupdf as fitz
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, QTimer, Signal, QModelIndex, QEvent
from PySide6.QtGui import QPainter, QColor, QImage, QPen, QFont, QLinearGradient, QTextDocument, QPainterPath, QKeyEvent
from PySide6.QtWidgets import (QWidget, QListWidget, QListWidgetItem, QStyledItemDelegate, QStyle, QVBoxLayout, QHBoxLayout, QStackedWidget, QLabel,
                               QTreeWidget, QTreeWidgetItem, QLineEdit, QCheckBox, QFrame, QAbstractItemView, QMenu, QInputDialog, QSplitter)
from . import theme, icons, nen
from .theme import PopButton


class _ThumbDel(QStyledItemDelegate):
    W = 118

    def __init__(self, th):
        super().__init__(th)
        self.th = th

    def sizeHint(self, o, ix):
        s = self.th.size_of(ix.row())
        return QSize(self.W + 30, int(self.W * s[1] / s[0]) + 38 if s[1] <= s[0] * 1.6 else int(self.W * 1.6) + 38)

    def paint(self, p, o, ix):
        i = ix.row()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(o.rect).adjusted(4, 3, -4, -3)
        sel = bool(o.state & QStyle.StateFlag.State_Selected)
        if sel or i == self.th.cur:
            p.setPen(QPen(QColor(theme.BUR_L), 1.6) if i == self.th.cur else QPen(QColor("#E3B8C4"), 1))
            p.setBrush(QColor("#F3D9E0") if sel else QColor("#FAECEF"))
            p.drawRoundedRect(r, 12, 12)
        s = self.th.size_of(i)
        h = r.height() - 32
        w = min(self.W, h * s[0] / s[1])
        h = w * s[1] / s[0]
        t = QRectF(r.center().x() - w / 2, r.top() + 8, w, h)
        p.fillRect(t.translated(0, 2).adjusted(-1, -1, 1, 1), QColor(90, 11, 34, 40))
        img = self.th.image(i)
        p.drawImage(t, img) if img is not None else p.fillRect(t, QColor("#fff"))
        f = QFont(o.font)
        f.setPixelSize(12)
        f.setBold(i == self.th.cur)
        p.setFont(f)
        p.setPen(QColor(theme.BUR if i == self.th.cur else theme.MUTED))
        p.drawText(QRectF(r.left(), t.bottom() + 3, r.width(), 18), Qt.AlignmentFlag.AlignCenter, str(i + 1))


class Thumbs(QListWidget):
    WIDE = False            # True: xếp lưới (kéo thả theo chiều ngang)
    px = 236
    go = Signal(int)
    reorder = Signal(list)
    menu = Signal(object)

    def __init__(self):
        super().__init__()
        self.doc, self.cur, self.cache, self.sizes = None, 0, {}, []
        self.setItemDelegate(_ThumbDel(self))
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setStyleSheet(f"QListWidget{{border:0; background:transparent;}} QListWidget::item{{background:transparent;}}")
        self.itemClicked.connect(lambda it: self.go.emit(self.row(it)))
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda p: self.menu.emit(self.mapToGlobal(p)))
        self.want = set()
        self.tm = QTimer(self)
        self.tm.setSingleShot(True)
        self.tm.timeout.connect(self._one)

    def size_of(self, i):
        return self.sizes[i] if i < len(self.sizes) else (595, 842)

    def set_doc(self, doc, cur=0):
        self.doc, self.cur = doc, cur
        self.cache, self.want = {}, set()
        self.reload()

    def reload(self):
        self.blockSignals(True)
        n = len(self.doc) if self.doc else 0
        self.sizes = []
        for i in range(n):
            r = self.doc.d[i].rect
            self.sizes.append((max(1, r.width), max(1, r.height)))
        sc = self.verticalScrollBar().value()
        self.clear()
        for i in range(n):
            self.addItem(QListWidgetItem())
        self.verticalScrollBar().setValue(sc)
        self.blockSignals(False)
        self.viewport().update()

    def image(self, i):
        if not self.doc or i >= len(self.doc):
            return None
        k = self.doc.page_rev(i)
        c = self.cache.get(i)
        if c is None or c[0] != k:
            self.want.add(i)
            if not self.tm.isActive():
                self.tm.start(30)
        return c[1] if c else None

    def _one(self):
        if not self.want or not self.doc:
            return
        i = min(self.want, key=lambda x: abs(x - self.cur))
        self.want.discard(i)
        if i < len(self.doc):
            s = self.px / self.size_of(i)[0]
            pm = self.doc.d[i].get_pixmap(matrix=fitz.Matrix(s, s), alpha=False)
            self.cache[i] = (self.doc.page_rev(i), QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888).copy())
            if len(self.cache) > 500:
                self.cache.pop(next(iter(self.cache)))
        self.viewport().update()
        if self.want:
            self.tm.start(5)

    def set_cur(self, i):
        self.cur = i
        if i < self.count():
            self.scrollToItem(self.item(i), QAbstractItemView.ScrollHint.EnsureVisible)
        self.viewport().update()

    def keyPressEvent(self, e):
        """Phím mũi tên, Trang lên/xuống, Home, End: chọn trang nào thì mở luôn trang đó."""
        K = Qt.Key
        k, m = e.key(), e.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        nav = (K.Key_Up, K.Key_Down, K.Key_Left, K.Key_Right, K.Key_PageUp, K.Key_PageDown, K.Key_Home, K.Key_End)
        if self.WIDE or not self.count():
            super().keyPressEvent(e)
        elif k in nav and m in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier):
            if m == Qt.KeyboardModifier.NoModifier and self.currentRow() != self.cur < self.count():
                self.setCurrentRow(self.cur)                 # đã cuộn sang trang khác thì đi tiếp từ trang đang xem
            if k in (K.Key_Left, K.Key_Right):
                e = QKeyEvent(e.type(), K.Key_Up if k == K.Key_Left else K.Key_Down, m)
            super().keyPressEvent(e)
            if self.currentRow() >= 0:
                self.go.emit(self.currentRow())
        elif k in (K.Key_Return, K.Key_Enter) and self.currentRow() >= 0:
            self.go.emit(self.currentRow())
        elif e.text().strip() and m == Qt.KeyboardModifier.NoModifier:
            e.ignore()                                       # chữ cái: để cửa sổ chính dùng làm phím tắt công cụ
        else:
            super().keyPressEvent(e)

    def selected(self):
        return sorted(self.row(x) for x in self.selectedItems())

    def dropEvent(self, e):
        if e.source() is not self:
            e.ignore()
            return
        mv = self.selected()
        ix = self.indexAt(e.position().toPoint())
        t = ix.row() if ix.isValid() else self.count()
        if ix.isValid() and (e.position().x() > self.visualRect(ix).center().x() if self.WIDE else e.position().y() > self.visualRect(ix).center().y()):
            t += 1
        order = [i for i in range(t) if i not in mv] + mv + [i for i in range(t, self.count()) if i not in mv]
        e.setDropAction(Qt.DropAction.IgnoreAction)
        e.accept()
        if order != list(range(self.count())):
            QTimer.singleShot(0, lambda: self.reorder.emit(order))


class _HitDel(QStyledItemDelegate):
    def sizeHint(self, o, ix):
        return QSize(100, 48 if ix.data(Qt.ItemDataRole.UserRole)[1] else 28)

    def paint(self, p, o, ix):
        p.save()
        if not ix.data(Qt.ItemDataRole.UserRole)[1]:
            f = QFont(theme.FONT)
            f.setPixelSize(12)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(theme.BUR))
            p.drawText(o.rect.adjusted(8, 4, 0, 0), Qt.AlignmentFlag.AlignVCenter, ix.data(Qt.ItemDataRole.UserRole)[2].strip("— "))
            p.restore()
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = o.rect.adjusted(2, 2, -2, -2)
        if o.state & (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#F3D9E0" if o.state & QStyle.StateFlag.State_Selected else "#FAECEF"))
            p.drawRoundedRect(r, 9, 9)
        a, b, c = ix.data(Qt.ItemDataRole.UserRole)
        import html
        d = QTextDocument()
        d.setDocumentMargin(3)
        d.setDefaultFont(QFont(theme.FONT, 12))
        d.setTextWidth(r.width() - 4)
        d.setHtml(f"<span style='color:{theme.TEXT}'>{html.escape(a[-16:])}<b style='background:#FBE08A'>{html.escape(b)}</b>{html.escape(c)}</span>")
        p.setClipRect(r)
        p.translate(r.topLeft())
        d.drawContents(p)
        p.restore()


class EdgeBar(QWidget):
    """Vạch mảnh ở mép phải cột trái, có mũi tên: bấm để ẩn / hiện khung (kiểu Foxit)."""

    def __init__(self, side):
        super().__init__(side)
        self.side, self.hot = side, False
        self.setFixedWidth(12)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e):
        self.hot = True
        self.update()

    def leaveEvent(self, e):
        self.hot = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.side.set_open(not self.side.is_open)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.hot:
            p.fillRect(self.rect(), QColor("#EBCFD7"))
        x, y, d = self.width() / 2, self.height() / 2, 3 if self.side.is_open else -3
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.BUR))
        p.drawPolygon([QPointF(x - d, y), QPointF(x + d, y - 6), QPointF(x + d, y + 6)])


class Side(QWidget):
    opened = Signal(bool)
    goHit = Signal(int)
    goPage = Signal(int)
    goNote = Signal(int, int)
    delNote = Signal(int, int)
    shown = Signal(int)
    MIN, wide = 222, 244

    def __init__(self):
        super().__init__()
        self.is_open = True
        self.setMinimumWidth(self.MIN)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        strip = QVBoxLayout()
        strip.setContentsMargins(4, 8, 2, 8)
        self.bt = []
        for k, (ic, t) in enumerate((("thumbs", "Trang"), ("bookmark", "Dấu trang"), ("search", "Kết quả tìm"), ("comments", "Chú thích"))):
            b = PopButton("", ic, "icon", t, checkable=True, on=lambda k=k: self._icon(k))
            strip.addWidget(b)
            self.bt.append(b)
        strip.addStretch()
        h.addLayout(strip)
        self.st = QStackedWidget()
        h.addWidget(self.st, 1)
        self.thumbs = Thumbs()
        self.st.addWidget(self._wrap("Trang", self.thumbs))
        self.toc = QTreeWidget()
        self.toc.setHeaderHidden(True)
        self.toc.setStyleSheet("QTreeWidget{border:0; background:transparent;}")
        self.toc.itemClicked.connect(lambda it: self.goPage.emit(it.data(0, Qt.ItemDataRole.UserRole)))
        self.b_addmark = PopButton("Thêm dấu trang", "plus", "soft")
        self.b_delmark = PopButton("", "trash", "icon", "Xoá dấu trang")
        self.st.addWidget(self._wrap("Dấu trang", self.toc, self.b_addmark, self.b_delmark))
        self.hits = QListWidget()
        self.hits.setItemDelegate(_HitDel(self.hits))
        self.hits.setStyleSheet("QListWidget{border:0; background:transparent;}")
        self.hits.itemClicked.connect(self._hit)
        self.hl = QLabel("")
        self.hl.setStyleSheet(f"color:{theme.MUTED}; padding:0 8px;")
        self.st.addWidget(self._wrap("Kết quả tìm", self.hits, self.hl))
        self.notes = QListWidget()
        self.notes.setWordWrap(True)
        self.notes.setStyleSheet("QListWidget{border:0; background:transparent;}")
        self.notes.itemClicked.connect(lambda it: self.goNote.emit(*it.data(Qt.ItemDataRole.UserRole)))
        self.notes.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.notes.customContextMenuRequested.connect(self._note_menu)
        self.nl = QLabel("")
        self.nl.setStyleSheet(f"color:{theme.MUTED}; padding:0 8px;")
        self.st.addWidget(self._wrap("Chú thích", self.notes, self.nl))
        for w, f in ((self.toc, lambda: self.toc.currentItem() and self.goPage.emit(self.toc.currentItem().data(0, Qt.ItemDataRole.UserRole))), (self.hits, lambda: self._hit(self.hits.currentItem())),
                     (self.notes, lambda: self.notes.currentItem() and self.goNote.emit(*self.notes.currentItem().data(Qt.ItemDataRole.UserRole)))):
            w.installEventFilter(self)
            w.follow = f
        self.edge = EdgeBar(self)
        h.addWidget(self.edge)
        self._tips()
        self.show_tab(0)

    def _hit(self, it):
        if it is not None and it.data(Qt.ItemDataRole.UserRole + 1) is not None:
            self.goHit.emit(it.data(Qt.ItemDataRole.UserRole + 1))

    def eventFilter(self, w, e):
        """Đi bằng bàn phím trong dấu trang, kết quả tìm, chú thích: trang nhảy theo."""
        K = Qt.Key
        if e.type() == QEvent.Type.KeyPress and e.key() in (K.Key_Up, K.Key_Down, K.Key_PageUp, K.Key_PageDown, K.Key_Home, K.Key_End, K.Key_Return, K.Key_Enter):
            QTimer.singleShot(0, w.follow)
        return super().eventFilter(w, e)

    def _note_menu(self, p):
        it = self.notes.itemAt(p)
        if it:
            m = QMenu(self)
            m.addAction("Xoá chú thích này", lambda: self.delNote.emit(*it.data(Qt.ItemDataRole.UserRole)))
            m.exec(self.notes.mapToGlobal(p))

    def set_notes(self, rows):
        ic = {"Ghi chú": "note", "Tô sáng": "hl", "Gạch chân": "underline", "Gạch sóng": "wave", "Gạch ngang": "strike", "Con dấu": "stamp", "Nét bút": "pen", "Vùng sẽ che": "redact",
              "Đoạn thẳng": "line", "Hình chữ nhật": "rect", "Hình tròn": "oval"}
        sc = self.notes.verticalScrollBar().value()
        self.notes.clear()
        for i, x, k, s, _ in rows[:2000]:
            it = QListWidgetItem(icons.icon(ic.get(k, "poly"), 18), f"Trang {i + 1} · {k}" + (f"\n{s[:120]}" if s else ""))
            it.setData(Qt.ItemDataRole.UserRole, (i, x))
            it.setToolTip(s or k)
            self.notes.addItem(it)
        self.nl.setText(f"{len(rows)} chú thích" if rows else "Chưa có chú thích nào.")
        self.notes.verticalScrollBar().setValue(sc)

    def _wrap(self, title, w, *extra):
        q = QWidget()
        v = QVBoxLayout(q)
        v.setContentsMargins(2, 8, 2, 2)
        v.setSpacing(4)
        lb = QLabel(title)
        lb.setStyleSheet(f"color:{theme.BUR}; font-weight:700; padding-left:8px;")
        v.addWidget(lb)
        if extra:
            h = QHBoxLayout()
            for x in extra:
                h.addWidget(x)
            h.addStretch()
            v.addLayout(h)
        v.addWidget(w, 1)
        return q

    def _icon(self, k):
        """Bấm biểu tượng: mở khung đó; bấm lại biểu tượng đang mở thì thu khung vào."""
        if self.is_open and self.st.currentIndex() == k:
            self.set_open(False)
        else:
            self.show_tab(k)

    def _tips(self):
        self.edge.setToolTip(nen.keys("Ẩn khung bên trái (F4)" if self.is_open else "Hiện khung bên trái (F4)"))

    def _marks(self):
        for j, b in enumerate(self.bt):
            b.setChecked(self.is_open and j == self.st.currentIndex())

    def set_open(self, on):
        """Ẩn khung chỉ còn dải biểu tượng, hoặc hiện lại đúng bề rộng cũ."""
        if on != self.is_open:
            sp = self.parentWidget() if isinstance(self.parentWidget(), QSplitter) else None
            if not on:
                if self.isVisible():
                    self.wide = self.width()
                if len(self.thumbs.selected()) > 1:       # khung đã ẩn thì không giữ nhóm trang chọn mà người dùng không còn thấy
                    self.thumbs.clearSelection()
            self.is_open = on
            self.st.setVisible(on)
            if on:
                self.setMaximumWidth(16777215)
                self.setMinimumWidth(self.MIN)
                if sp:
                    tot = sum(sp.sizes())
                    w = max(self.MIN, self.wide)
                    sp.setSizes([w, max(1, tot - w)])
                QTimer.singleShot(0, lambda: self.thumbs.set_cur(self.thumbs.cur))
            else:
                self.layout().activate()
                w = self.layout().minimumSize().width()
                tot = sum(sp.sizes()) if sp else 0
                self.setFixedWidth(w)
                if sp:                                    # nhường chỗ vừa trống cho trang PDF
                    sp.setSizes([w, max(1, tot - w)])
            self._tips()
            self.edge.update()
            self.opened.emit(on)
        self._marks()
        if on:
            self.shown.emit(self.st.currentIndex())

    def show_tab(self, k, mo=True):
        """mo=False: chỉ đổi thẻ, không bật khung lên nếu người dùng đang ẩn."""
        self.st.setCurrentIndex(k)
        if mo or self.is_open:
            self.set_open(True)
        else:
            self._marks()

    def set_toc(self, toc):
        self.toc.clear()
        stack = {0: self.toc.invisibleRootItem()}
        for n, (l, t, p) in enumerate(toc):
            par = stack.get(l - 1) or self.toc.invisibleRootItem()
            it = QTreeWidgetItem(par, [t])
            it.setIcon(0, icons.icon("bookmark", 16))
            it.setData(0, Qt.ItemDataRole.UserRole, max(0, p - 1))
            it.setData(0, Qt.ItemDataRole.UserRole + 1, n)
            it.setToolTip(0, f"{t} — trang {p}")
            stack[l] = it
        self.toc.expandToDepth(1)

    def set_hits(self, hits, done=True):
        self.hits.clear()
        last = -1
        for k, h in enumerate(hits[:3000]):
            if h["page"] != last:
                last = h["page"]
                it = QListWidgetItem(f"Trang {last + 1}")
                it.setData(Qt.ItemDataRole.UserRole, (f"", f"", f"— Trang {last + 1} —"))
                it.setFlags(Qt.ItemFlag.NoItemFlags)
                self.hits.addItem(it)
            it = QListWidgetItem()
            it.setData(Qt.ItemDataRole.UserRole, h["ctx"])
            it.setData(Qt.ItemDataRole.UserRole + 1, k)
            self.hits.addItem(it)
        self.hl.setText(f"{len(hits)} kết quả" if done else f"{len(hits)} kết quả…")


class FindBar(QFrame):
    """Thanh tìm / thay thế nổi góc trên phải."""

    def __init__(self, win, parent):
        super().__init__(parent)
        self.win = win
        self.setObjectName("fb")
        self.setStyleSheet(f"#fb{{background:#fff; border:1.5px solid {theme.LINE}; border-radius:16px;}} QLineEdit{{border-radius:9px;}}")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 6, 6, 8)
        v.setSpacing(2)
        h = QHBoxLayout()
        h.setSpacing(2)
        lb = QLabel()
        lb.setPixmap(icons.pixmap("search", 18))
        h.addWidget(lb)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Tìm trong tệp…")
        self.q.setMinimumWidth(230)
        h.addWidget(self.q, 1)
        self.n = QLabel("")
        self.n.setMinimumWidth(84)
        self.n.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.n.setStyleSheet(f"color:{theme.MUTED};")
        h.addWidget(self.n)
        for ic, tip, fn in (("up", "Kết quả trước (⇧↩)", lambda: win.step_hit(-1)), ("down", "Kết quả sau (↩)", lambda: win.step_hit(1)),
                            ("replace", "Thay thế", lambda: self.mode(self.rw.isHidden())), ("close", "Đóng (Esc)", self.close_)):
            h.addWidget(PopButton("", ic, "icon", tip, fn, size=15))
        v.addLayout(h)
        self.rw = QWidget()
        h = QHBoxLayout(self.rw)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        lb = QLabel()
        lb.setPixmap(icons.pixmap("replace", 18))
        h.addWidget(lb)
        self.r = QLineEdit()
        self.r.setPlaceholderText("Thay bằng…")
        h.addWidget(self.r, 1)
        h.addWidget(PopButton("Thay", None, "soft", on=lambda: win.replace_one()))
        h.addWidget(PopButton("Thay tất cả", None, "primary", on=lambda: win.replace_all()))
        v.addWidget(self.rw)
        h = QHBoxLayout()
        self.case, self.word = QCheckBox("Phân biệt hoa/thường"), QCheckBox("Nguyên từ")
        h.addWidget(self.case)
        h.addWidget(self.word)
        h.addStretch()
        v.addLayout(h)
        self.bar = theme.ProgressBar(height=4, text=False)
        self.bar.hide()
        v.addWidget(self.bar)
        self.tm = QTimer(self)
        self.tm.setSingleShot(True)
        self.tm.timeout.connect(win.search)
        self.q.textChanged.connect(lambda: self.tm.start(280))
        self.case.toggled.connect(lambda: win.search())
        self.word.toggled.connect(lambda: win.search())
        sh = theme.QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(28)
        sh.setOffset(0, 5)
        sh.setColor(QColor(61, 6, 22, 90))
        self.setGraphicsEffect(sh)
        self.hide()

    def mode(self, rep):
        self.rw.setVisible(rep)
        self.place()

    def place(self):
        p = self.parentWidget()
        self.q.setMinimumWidth(max(70, min(230, p.width() - 290)))
        self.r.setMinimumWidth(0)
        self.adjustSize()
        self.move(max(4, p.width() - self.width() - 26), 10)
        self.raise_()

    def open(self, rep, text=""):
        self.show()
        self.mode(rep)
        if text:
            self.q.setText(text)
        self.q.setFocus()
        self.q.selectAll()

    def close_(self):
        self.hide()
        self.win.clear_hits()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close_()
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.r.hasFocus():
                self.win.replace_one()
            else:
                self.win.step_hit(-1 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)


class Welcome(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.bs = []
        v = QVBoxLayout(self)
        v.addStretch(2)
        self.logo = QWidget()
        self.logo.setFixedHeight(128)
        self.logo.paintEvent = self._logo
        v.addWidget(self.logo)
        t = QLabel("PDF-HT")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"font-size:44px; font-weight:800; color:{theme.BUR};")
        v.addWidget(t)
        t = QLabel("Đọc, sửa, ghép và in PDF cho thầy cô.  Kéo tệp vào đây để mở.")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"font-size:15px; color:{theme.MUTED};")
        t.setWordWrap(True)
        v.addWidget(t)
        v.addSpacing(16)
        h = QHBoxLayout()
        h.addStretch()
        self.bs.append(PopButton("Mở tệp PDF", "open", "primary", on=win.open_dialog))
        h.addWidget(self.bs[-1])
        self.bs.append(PopButton("Tạo mới", "blank", "soft", on=win.new_pdf))
        h.addWidget(self.bs[-1])
        self.bs.append(PopButton("Ghép tệp", "merge", "soft", on=win.merge))
        h.addWidget(self.bs[-1])
        self.bs.append(PopButton("Word → PDF", "word2pdf", "soft", on=win.to_pdf))
        h.addWidget(self.bs[-1])
        self.bs.append(PopButton("Bảng trắng", "board", "soft", on=win.whiteboard))
        h.addWidget(self.bs[-1])
        h.addStretch()
        v.addLayout(h)
        v.addSpacing(18)
        self.recent = QListWidget()
        self.recent.setFixedSize(620, 210)
        self.recent.itemActivated.connect(lambda it: win.open_path(it.data(Qt.ItemDataRole.UserRole)))
        self.recent.itemClicked.connect(lambda it: win.open_path(it.data(Qt.ItemDataRole.UserRole)))
        self.lab = QLabel("Mở gần đây")
        self.lab.setStyleSheet(f"color:{theme.BUR}; font-weight:700;")
        self.lab.setFixedWidth(620)
        v.addWidget(self.lab, 0, Qt.AlignmentFlag.AlignHCenter)
        v.addWidget(self.recent, 0, Qt.AlignmentFlag.AlignHCenter)
        v.addStretch(3)
        self.refresh()

    def minimumSizeHint(self):
        return QSize(300, 280)

    def resizeEvent(self, e):
        """Cửa sổ hẹp hoặc thấp: bớt nút, thu danh sách, ẩn biểu tượng lớn."""
        super().resizeEvent(e)
        w, used = self.width() - 24, 0
        for b in self.bs:
            used += b.sizeHint().width() + 8
            b.setVisible(used <= w)
        k = max(240, min(620, w))
        self.recent.setFixedWidth(k)
        self.lab.setFixedWidth(k)
        self.logo.setVisible(self.height() >= 540)
        self.recent.setFixedHeight(max(90, min(210, self.height() - 330)))

    def _logo(self, e):
        p = QPainter(self.logo)
        theme.logo(p, QRectF(self.logo.width() / 2 - 58, 4, 116, 116))

    def refresh(self):
        self.recent.clear()
        fs = [f for f in self.win.recent() if os.path.exists(f)]
        for f in fs[:8]:
            it = QListWidgetItem(icons.icon("extract", 18), f"{os.path.basename(f)}     {os.path.dirname(f).replace(os.path.expanduser('~'), '~')}")
            it.setData(Qt.ItemDataRole.UserRole, f)
            self.recent.addItem(it)
        self.recent.setVisible(bool(fs))
        self.lab.setVisible(bool(fs))
