"""Chụp vùng: màn hình mờ đi, kéo chọn chỗ cần lấy, ảnh vào thẳng bộ nhớ tạm và có thông báo.

Windows: chụp được mọi chỗ trên màn hình. macOS: trong cửa sổ PDF-HT (chụp ngoài ứng dụng thì hệ điều hành đòi cấp quyền riêng).
Vùng nằm gọn trên trang PDF được vẽ lại từ tệp nên nét hơn hẳn ảnh chụp màn hình."""
import datetime
import math
import os
import pymupdf as fitz
from PySide6.QtCore import Qt, QRect, QRectF, QPoint, QPointF, QTimer, QStandardPaths
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QImage, QPixmap, QGuiApplication, QCursor
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QFileDialog, QApplication, QToolTip
from . import theme, nen
from .theme import PopButton


def nen_tron(w, mau, R):
    """Nền bo góc tự vẽ: cửa sổ nổi riêng có nền trong suốt thì QSS không vẽ nền."""
    p = QPainter(w)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(theme.BUR), 2))
    p.setBrush(QColor(mau))
    p.drawRoundedRect(QRectF(w.rect()).adjusted(1, 1, -1, -1), R, R)
    p.end()


# ------------------------------------------------------------------ thông báo nổi
class Bao(QFrame):
    """Thẻ thông báo nổi. Có win: nằm trong cửa sổ đó; không có: nổi trên mọi cửa sổ ở góc màn hình."""
    hien = None

    def __init__(self, win, tieu_de, cau="", anh=None, nut=(), ms=5000, lon=False):
        super().__init__(win)
        if Bao.hien is not None:
            Bao.hien.dong()
        Bao.hien = self
        if win is None:
            self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 12, 10, 12)
        h.setSpacing(12)
        if anh is not None:
            a = QLabel()
            px = QPixmap.fromImage(anh.scaled(224, 144, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            px.setDevicePixelRatio(2)
            a.setPixmap(px)
            a.setStyleSheet(f"border:1px solid {theme.LINE}; padding:2px; background:#fff;")
            h.addWidget(a)
        v = QVBoxLayout()
        v.setSpacing(3)
        t = QLabel(tieu_de)
        t.setStyleSheet(f"font-size:{24 if lon else 15}px; font-weight:700; color:{theme.BUR};")
        v.addWidget(t)
        if cau:
            c = QLabel(nen.keys(cau))
            c.setStyleSheet("font-size:13px;")
            v.addWidget(c)
        if nut:
            b = QHBoxLayout()
            for ten, ic, f in nut:
                b.addWidget(PopButton(ten, ic, "soft", on=lambda f=f: (self.dong(), f())))
            b.addStretch()
            v.addLayout(b)
        h.addLayout(v)
        h.addWidget(PopButton("", "close", "icon", "Đóng", self.dong, size=14), 0, Qt.AlignmentFlag.AlignTop)
        self.adjustSize()
        if win is not None:
            self.move(max(8, (win.width() - self.width()) // 2), max(8, win.height() - self.height() - 64))
        else:
            s = (QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()).availableGeometry()
            self.move(s.center().x() - self.width() // 2, s.top() + 40)
        self.show()
        self.raise_()
        if ms:
            QTimer.singleShot(ms, self, self._het)

    def paintEvent(self, e):
        nen_tron(self, "#fff", 16)

    def _het(self):
        if self.underMouse():                       # đang rê chuột lên thì chờ thêm
            QTimer.singleShot(1200, self, self._het)
        else:
            self.dong()

    def dong(self):
        if Bao.hien is self:
            Bao.hien = None
        self.hide()
        self.deleteLater()


# ------------------------------------------------------------------ lớp phủ kéo chọn
class Phu(QWidget):
    def __init__(self, chup, anh, khung, me=None):
        super().__init__(me)
        self.c, self.anh, self.a, self.b = chup, anh, None, None
        if me is None:
            self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setGeometry(khung)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.show()
        self.raise_()

    def vung(self):
        return QRectF(self.a, self.b).normalized() & QRectF(self.rect()) if self.a is not None else QRectF()

    def paintEvent(self, e):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.anh)
        r = self.vung()
        p.fillRect(self.rect(), QColor(30, 6, 14, 105))
        if not r.isEmpty():
            k = self.anh.width() / self.width()
            p.drawPixmap(r, self.anh, QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k))
            p.setPen(QPen(QColor("#fff"), 3))
            p.drawRect(r)
            p.setPen(QPen(QColor(theme.BUR), 1.6))
            p.drawRect(r)
        else:
            self._nhan(p, nen.keys("Kéo chuột quanh chỗ cần chụp   •   Esc để thôi"), QPointF(self.width() / 2, 70), 15)

    def _nhan(self, p, t, giua, co):
        f = QFont(self.font())
        f.setPixelSize(co)
        f.setBold(True)
        p.setFont(f)
        r = QRectF(p.fontMetrics().boundingRect(t)).adjusted(-16, -9, 16, 9)
        r.moveCenter(giua)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(theme.GOLD), 1.4))
        p.setBrush(QColor(theme.BUR_D))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor("#fff"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, t)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.a = self.b = e.position()
            self.update()
        else:
            self.c.thoi()

    def mouseMoveEvent(self, e):
        if self.a is not None:
            self.b = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self.a is None:
            return
        self.b = e.position()
        r = self.vung()
        if r.width() < 6 or r.height() < 6:         # bấm nhầm: chờ kéo lại
            self.a = None
            self.update()
        else:
            self.c.xong(self, r)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.c.thoi()


class Chup:
    """Một lượt chụp."""
    dang = None

    def __init__(self, win, ca_man_hinh=nen.WIN):
        Chup.dang = self
        self.win, self.phu = win, []
        QToolTip.hideText()
        if ca_man_hinh:
            anh = [(s, s.grabWindow(0)) for s in QGuiApplication.screens()]
            self.phu = [Phu(self, a, s.geometry()) for s, a in anh if not a.isNull()]
        if not self.phu:
            self.phu = [Phu(self, win.grab(), win.rect(), win)]
        o = next((x for x in self.phu if x.isWindow() and x.geometry().contains(QCursor.pos())), self.phu[0])
        o.activateWindow()
        o.setFocus()

    def thoi(self):
        Chup.dang = None
        for x in self.phu:
            x.hide()
            x.deleteLater()
        self.phu = []
        self.win.activateWindow()
        v = self.win.view()
        (v or self.win).setFocus()

    def xong(self, o, r):
        win = self.win
        goc = o.mapToGlobal(QPoint(0, 0))
        k = o.anh.width() / o.width()
        man = o.anh.copy(QRect(round(r.x() * k), round(r.y() * k), max(1, round(r.width() * k)), max(1, round(r.height() * k)))).toImage()
        v = win.view()
        q = None
        if v:
            q = QRectF(r)
            q.translate(QPointF(goc) - QPointF(v.viewport().mapToGlobal(QPoint(0, 0))))
        self.thoi()
        net = None
        if v and not (q & QRectF(v.viewport().rect())).isEmpty() and trong(v, q, win):
            if not v.doc.allow("copy"):
                Bao(win, "Không chụp được", v.doc.why("copy"))
                return
            net = ve_net(v, q)
        img = net or man
        if not net:
            img.setDevicePixelRatio(1)
            img.setDotsPerMeterX(round(96 * k / .0254))
            img.setDotsPerMeterY(round(96 * k / .0254))
        QGuiApplication.clipboard().setImage(img)
        win.say(f"✓ Đã chụp {img.width()} × {img.height()} điểm ảnh. Sang Word hay Zalo bấm ⌘V để dán.")
        Bao(win, "✓ Đã chụp vào bộ nhớ tạm", "Sang Word, PowerPoint, Zalo bấm ⌘V để dán.", img,
            (("Chụp tiếp", "camera", lambda: chup(win)), ("Lưu ảnh…", "save", lambda: luu(win, img))))


def trong(v, q, win):
    """Chỗ chọn nằm gọn trong vùng xem trang và không bị gì che (máy tính, đồng hồ, cửa sổ khác)?"""
    vp = v.viewport()
    if not vp.rect().adjusted(-1, -1, 1, 1).contains(q.toAlignedRect()) or not v.rects:
        return False
    g = QRect(vp.mapToGlobal(q.topLeft().toPoint()), q.toAlignedRect().size())
    che = [w for w in list(v.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)) + list(vp.children())
           + list(win.stack.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)) if isinstance(w, QWidget) and w not in (v, vp)]
    che += [w for w in QApplication.topLevelWidgets() if w is not win and not isinstance(w, Phu)]
    for w in che:
        if w.isVisible() and QRect(w.mapToGlobal(QPoint(0, 0)), w.size()).intersects(g):
            return False
    return any(r.translated(-v._off()).intersects(q) for r in v.rects)


def ve_net(v, q):
    """Vẽ lại vùng q (toạ độ khung nhìn) từ tệp, tối thiểu 300 điểm/inch, qua được nhiều trang."""
    k = max(v.viewport().devicePixelRatioF(), 300 / 72 / v.z)
    k = min(k, math.sqrt(24e6 / max(1, q.width() * q.height())))
    s = v.z * k
    img = QImage(max(1, round(q.width() * k)), max(1, round(q.height() * k)), QImage.Format.Format_RGB32)
    img.fill(QColor("#fff"))
    p = QPainter(img)
    for i in v._visible():
        R = v.rects[i].translated(-v._off())
        g = R & q
        if g.isEmpty():
            continue
        c = fitz.Rect((g.left() - R.left()) / v.z, (g.top() - R.top()) / v.z, (g.right() - R.left()) / v.z, (g.bottom() - R.top()) / v.z)
        pm = v.doc.d[i].get_pixmap(matrix=fitz.Matrix(s, s), clip=c, alpha=False, annots=not v.o.hide)
        m = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888)
        p.drawImage(QPointF(round(pm.x + (R.left() - q.left()) * k), round(pm.y + (R.top() - q.top()) * k)), m)
    p.end()
    d = round(s * 72 / .0254)                       # dán sang Word ra đúng cỡ thật trên trang giấy
    img.setDotsPerMeterX(d)
    img.setDotsPerMeterY(d)
    return img


def luu(win, img):
    d = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation) or os.path.expanduser("~")
    f, _ = QFileDialog.getSaveFileName(win, "Lưu ảnh", os.path.join(d, f"Ảnh chụp {datetime.datetime.now():%Y-%m-%d %H.%M.%S}.png"), "Ảnh PNG (*.png);;Ảnh JPG (*.jpg)")
    if f:
        if not os.path.splitext(f)[1]:
            f += ".png"
        win.say("✓ Đã lưu ảnh: " + os.path.basename(f) if img.save(f) else "Không lưu được ảnh vào chỗ này.")


def chup(win):
    if Chup.dang is None:
        if win.view():
            win.view().commit_editor()
        if Bao.hien is not None:
            Bao.hien.dong()
        QTimer.singleShot(180, win, lambda: Chup.dang is None and Chup(win))       # chờ nút bấm, lời chú tắt hẳn khỏi màn hình
