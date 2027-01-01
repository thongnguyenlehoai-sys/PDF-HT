"""Đồng hồ đếm ngược dùng chung cho cả ứng dụng: chọn giờ, phút, giây; đóng bảng hay thu nhỏ cửa sổ vẫn chạy."""
import array
import math
import os
import subprocess
import time
import wave
from PySide6.QtCore import Qt, QObject, QTimer, QSettings, Signal, QPoint
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QLabel, QSpinBox, QCheckBox, QRadioButton, QWidget
from . import theme, nen, teach
from .theme import PopButton
from .chup import Bao, nen_tron


def doc_gio(s):
    s = math.ceil(s)
    h, m, g = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{g:02d}" if h else f"{m:02d}:{g:02d}"


def chuong():
    """Ba tiếng chuông."""
    try:
        f = os.path.join(nen.cache_dir(), "chuong.wav")
        if not os.path.exists(f):
            R = 22050
            a = array.array("h", (int(9000 * math.exp(-5 * (k / R % .8)) * sum(math.sin(2 * math.pi * q * (k / R % .8)) for q in (880, 1320, 1760)))
                                  for k in range(int(R * 2.4))))
            with wave.open(f + ".tam", "wb") as w:
                w.setparams((1, 2, R, 0, "NONE", ""))
                w.writeframes(a.tobytes())
            os.replace(f + ".tam", f)
        if nen.WIN:
            import winsound
            winsound.PlaySound(f, winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:
            subprocess.Popen(["afplay", f])
    except Exception:
        QApplication.beep()


class DongHo(QObject):
    """Bộ đếm. Tính theo giờ thật nên không trôi khi máy bận."""
    doi = Signal()
    het = Signal()
    _mot = None

    @staticmethod
    def chung():
        if DongHo._mot is None:
            DongHo._mot = DongHo(QApplication.instance())
        return DongHo._mot

    def __init__(self, cha=None):
        super().__init__(cha)
        self.goc = self.total = self.left = 15 * 60      # goc: thời gian đã chọn; total: kể cả phần bấm thêm
        self.run = False
        self.end = 0
        self.bang = None
        self.t = QTimer(self)
        self.t.setTimerType(Qt.TimerType.PreciseTimer)
        self.t.timeout.connect(self._tich)

    def dat(self, s):
        self.goc = self.total = self.left = max(0, s)
        self._chay(False)

    def _chay(self, on):
        self.run = on
        if on:
            self.end = time.time() + self.left
            self.t.start(200)
        else:
            self.t.stop()
        if nen.MAC:
            from . import macos
            macos.giu_thuc(on)
        self.doi.emit()

    def bat(self):
        if self.left <= 0:
            self.left = self.total = self.goc
        if self.left > 0 and not self.run:
            self._chay(True)

    def dung(self):
        if self.run:
            self.left = max(0, self.end - time.time())
            self._chay(False)

    def lai(self):
        self.dat(self.goc)

    def them(self, s):
        """Thêm giờ giữa chừng."""
        if self.run:
            self.end += s
            self.left = self.end - time.time()
        else:
            self.left += s
        self.total = max(self.total + s, self.left)
        self.doi.emit()

    @property
    def do_dang(self):
        return self.run or 0 < self.left < self.total

    def _tich(self):
        self.left = max(0, self.end - time.time())
        if self.left <= 0:
            self._chay(False)
            self.het.emit()
        else:
            self.doi.emit()


class Bang(teach.Floating):
    """Bảng đồng hồ. Nằm trong cửa sổ PDF-HT, hoặc thu gọn và nổi trên mọi cửa sổ."""

    def __init__(self, cha):
        super().__init__(cha, "Đồng hồ đếm ngược")
        self.d = DongHo.chung()
        self.s = QSettings("PDF-HT", "PDF-HT")
        self.noi = False
        self.lab = QLabel()
        self.lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.v.addWidget(self.lab)
        self.bar = theme.ProgressBar(height=12, text=False)
        self.v.addWidget(self.bar)
        # phần chọn giờ — ẩn khi thu gọn
        self.chon = QWidget()
        c = QVBoxLayout(self.chon)
        c.setContentsMargins(0, 2, 0, 0)
        c.setSpacing(6)
        h = QHBoxLayout()
        g0 = max(1, min(86399, self.s.value("dong_ho_giay", 900, type=int)))
        self.o = []
        for ten, mx, gt in (("giờ", 23, g0 // 3600), ("phút", 59, g0 // 60 % 60), ("giây", 59, g0 % 60)):
            x = QSpinBox()
            x.setRange(0, mx)
            x.setWrapping(True)
            x.setValue(gt)
            x.setSuffix(" " + ten)
            x.setMinimumWidth(96)
            x.valueChanged.connect(self._sua)
            h.addWidget(x)
            self.o.append(x)
        c.addLayout(h)
        h = QHBoxLayout()
        h.setSpacing(2)
        self.nhanh = []
        for m in (1, 5, 10, 15, 45, 60, 90):
            b = PopButton(f"{m}'", None, "icon", f"{m} phút", on=lambda m=m: self.dat(m * 60, True))
            h.addWidget(b)
            self.nhanh.append(b)
        c.addLayout(h)
        self.r_tay, self.r_tu = QRadioButton("Thủ công: bấm Bắt đầu mới chạy"), QRadioButton("Tự động: chọn thời gian xong là chạy")
        tu = self.s.value("dong_ho_tu_dong", False, type=bool)
        (self.r_tu if tu else self.r_tay).setChecked(True)
        self.r_tu.toggled.connect(lambda on: (self.s.setValue("dong_ho_tu_dong", on), self.cho.stop()))
        self.k_chuong = QCheckBox("Đổ chuông khi hết giờ")
        self.k_chuong.setChecked(self.s.value("dong_ho_chuong", True, type=bool))
        self.k_chuong.toggled.connect(lambda on: self.s.setValue("dong_ho_chuong", on))
        for w in (self.r_tay, self.r_tu, self.k_chuong):
            c.addWidget(w)
        self.v.addWidget(self.chon)
        h = QHBoxLayout()
        self.b = PopButton("Bắt đầu", "present", "primary", on=self.bam)
        h.addWidget(self.b, 1)
        self.b_them = PopButton("+1 phút", None, "soft", "Thêm một phút", on=lambda: self.d.them(60))
        h.addWidget(self.b_them)
        self.b_lai = PopButton("Đặt lại", "undo", "soft", on=self.d.lai)
        h.addWidget(self.b_lai)
        self.v.addLayout(h)
        self.b_noi = PopButton("Thu gọn, nổi trên mọi cửa sổ", "cuaso", "soft", "Vẫn thấy đồng hồ khi chuyển sang Word, PowerPoint…", on=lambda: self.dat_noi(not self.noi))
        self.v.addWidget(self.b_noi)
        self.cho = QTimer(self)                     # tự động: gõ xong một lát mới chạy
        self.cho.setSingleShot(True)
        self.cho.timeout.connect(lambda: self.r_tu.isChecked() and self.d.bat())
        self.d.doi.connect(self.ve)
        if not self.d.do_dang:
            self.d.dat(g0)
        self.ve()
        self.adjustSize()

    def giay(self):
        g, p, s = (x.value() for x in self.o)
        return g * 3600 + p * 60 + s

    def dat(self, s, chay=False):
        for x, n in zip(self.o, (s // 3600, s // 60 % 60, s % 60)):
            x.blockSignals(True)
            x.setValue(n)
            x.blockSignals(False)
        self._sua()
        if chay and self.r_tu.isChecked():
            self.cho.stop()
            self.d.bat()

    def _sua(self, *_):
        s = self.giay()
        self.d.dat(s)
        if s:
            self.s.setValue("dong_ho_giay", s)
        if self.r_tu.isChecked() and s:
            self.cho.start(1500)
        else:
            self.cho.stop()

    def bam(self):
        self.cho.stop()
        self.d.dung() if self.d.run else self.d.bat()

    def ve(self):
        d = self.d
        co = 40 if self.noi else 52
        if d.left <= 0 < d.total:
            t = f"<span style='font-size:{co - 14}px; font-weight:800; color:#E11D48'>Hết giờ!</span>"
        else:
            t = f"<span style='font-size:{co}px; font-weight:800; color:{theme.BUR if d.left > 60 or not d.do_dang else '#E11D48'}'>{doc_gio(d.left)}</span>"
        if t != self.lab.text():
            self.lab.setText(t)
        self.bar.set(1 - d.left / max(1, d.total))
        n = "Tạm dừng" if d.run else ("Tiếp tục" if d.do_dang else "Bắt đầu")
        if n != self.b.text():
            self.b.setText(n)
            self.b.updateGeometry()
            self.b.update()
        self.b.setEnabled(d.total > 0)
        for w in self.o + self.nhanh:               # đang đếm thì khoá, kẻo lăn chuột nhầm là mất giờ
            w.setEnabled(not d.run)

    def dat_noi(self, on):
        """Chuyển qua lại giữa bảng trong cửa sổ và đồng hồ nhỏ nổi trên mọi cửa sổ."""
        goc = self.mapToGlobal(QPoint(0, 0))
        self.noi = on
        self.chon.setVisible(not on)
        self.b_lai.setVisible(not on)
        self.b_noi.setText("Đưa về PDF-HT" if on else "Thu gọn, nổi trên mọi cửa sổ")
        self.graphicsEffect().setEnabled(not on)
        if on:
            self.win = self.window()
            self.setParent(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
            self.ve()
            self.adjustSize()
            self.resize(self.minimumSizeHint())
            s = (QGuiApplication.screenAt(goc) or QGuiApplication.primaryScreen()).availableGeometry()
            self.move(s.right() - self.width() - 24, s.top() + 24)
            self.show()
        else:
            from . import cuaso
            w = cuaso.truoc()
            self.hide()
            if w:
                vao(w)
                w.activateWindow()
        self.d.doi.emit()

    def paintEvent(self, e):
        if self.noi:
            nen_tron(self, theme.PANEL, 17)
        else:
            super().paintEvent(e)

    def hideEvent(self, e):
        super().hideEvent(e)
        self._d = None
        QTimer.singleShot(0, self.d, self.d.doi.emit)

    def mouseMoveEvent(self, e):
        if self.noi and self._d is not None:
            self.move((e.globalPosition() - self._d).toPoint())
        elif not self.noi:
            super().mouseMoveEvent(e)


def bang():
    return DongHo.chung().bang


def vao(win):
    """Hiện bảng đồng hồ trong cửa sổ win."""
    d = DongHo.chung()
    b = d.bang
    if b is None:
        b = d.bang = Bang(win.stack)
        d.het.connect(_het)
    elif b.noi:
        b.show()
        b.raise_()
        return
    elif b.parentWidget() is not win.stack:
        b.setParent(win.stack, Qt.WindowType.Widget)
        b.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
    b.adjustSize()
    b.move(max(0, min(80, win.stack.width() - b.width() - 8)), max(0, min(24, win.stack.height() - b.height() - 8)))
    b.show()
    b.raise_()
    d.doi.emit()


def bat_tat(win):
    b = bang()
    if b is not None and b.isVisible() and (b.noi or b.parentWidget() is win.stack):
        b.hide()
    else:
        vao(win)


def roi(win):
    """Cửa sổ sắp đóng: gỡ bảng ra để khỏi bị xoá theo."""
    b = bang()
    if b is not None and not b.noi and b.parentWidget() is win.stack:
        b.hide()
        b.setParent(None)


def _het():
    d = DongHo.chung()
    if d.bang.k_chuong.isChecked():
        chuong()
    Bao(None, "⏰ Hết giờ!", f"Đã đếm đủ {doc_chu(d.total)}.", nut=(("Đếm lại", "undo", d.bat), ("Xong", "check", d.lai)), ms=0, lon=True)


def doc_chu(s):
    s = round(s)
    return " ".join(f"{n} {t}" for n, t in ((s // 3600, "giờ"), (s // 60 % 60, "phút"), (s % 60, "giây")) if n) or "0 giây"
