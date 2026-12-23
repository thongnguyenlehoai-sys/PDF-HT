"""Phần giao diện bổ sung: lưới trang, thanh báo khoá quyền, đọc to, kính lúp."""
import re
import subprocess
from PySide6.QtCore import Qt, QSize, QTimer, QRectF, QPointF, QProcess, QPoint, QEvent
from PySide6.QtGui import QPainter, QColor, QPen, QPainterPath, QRegion
from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QListView, QAbstractItemView, QComboBox, QSizePolicy
from . import theme, nen
from .theme import PopButton
from .panels import Thumbs
from .teach import Floating


class GridThumbs(Thumbs):
    """Trang thu nhỏ xếp thành lưới."""
    WIDE = True

    def __init__(self):
        super().__init__()
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setSpacing(6)
        self.setStyleSheet("QListWidget{border:0; background:transparent;} QListWidget::item{background:transparent;}")
        self.itemClicked.disconnect()

    def set_w(self, w):
        self.itemDelegate().W = w
        self.px = w * 2
        self.cache = {}
        self.scheduleDelayedItemsLayout()
        self.viewport().update()


class PageGrid(QFrame):
    def __init__(self, win, parent):
        super().__init__(parent)
        self.win = win
        self.setObjectName("pgrid")
        self.setStyleSheet(f"#pgrid{{background:{theme.BG};}}")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 6, 10, 6)
        v.setSpacing(4)
        h = QHBoxLayout()
        h.setSpacing(2)
        t = QLabel("Lưới trang")
        t.setStyleSheet(f"color:{theme.BUR}; font-weight:700; font-size:15px; padding:0 8px;")
        h.addWidget(t)
        self.info = QLabel("")
        self.info.setStyleSheet(f"color:{theme.MUTED};")
        self.info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        h.addWidget(self.info, 1)
        S = lambda: self.th.selected() or [win.view().cur]
        for ic, tip, fn in (("rotate", "Xoay phải", lambda: win._rot(S(), 90)), ("copy", "Nhân bản", lambda: win._dup(S())), ("extract", "Trích xuất", lambda: win._extract(S())),
                            ("replacepg", "Thay thế trang", lambda: win.replace_pages()), ("reverse", "Đảo ngược thứ tự", lambda: win.reverse_pages()), ("trash", "Xoá trang đã chọn", lambda: win._del(S()))):
            h.addWidget(PopButton("", ic, "icon", tip, fn))
        h.addSpacing(10)
        self.sl = QSlider(Qt.Orientation.Horizontal)
        self.sl.setRange(80, 320)
        self.sl.setValue(150)
        self.sl.setFixedWidth(130)
        self.sl.setToolTip("Cỡ hình trang")
        self.sl.valueChanged.connect(lambda k: self.th.set_w(k))
        h.addWidget(self.sl)
        h.addWidget(PopButton("Đóng lưới", "close", "soft", "Về trang đọc (Esc)", lambda: win.toggle_pagegrid(False)))
        v.addLayout(h)
        self.th = GridThumbs()
        self.th.set_w(150)
        self.th.reorder.connect(win.reorder)
        self.th.menu.connect(win._thumb_menu)
        self.th.itemSelectionChanged.connect(self._count)
        self.th.itemDoubleClicked.connect(lambda it: (win.toggle_pagegrid(False), win.view().goto(self.th.row(it))))
        v.addWidget(self.th, 1)
        self.hide()

    def _count(self):
        k = len(self.th.selected())
        self.info.setText(f"{k} trang đang chọn" if k else "Bấm chọn, giữ ⌘ hoặc ⇧ để chọn nhiều; kéo thả để đổi thứ tự; nháy đúp để mở trang.")

    def place(self):
        self.setGeometry(self.parentWidget().rect())
        self.sl.setVisible(self.width() >= 620)
        self.raise_()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.win.toggle_pagegrid(False)
        elif e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.th.selected():
            self.win._del(self.th.selected())


class LockBar(QFrame):
    """Thanh báo tệp bị khoá quyền."""

    def __init__(self, win):
        super().__init__()
        self.setObjectName("lk")
        self.setStyleSheet("#lk{background:#FFF1D0; border-bottom:1px solid #E9CF96;}")
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 2, 12, 2)
        ic = QLabel()
        from . import icons
        ic.setPixmap(icons.pixmap("lock", 20))
        h.addWidget(ic)
        self.t = QLabel("")
        self.t.setStyleSheet("color:#6B4A0B; font-weight:600;")
        self.t.setWordWrap(True)
        h.addWidget(self.t, 1)
        h.addWidget(PopButton("Nhập mật khẩu quyền", "unlock", "soft", on=win.unlock))
        self.hide()

    def set(self, lock):
        n = {"edit": "sửa", "copy": "sao chép", "print": "in"}
        self.t.setText("Tài liệu này có mật khẩu quyền: không cho " + ", ".join(n[k] for k in ("edit", "copy", "print") if k in lock) + ".")


class Reader(Floating):
    """Đọc to bằng giọng Việt của macOS."""

    def __init__(self, win, parent):
        super().__init__(parent, "Đọc to")
        self.win, self.q, self.k, self.view, self.on = win, [], 0, None, False
        self.lab = QLabel("Bấm nút để nghe đọc từ trang đang xem.")
        self.lab.setWordWrap(True)
        self.lab.setFixedWidth(300)
        self.v.addWidget(self.lab)
        h = QHBoxLayout()
        self.b = PopButton("Đọc", "speak", "primary", on=self.toggle)
        h.addWidget(self.b)
        h.addWidget(PopButton("", "prev", "icon", "Đoạn trước", lambda: self.step(-1)))
        h.addWidget(PopButton("", "next", "icon", "Đoạn sau", lambda: self.step(1)))
        h.addStretch()
        self.v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel("Tốc độ:"))
        self.rate = QSlider(Qt.Orientation.Horizontal)
        self.rate.setRange(110, 320)
        self.rate.setValue(180)
        h.addWidget(self.rate, 1)
        self.v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel("Giọng:"))
        self.voice = QComboBox()
        try:
            for lang, nm in (nen.voices_windows() if nen.WIN else []):
                if lang.lower().startswith(("vi", "en")):
                    self.voice.addItem(("Tiếng Việt – " if lang.lower().startswith("vi") else "Tiếng Anh – ") + nm, nm)
            for ln in ([] if nen.WIN else subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=6).stdout.split("\n")):
                m = re.match(r"(.+?)\s+(vi_VN|en_US|en_GB)\s", ln)
                if m and (m.group(2) == "vi_VN" or m.group(1).strip() in ("Samantha", "Alex", "Daniel", "Karen")):
                    nm = m.group(1).strip()
                    self.voice.addItem(("Tiếng Việt – " if m.group(2) == "vi_VN" else "Tiếng Anh – ") + nm, nm)
        except Exception:
            pass
        k = next((j for j in range(self.voice.count()) if self.voice.itemText(j).startswith("Tiếng Việt")), -1)
        if k > 0:
            t, d = self.voice.itemText(k), self.voice.itemData(k)
            self.voice.removeItem(k)
            self.voice.insertItem(0, t, d)
        self.voice.setCurrentIndex(0)
        h.addWidget(self.voice, 1)
        self.v.addLayout(h)
        self.p = QProcess(self)
        self.p.finished.connect(self._done)
        self.hide()
        self.adjustSize()

    def _collect(self, i):
        """Các đoạn chữ của trang i."""
        out = []
        for q in self.view.doc.light(i).paras:
            t = " ".join(q.text.split())
            if re.search(r"\w", t):
                out.append((i, q.rect, t))
        return out

    def toggle(self):
        self.stop() if self.on else self.start()

    def start(self):
        v = self.win.view()
        if not v:
            return
        self.view, self.on = v, True
        self.b.setText("Dừng")
        self.q, self.k = self._collect(v.cur), 0
        s = v.sel_text().strip()
        if s:                                   # có bôi đen thì chỉ đọc phần đó
            i, *_ = v.txt
            r = None
            for c in v._txt_rects():
                r = c if r is None else r | c
            self.q, self.only = [(i, r, " ".join(s.split()))], True
        else:
            self.only = False
        self._play()

    def _play(self):
        import shiboken6
        if self.view is None or not shiboken6.isValid(self.view):
            return self.stop()
        while self.k >= len(self.q):
            i = self.q[-1][0] + 1 if self.q else self.view.cur + 1
            if self.only or i >= len(self.view.doc):
                return self.stop("Đã đọc xong.")
            got = self._collect(i)
            if got:
                self.q, self.k = got, 0
            else:
                self.q, self.k = [(i, None, "")], 1
        i, r, t = self.q[self.k]
        self.view.speak = (i, r)
        if self.view.cur != i:
            self.view.goto(i)
        if r is not None:
            q = self.view.rect_V(i, r)
            if q.top() < 40 or q.bottom() > self.view.viewport().height() - 20:
                b = self.view.verticalScrollBar()
                b.setValue(int(b.value() + q.top() - 120))
        self.view.viewport().update()
        self.lab.setText(f"Trang {i + 1}: {t[:90]}{'…' if len(t) > 90 else ''}")
        if nen.WIN:
            from PySide6.QtCore import QProcessEnvironment
            env = QProcessEnvironment.systemEnvironment()
            env.insert("PDFHT_TEXT", t)
            env.insert("PDFHT_VOICE", self.voice.currentData() or "")
            env.insert("PDFHT_RATE", "%.2f" % (self.rate.value() / 180))
            self.p.setProcessEnvironment(env)
            a = nen.ps_args(nen.ps_file(nen.SPEAK_PS))
            self.p.start(a[0], a[1:])
            return
        a = (["-v", self.voice.currentData()] if self.voice.currentData() else []) + ["-r", str(self.rate.value()), "--", t]
        self.p.start("/usr/bin/say", a)

    def _done(self, *_):
        if self.on:
            self.k += 1
            self._play()

    def step(self, d):
        if not self.on:
            return
        self.on = False
        self.p.kill()
        self.p.waitForFinished(500)
        self.on = True
        self.k = max(0, self.k + d)
        self._play()

    def stop(self, msg="Đã dừng."):
        self.on = False
        if self.p.state() != QProcess.ProcessState.NotRunning:
            self.p.kill()
            self.p.waitForFinished(500)
        self.b.setText("Đọc")
        self.lab.setText(msg)
        import shiboken6
        if self.view is not None and shiboken6.isValid(self.view):
            self.view.speak = None
            self.view.viewport().update()

    def hideEvent(self, e):
        if self.on:
            self.stop()
        super().hideEvent(e)


class Loupe(QWidget):
    """Kính lúp tròn, kéo đi được; lăn chuột để đổi độ phóng."""
    R = 150

    def __init__(self, win, parent):
        super().__init__(parent)
        self.win, self.k, self._d = win, 2.2, None
        self.resize(2 * self.R + 16, 2 * self.R + 16)
        self.setMask(QRegion(self.rect(), QRegion.RegionType.Ellipse))
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.update)
        self.hide()

    def showEvent(self, e):
        self.tm.start(60)

    def hideEvent(self, e):
        self.tm.stop()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        c = QPointF(self.rect().center())
        path = QPainterPath()
        path.addEllipse(c, self.R, self.R)
        p.fillPath(path, QColor("#EBDCE0"))
        v = self.win.view()
        if v:
            p.setClipPath(path)
            o = QPointF(v.viewport().mapFromGlobal(self.mapToGlobal(self.rect().center())))
            for i, r in enumerate(v.rects):
                im = v.cache.get(i)
                if im:
                    q = r.translated(-v._off())
                    t = QRectF(c.x() + (q.x() - o.x()) * self.k, c.y() + (q.y() - o.y()) * self.k, q.width() * self.k, q.height() * self.k)
                    if t.intersects(QRectF(self.rect())):
                        p.drawImage(t, im[1])
            p.setClipping(False)
        for w, col in ((9, theme.BUR_D), (5, theme.BUR_L), (1.4, theme.GOLD)):
            p.setPen(QPen(QColor(col), w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, self.R + 1, self.R + 1)

    def mousePressEvent(self, e):
        self._d = e.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._d is not None:
            self.move(self.mapToParent((e.position() - self._d).toPoint()))
            self.update()

    def mouseReleaseEvent(self, e):
        self._d = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def wheelEvent(self, e):
        self.k = max(1.2, min(6, self.k * (1 + e.angleDelta().y() / 1200)))
        self.update()

    def mouseDoubleClickEvent(self, e):
        self.hide()
