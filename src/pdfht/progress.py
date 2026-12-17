"""Hộp tiến độ chi tiết: phần trăm, bước đang làm, thời gian, nhật ký, nút dừng."""
import os
import subprocess
import time
import traceback
from PySide6.QtCore import Qt, QTimer, QRectF, QUrl
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QFont, QDesktopServices
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QWidget
from . import theme
from .theme import PopButton, ProgressBar


class Banner(QWidget):
    """Dải tiêu đề burgundy của hộp thoại."""

    def __init__(self, title, sub="", parent=None):
        super().__init__(parent)
        self.title, self.sub = title, sub
        self.setFixedHeight(66 if sub else 52)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), self.height())
        g.setColorAt(0, QColor(theme.BUR_D))
        g.setColorAt(1, QColor("#9A2244"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(self.rect()), 16, 16)
        theme.logo(p, QRectF(14, self.height() / 2 - 17, 34, 34))
        p.setPen(QColor("#fff"))
        f = QFont(self.font())
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        t = QRectF(60, 0, self.width() - 70, self.height())
        if self.sub:
            p.drawText(t.adjusted(0, 10, 0, -30), Qt.AlignmentFlag.AlignVCenter, self.title)
            f.setPixelSize(12)
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor("#F6D9E0"))
            p.drawText(t.adjusted(0, 36, 0, -8), Qt.AlignmentFlag.AlignVCenter, self.sub)
        else:
            p.drawText(t, Qt.AlignmentFlag.AlignVCenter, self.title)


class Stop(Exception):
    pass


def hms(s):
    s = int(max(0, s))
    return f"{s // 60:02d}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


class TaskDialog(QDialog):
    """Chạy một generator yield (đã xong, tổng, mô tả). tổng <= 0 = chưa biết.

    Generator return: None hoặc chuỗi/ danh sách đường dẫn kết quả.
    """

    def __init__(self, parent, title, gen, quiet=False):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(540)
        self.gen, self.result_value, self.error, self.done_ok = gen, None, None, False
        self.quiet = quiet
        self.t0 = time.time()
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 18, 18, 16)
        v.setSpacing(10)
        self.banner = Banner(title)
        v.addWidget(self.banner)
        self.step = QLabel("Đang chuẩn bị…")
        self.step.setWordWrap(True)
        self.step.setStyleSheet("font-size:14px; font-weight:600;")
        v.addWidget(self.step)
        self.bar = ProgressBar()
        v.addWidget(self.bar)
        h = QHBoxLayout()
        self.count, self.el, self.eta = QLabel(""), QLabel(""), QLabel("")
        for w in (self.count, self.el, self.eta):
            w.setStyleSheet(f"color:{theme.MUTED}; font-size:12px;")
        h.addWidget(self.count)
        h.addStretch()
        h.addWidget(self.el)
        h.addSpacing(14)
        h.addWidget(self.eta)
        v.addLayout(h)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(120)
        self.log.setStyleSheet("font-size:11.5px; color:#6b4650; background:#FFFBFC;")
        v.addWidget(self.log)
        b = QHBoxLayout()
        self.b_show = PopButton("Hiện trong Finder", "folder", "soft", on=self._reveal)
        self.b_show.hide()
        b.addWidget(self.b_show)
        b.addStretch()
        self.b_stop = PopButton("Dừng", "close", "soft", on=self.reject)
        self.b_ok = PopButton("Xong", "check", "primary", on=self.accept)
        self.b_ok.hide()
        b.addWidget(self.b_stop)
        b.addWidget(self.b_ok)
        v.addLayout(b)
        self.tm = QTimer(self)
        self.tm.timeout.connect(self._step)
        self.last = None
        self.tk = QTimer(self)
        self.tk.timeout.connect(self._clock)
        self.frac = 0

    def run(self):
        """Trả về True nếu xong."""
        self.tm.start(0)
        self.tk.start(250)
        if self.quiet:
            # việc nhanh (<0.5s) thì không cần hiện hộp
            t = time.time()
            while time.time() - t < .5 and self.tm.isActive():
                self._step()
            if not self.tm.isActive():
                return self._end()
        self.exec()
        return self._end()

    def _end(self):
        self.tm.stop()
        self.tk.stop()
        if not self.done_ok and self.gen:
            self.gen.close()
        if self.error and self.quiet and not self.isVisible() and not getattr(self, "shown", False):
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self.parentWidget(), "PDF-HT", str(self.error))
        return self.done_ok

    def showEvent(self, e):
        self.shown = True
        super().showEvent(e)

    def _clock(self):
        el = time.time() - self.t0
        self.el.setText(f"⏱ Đã chạy {hms(el)}")
        self.eta.setText(f"Còn khoảng {hms(el / self.frac - el)}" if .02 < self.frac < 1 and el > 1.5 else "")

    def _step(self):
        t = time.time()
        try:
            while time.time() - t < .03:
                x = next(self.gen)
                d, n, msg = x
                if n > 0:
                    self.frac = min(1, d / n)
                    self.bar.set(self.frac)
                    self.count.setText(f"Mục {min(int(d) + 1, n)}/{n}")
                else:
                    self.bar.set(-1)
                    self.count.setText("")
                if msg and msg != self.last:
                    self.last = msg
                    self.step.setText(msg)
                    self.log.appendPlainText(f"{time.strftime('%H:%M:%S')}  {msg}")
        except StopIteration as s:
            self.tm.stop()
            self.tk.stop()
            self.done_ok, self.result_value = True, s.value
            self.frac = 1
            self.bar.set(1)
            self._clock()
            self.eta.setText("")
            if self.quiet:
                self.accept()
                return
            self.step.setText("✅  Hoàn tất!")
            self.count.setText("")
            self.log.appendPlainText(f"{time.strftime('%H:%M:%S')}  Hoàn tất sau {hms(time.time() - self.t0)}.")
            self.b_stop.hide()
            self.b_ok.show()
            self.b_show.setVisible(bool(self.result_value) and isinstance(self.result_value, (str, list)))
        except Exception as ex:
            self.tm.stop()
            self.tk.stop()
            self.error = ex
            traceback.print_exc()
            self.bar.set(0)
            self.step.setText("⚠️  Chưa làm được: " + str(ex))
            self.log.appendPlainText(traceback.format_exc(limit=-2))
            self.b_stop.setText("Đóng")
            self.b_stop.updateGeometry()

    def _reveal(self):
        r = self.result_value
        f = r[0] if isinstance(r, list) else r
        from . import nen
        nen.reveal(f)


def run_task(parent, title, gen, quiet=False):
    """Chạy và trả về (xong?, kết quả)."""
    d = TaskDialog(parent, title, gen, quiet)
    ok = d.run()
    return ok, d.result_value
