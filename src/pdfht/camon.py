"""Lời cảm ơn thầy cô dùng bản miễn phí, kèm mã QR ủng hộ tác giả một ly cà phê (không bắt buộc).

Mã QR là ảnh assets/ung-ho.png. Chưa có ảnh thì chỉ hiện lời cảm ơn.
"""
import os
import sys
import time
from PySide6.QtCore import QRectF, QSettings, Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from . import icons, theme
from .fonts import ASSETS
from .progress import Banner
from .theme import PopButton

QR = os.path.join(ASSETS, "ung-ho.png")
LAN_DAU, CACH = 3, 30 * 86400                      # tự hiện từ lần mở thứ 3, sau đó nhiều nhất 30 ngày một lần
LOI = ("<p style='font-size:15px'><b>Cảm ơn thầy cô đã sử dụng phiên bản miễn phí của PDF-HT!</b></p>"
       "<p>Nếu thấy phần mềm có ích, thầy cô có thể ủng hộ tác giả một ly cà phê để tiếp thêm động lực.</p>"
       "<p>Không cũng không sao ạ. Mọi tính năng vẫn dùng được như thường.</p>")


class Ly(QWidget):
    """Ly cà phê nhỏ bên trái lời cảm ơn."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(104, 104)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme.QColor(theme.GOLD_L))
        p.drawEllipse(QRectF(2, 2, 100, 100))
        p.drawPixmap(QRectF(22, 20, 60, 60), icons.pixmap("cafe", 60, theme.BUR, "#B67A12", 2.0, 1.5), QRectF(0, 0, 120, 120))


class CamOn(QDialog):
    def __init__(self, win, tu=False):
        super().__init__(win)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Cảm ơn thầy cô")
        self.setMinimumWidth(500)
        self.s = QSettings("PDF-HT", "PDF-HT")
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 16, 16, 14)
        v.setSpacing(12)
        v.addWidget(Banner("Cảm ơn thầy cô"))
        h = QHBoxLayout()
        h.setSpacing(16)
        h.addWidget(Ly(), 0, Qt.AlignmentFlag.AlignTop)
        t = QLabel(LOI)
        t.setWordWrap(True)
        h.addWidget(t, 1)
        v.addLayout(h)
        m = QPixmap(QR)
        if not m.isNull():
            q = QLabel()
            r = self.devicePixelRatioF()
            m = m.scaled(int(260 * r), int(340 * r), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            m.setDevicePixelRatio(r)
            q.setPixmap(m)
            q.setStyleSheet(f"background:#fff; border:1px solid {theme.LINE}; border-radius:14px; padding:10px;")
            v.addWidget(q, 0, Qt.AlignmentFlag.AlignHCenter)
            g = QLabel("Quét bằng MoMo hoặc ứng dụng ngân hàng trên điện thoại.")
            g.setStyleSheet(f"color:{theme.MUTED};")
            v.addWidget(g, 0, Qt.AlignmentFlag.AlignHCenter)
        h = QHBoxLayout()
        if tu:
            k = QCheckBox("Không tự hiện lại")
            k.toggled.connect(lambda b: self.s.setValue("cam_on_thoi", b))
            h.addWidget(k)
        h.addStretch()
        h.addWidget(PopButton("Đóng", "check", "primary", on=self.close))
        v.addLayout(h)


def mo(win, tu=False):
    """Mở lời cảm ơn, không khoá cửa sổ làm việc."""
    d = CamOn(win, tu)
    if tu:
        d.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    d.show()
    return d


def den_luc(s, nay=None):
    """Đếm một lần mở ứng dụng; True nếu lần này nên tự hiện lời cảm ơn."""
    n = int(s.value("cam_on_lan_mo", 0) or 0) + 1
    s.setValue("cam_on_lan_mo", n)
    return n >= LAN_DAU and not s.value("cam_on_thoi", False, type=bool) and (nay or time.time()) - float(s.value("cam_on_luc", 0) or 0) >= CACH


def tu_dong(app, cua_so):
    """Gọi lúc mở ứng dụng. Đang trình chiếu hoặc đang có hộp thoại thì thôi, để lần mở sau."""
    s = QSettings("PDF-HT", "PDF-HT")
    if not getattr(sys, "frozen", False) or not den_luc(s):
        return

    def hien():
        w = cua_so()
        if w is None or w.isFullScreen() or w.isMinimized() or app.activeModalWidget() or app.activePopupWidget():
            return
        s.setValue("cam_on_luc", time.time())
        mo(w, True)
    QTimer.singleShot(5000, hien)
