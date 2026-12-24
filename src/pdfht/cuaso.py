"""Nhiều cửa sổ: mở theo thẻ hoặc mỗi tệp một cửa sổ, tách thẻ ra, gộp lại."""
from PySide6.QtCore import Qt, QEvent, QRect, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCursor, QKeySequence
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox
from shiboken6 import isValid

MO = []              # các cửa sổ đang mở, cửa sổ vừa dùng đứng cuối
_GIU = []            # cửa sổ vừa đóng, giữ tới khi Qt dọn xong (Python không được huỷ sớm hơn)


def truoc():
    """Cửa sổ vừa dùng gần nhất."""
    return MO[-1] if MO else None


def dong_het():
    """Đóng mọi cửa sổ (hỏi lưu từng tệp). False nếu người dùng bấm Huỷ."""
    return all(w.close() for w in list(MO)[::-1])


class CuaSo:
    KIEU = {"the": "Mở chung một cửa sổ, theo thẻ", "rieng": "Mỗi tệp một cửa sổ riêng"}

    # ------------------------------------------------------------------ danh sách cửa sổ
    def _vao(self):
        if self not in MO:
            MO.append(self)

    def _ra(self):
        if self in MO:
            MO.remove(self)
            _GIU[:] = [w for w in _GIU if isValid(w)] + [self]
            if MO:                                # còn cửa sổ khác thì dọn hẳn cửa sổ này
                self.asc.stop()
                self.hide()
                self.deleteLater()

    def changeEvent(self, e):
        if e.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and self in MO:
            MO.remove(self)
            MO.append(self)
        super().changeEvent(e)

    def len_truoc(self):
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def moi_the(self):
        """Mọi tệp đang mở, thẻ của cửa sổ này đứng trước."""
        return list(self.views) + [v for w in MO if w is not self for v in w.views]

    # ------------------------------------------------------------------ mở cửa sổ mới
    @property
    def rieng(self):
        return self.o.s.value("mo_tep", "the") == "rieng"

    def cua_so_moi(self, pos=None, to=True):
        """Mở thêm một cửa sổ, lệch xuống một chút so với cửa sổ vừa dùng (hoặc ngay chỗ thả chuột)."""
        g = truoc() or self
        w = type(self)()
        phong = to and pos is None and g.isMaximized()
        r = QRect(g.normalGeometry() if g.isMaximized() or g.isFullScreen() or g.isMinimized() else g.geometry())
        if not r.isValid():
            r = QRect(0, 0, 1100, 800)
        if pos is None:
            r.translate(32, 32)
        else:
            r.moveTopLeft(pos)
            r.translate(-150, -20)
        sc = (QApplication.screenAt(pos if pos is not None else g.frameGeometry().center()) or g.screen()).availableGeometry()
        tren = 0 if w.native_top else 34          # chừa thanh tên cửa sổ của Windows
        r.setSize(r.size().boundedTo(sc.size()).expandedTo(w.minimumSize()))
        if pos is None and (r.right() > sc.right() or r.bottom() > sc.bottom()):
            lui = 32 * (len(MO) % 5)               # hết chỗ: xếp bậc thang lại từ góc trên
            r.moveTopLeft(sc.topLeft())
            r.translate(min(lui, max(0, sc.width() - r.width())), min(lui, max(0, sc.height() - r.height())))
        r.moveLeft(max(sc.left(), min(r.left(), sc.right() + 1 - min(r.width(), sc.width()))))
        r.moveTop(max(sc.top() + tren, min(r.top(), sc.bottom() - 200)))
        r.setBottom(min(r.bottom(), max(sc.bottom(), r.top() + w.minimumHeight())))
        w.setWindowState(Qt.WindowState.WindowNoState)
        w.setGeometry(r)
        w.showMaximized() if phong else w.show()
        w.len_truoc()
        return w

    def dich(self):
        """Cửa sổ sẽ nhận tệp sắp mở, theo lựa chọn của người dùng."""
        if self.rieng and self.views:
            return next((w for w in MO[::-1] if not w.views), None) or self.cua_so_moi()
        return self

    # ------------------------------------------------------------------ tách, gộp
    def _chuyen(self, k, w):
        """Đưa thẻ k sang cửa sổ w; giữ nguyên thay đổi chưa lưu, hoàn tác, trang đang xem, độ phóng."""
        v = self.views[k]
        v.commit_editor()
        doc, cur = v.doc, v.cur
        st = v.fit, v.two, v.z
        r = v.rects[cur] if cur < len(v.rects) else None
        dy = (v.verticalScrollBar().value() - r.y()) / max(1, r.height()) if r is not None else 0
        self._go_the(k)
        doc.stateChanged.disconnect()
        doc.pagesChanged.disconnect()
        n = w.add_doc(doc)
        n.fit, n.two, n.z = st

        def ve_cho():
            n.relayout()
            if cur < len(n.rects):
                q = n.rects[cur]
                n.verticalScrollBar().setValue(int(q.y() + dy * q.height()))
                n._set_cur(cur)
                w.side.thumbs.set_cur(cur)
        ve_cho()
        QTimer.singleShot(0, n, ve_cho)            # làm lại khi cửa sổ mới đã có kích thước thật
        w._sync()
        if not self.views and len(MO) > 1:
            self.close()
        return n

    def tach(self, k=None, pos=None):
        """Tách một thẻ ra cửa sổ riêng."""
        k = self.tabs.currentIndex() if k is None else k
        if not self.views:
            return self.say("Thầy hãy mở một tệp PDF trước.")
        if len(self.views) < 2:
            return self.say("Cửa sổ này chỉ có một tệp nên đã là cửa sổ riêng.")
        t = self.views[k].doc.title
        w = self.cua_so_moi(pos, to=False)
        self._chuyen(k, w)
        w.say(f"Đã tách {t} ra cửa sổ riêng.")
        return w

    def gop(self):
        """Gộp mọi cửa sổ thành các thẻ của cửa sổ này."""
        ds = [w for w in MO if w is not self]
        if not ds:
            return self.say("Chỉ đang có một cửa sổ.")
        giu = self.view()
        n = 0
        for w in ds:
            if not w.views:
                w.close()
            while w.views:
                w._chuyen(0, self)
                n += 1
        if giu in self.views:
            self.tabs.setCurrentIndex(self.views.index(giu))
        self.len_truoc()
        self.say(f"Đã gộp thêm {n} tệp vào cửa sổ này." if n else "")

    def dong_the(self, k):
        """Bấm × trên thẻ: thẻ cuối cùng thì đóng luôn cửa sổ, nếu còn cửa sổ khác."""
        if self.close_tab(k) and not self.views and len(MO) > 1:
            self.close()

    # ---- kéo thẻ bằng chuột
    def _tren(self, pos):
        """Cửa sổ PDF-HT khác có phần đầu (thanh công cụ, dãy thẻ) nằm dưới con trỏ."""
        w = next((w for w in MO[::-1] if not w.isMinimized() and w.frameGeometry().contains(pos)), None)
        if w and w is not self and w.mapFromGlobal(pos).y() < w.split.mapTo(w, w.split.rect().topLeft()).y():
            return w

    def _goi_y_keo(self, pos):
        if self._tren(pos):
            return "Thả ra để gộp vào cửa sổ này"
        return "Thả ra để tách thành cửa sổ riêng" if len(self.views) > 1 else "Kéo lên đầu cửa sổ PDF-HT khác để gộp"

    def _tha_the(self, k, pos):
        w = self._tren(pos)
        if w:
            self._chuyen(k, w)
            w.len_truoc()
        elif len(self.views) > 1:
            self.tach(k, pos)

    # ------------------------------------------------------------------ lựa chọn
    def dat_kieu(self, m):
        """Chọn mở theo thẻ hay mỗi tệp một cửa sổ; hỏi có áp dụng luôn cho các tệp đang mở không."""
        doi = m != self.o.s.value("mo_tep", "the")
        self.o.s.setValue("mo_tep", m)
        for w in MO:
            w.a_kieu[m].setChecked(True)
            w._sync()
        hoi = lambda t: QMessageBox.question(self, "PDF-HT", t) == QMessageBox.StandardButton.Yes
        if m == "rieng":
            self.say("Từ giờ mỗi tệp mở ở một cửa sổ riêng.")
            n = sum(len(w.views) for w in MO)
            if doi and any(len(w.views) > 1 for w in MO) and hoi(f"Từ giờ mỗi tệp sẽ mở ở một cửa sổ riêng.\n\nThầy có muốn tách luôn {n} tệp đang mở không?"):
                for w in list(MO):
                    while len(w.views) > 1:
                        w.tach(len(w.views) - 1)
                self.len_truoc()
        else:
            self.say("Từ giờ các tệp mở chung một cửa sổ, theo thẻ.")
            if doi and len(MO) > 1 and hoi(f"Từ giờ các tệp sẽ mở chung một cửa sổ, theo thẻ.\n\nThầy có muốn gộp luôn {len(MO)} cửa sổ đang mở không?"):
                self.gop()

    def _lenh_cua_so(self):
        """Các lệnh dùng chung cho menu trên cùng, nút Cửa sổ và menu chuột phải trên thẻ."""
        def a(t, f, phim=None):
            x = QAction(t, self)
            x.setMenuRole(QAction.MenuRole.NoRole)
            if phim:
                x.setShortcut(QKeySequence(phim))
            x.triggered.connect(lambda *_: f())
            self.addAction(x)
            return x
        self.a_moi = a("Cửa sổ mới", self.cua_so_moi, "Ctrl+Shift+N")
        self.a_tach = a("Tách thẻ này ra cửa sổ riêng", self.tach, "Ctrl+Shift+T")
        self.a_gop = a("Gộp các cửa sổ thành thẻ", self.gop, "Ctrl+Shift+G")
        self.a_kieu = {}
        g = QActionGroup(self)
        for m, t in self.KIEU.items():
            x = self.a_kieu[m] = a(t, lambda m=m: self.dat_kieu(m))
            x.setCheckable(True)
            g.addAction(x)
        self.a_kieu["rieng" if self.rieng else "the"].setChecked(True)

    def menu_cua_so(self, m):
        m.addAction(self.a_moi)
        m.addAction(self.a_tach)
        m.addAction(self.a_gop)
        m.addSection("Khi mở tệp") if m.parent() is not self.menuBar() else m.addSeparator()
        for x in self.a_kieu.values():
            m.addAction(x)
        return m

    def _menu_the(self, k, pos):
        """Chuột phải trên thẻ."""
        self.tabs.setCurrentIndex(k)
        m = self.menu_cua_so(QMenu(self))
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        m.addSeparator()
        m.addAction("Đóng thẻ", lambda: self.dong_the(k))
        m.popup(pos)
        return m

    def _hien_the(self):
        """Dãy thẻ: chế độ cửa sổ riêng mà chỉ có một tệp thì cất đi, miễn là tên tệp còn thấy ở chỗ khác."""
        mot = self.rieng and len(self.views) == 1 and (not self.native_top or self.header.cho_ten())
        self.tabs.setVisible(bool(self.views) and not self.full and not mot)
