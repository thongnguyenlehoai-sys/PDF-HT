"""Hộp thoại bổ sung: hình mờ, nền, đầu/chân trang, con dấu, chữ kí, biểu mẫu, mật khẩu, kí số, so sánh, hàng loạt…"""
import datetime
import glob
import os
import pymupdf as fitz
from PySide6.QtCore import Qt, QPointF, QRectF, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPixmap, QPainter, QPen, QIcon, QPolygonF, QGuiApplication
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QSpinBox, QComboBox, QCheckBox, QRadioButton, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QFileDialog, QColorDialog, QDoubleSpinBox, QGroupBox, QSlider, QMessageBox, QTableWidget,
                               QTableWidgetItem, QHeaderView, QAbstractItemView)
from . import theme, ops, icons, fonts, overlay, extra
from .theme import PopButton, ColorDot
from .dialogs import Dlg, RangePick, FileTable, file_buttons, last_dir
from .document import IMG

SIGNS = os.path.join(fonts.SUPPORT, "chu-ki")


def rgb(c):
    c = QColor(c)
    return (c.redF(), c.greenF(), c.blueF())


class ColorPick(ColorDot):
    def __init__(self, color="#7B1230"):
        super().__init__(color, None, None, 30)
        self.setCheckable(False)
        self.setToolTip("Bấm để đổi màu")
        self.clicked.connect(self._pick)

    def _pick(self):
        c = QColorDialog.getColor(self.color, self, "Chọn màu")
        if c.isValid():
            self.color = c
            self.update()

    def rgb(self):
        return rgb(self.color)


class FilePick(QWidget):
    def __init__(self, hint="Chọn tệp…", flt="", folder=False):
        super().__init__()
        self.folder = folder
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.e = QLineEdit()
        self.e.setPlaceholderText(hint)
        h.addWidget(self.e, 1)
        self.flt = flt
        h.addWidget(PopButton("", "folder", "icon", "Chọn tệp", self._pick))

    def _pick(self):
        if self.folder:
            f = QFileDialog.getExistingDirectory(self, "Chọn thư mục", last_dir())
            if f:
                self.e.setText(f)
            return
        f, _ = QFileDialog.getOpenFileName(self, "Chọn tệp", last_dir(), self.flt)
        if f:
            last_dir(os.path.dirname(f))
            self.e.setText(f)
            self.e.textEdited.emit(f)

    def path(self):
        return self.e.text().strip()


def pix(src, w, h, dpr=2):
    """Trang 1 của fitz src → QPixmap vừa khung w×h."""
    r = src[0].rect
    k = min(w / max(1, r.width), h / max(1, r.height)) * dpr
    pm = src[0].get_pixmap(matrix=fitz.Matrix(k, k), alpha=True)
    q = QPixmap.fromImage(QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGBA8888_Premultiplied).copy())
    q.setDevicePixelRatio(dpr)
    return q


# ---------------------------------------------------------------- hình mờ, nền, đầu/chân trang
class WatermarkDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Đóng hình mờ", "Chữ hoặc ảnh chìm trên mọi trang; gỡ ra được bất kì lúc nào.", "Đóng hình mờ", "watermark", 580)
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.k1, self.k2 = QRadioButton("Chữ"), QRadioButton("Ảnh / logo")
        self.k1.setChecked(True)
        self.row("Loại:", self.k1, self.k2)
        self.t = QPlainTextEdit("PDF-HT")
        self.t.setFixedHeight(58)
        self.t.textChanged.connect(lambda: self.k1.setChecked(True))
        self.row("Nội dung chữ:", self.t)
        self.img = FilePick("Chọn ảnh logo…", f"Ảnh ({ops.filt(IMG)})")
        self.img.e.textEdited.connect(lambda: self.k2.setChecked(True))
        self.row("Tệp ảnh:", self.img).setStretchFactor(self.img, 1)
        self.size, self.op, self.ang = QSpinBox(), QSpinBox(), QSpinBox()
        for w, a, b, v in ((self.size, 6, 300, 64), (self.op, 3, 100, 15), (self.ang, -90, 90, 45)):
            w.setRange(a, b)
            w.setValue(v)
        self.op.setSuffix(" %")
        self.ang.setSuffix("°")
        self.c = ColorPick()
        self.sl = QLabel("Cỡ chữ:")
        self.k2.toggled.connect(lambda on: (self.sl.setText("Rộng (% trang):" if on else "Cỡ chữ:"), self.size.setValue(50 if on else 64), self.ang.setValue(0 if on else 45)))
        self.row("Kiểu dáng:", self.sl, self.size, QLabel("Đậm:"), self.op, QLabel("Nghiêng:"), self.ang, QLabel("Màu:"), self.c)
        self.tile, self.under = QCheckBox("Lặp khắp trang"), QCheckBox("Nằm dưới nội dung")
        self.row("", self.tile, self.under)

    def check(self):
        self.rp.pages()
        if self.k1.isChecked() and not self.t.toPlainText().strip():
            return "Thầy chưa gõ nội dung hình mờ."
        if self.k2.isChecked() and not os.path.isfile(self.img.path()):
            return "Thầy chưa chọn ảnh."

    def opts(self):
        o = dict(size=self.size.value(), opacity=self.op.value() / 100, angle=self.ang.value(), color=self.c.rgb(), tile=self.tile.isChecked(), under=self.under.isChecked())
        o["image" if self.k2.isChecked() else "text"] = self.img.path() if self.k2.isChecked() else self.t.toPlainText().strip()
        return o


class BackgroundDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Đặt nền trang", "Màu hoặc ảnh nằm dưới nội dung, lưu vào tệp và in ra được.", "Đặt nền", "fill", 540)
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.k1, self.k2 = QRadioButton("Màu nền:"), QRadioButton("Ảnh nền:")
        self.k1.setChecked(True)
        self.c = ColorPick("#FFF8E7")
        self.row("", self.k1, self.c)
        self.img = FilePick("Chọn ảnh nền…", f"Ảnh ({ops.filt(IMG)})")
        self.img.e.textEdited.connect(lambda: self.k2.setChecked(True))
        self.row("", self.k2, self.img).setStretchFactor(self.img, 1)

    def check(self):
        self.rp.pages()
        if self.k2.isChecked() and not os.path.isfile(self.img.path()):
            return "Thầy chưa chọn ảnh."


class HeadFootDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Đầu trang & chân trang", "Dùng {n} = số trang, {N} = tổng số trang, {ngày}, {năm}, {tệp} = tên tệp.", "Đặt vào trang", "headfoot", 640)
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        s = parent.o.s if hasattr(parent, "o") else None
        old = (s.value("headfoot") if s else None) or {}
        g = QGridLayout()
        for c, t in enumerate(("Bên trái", "Ở giữa", "Bên phải")):
            lb = QLabel(t)
            lb.setStyleSheet(f"color:{theme.BUR}; font-weight:600;")
            g.addWidget(lb, 0, c + 1)
        self.cell = {}
        hint = {"tl": "Trường THCS…", "tr": "Năm học {năm}", "bc": "Trang {n}/{N}"}
        for r, (a, t) in enumerate((("t", "Đầu trang"), ("b", "Chân trang"))):
            g.addWidget(QLabel(t), r + 1, 0)
            for c, b in enumerate("lcr"):
                e = QLineEdit(old.get(a + b, "Trang {n}/{N}" if a + b == "bc" and not old else ""))
                e.setPlaceholderText(hint.get(a + b, ""))
                g.addWidget(e, r + 1, c + 1)
                self.cell[a + b] = e
        self.body.addLayout(g)
        self.fam = QComboBox()
        self.fam.addItems(list(fonts.FAMILIES))
        self.fam.setCurrentText("Times New Roman")
        self.row("Font:", self.fam)
        self.size, self.start = QSpinBox(), QSpinBox()
        self.size.setRange(6, 40)
        self.size.setValue(11)
        self.start.setRange(0, 9999)
        self.start.setValue(1)
        self.c = ColorPick("#000000")
        self.row("Kiểu dáng:", QLabel("Cỡ:"), self.size, QLabel("Màu:"), self.c, QLabel("Bắt đầu từ số:"), self.start)
        self.line, self.it = QCheckBox("Kẻ đường ngăn cách"), QCheckBox("Chữ nghiêng")
        self.row("", self.line, self.it)

    def check(self):
        self.rp.pages()
        if not any(e.text().strip() for e in self.cell.values()):
            return "Thầy chưa gõ nội dung nào."

    def opts(self):
        return dict(cells={k: e.text() for k, e in self.cell.items()}, size=self.size.value(), start=self.start.value(), color=self.c.rgb(), fam=self.fam.currentText(),
                    line=self.line.isChecked(), italic=self.it.isChecked())


class BatesDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Đánh mã số trang (số Bates)", "Mã liên tục dạng HT000001 để quản lí hồ sơ, đề thi.", "Đánh mã", "bates")
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.a, self.b = QLineEdit("HT"), QLineEdit("")
        self.row("Tiền tố:", self.a, QLabel("Hậu tố:"), self.b)
        self.n, self.d = QSpinBox(), QSpinBox()
        self.n.setRange(0, 9999999)
        self.n.setValue(1)
        self.d.setRange(1, 10)
        self.d.setValue(6)
        self.row("Bắt đầu từ:", self.n, QLabel("Số chữ số:"), self.d)
        self.pos = QComboBox()
        for t, k in (("Chân trang – phải", "br"), ("Chân trang – giữa", "bc"), ("Chân trang – trái", "bl"), ("Đầu trang – phải", "tr"), ("Đầu trang – giữa", "tc"), ("Đầu trang – trái", "tl")):
            self.pos.addItem(t, k)
        self.row("Vị trí:", self.pos)

    def check(self):
        self.rp.pages()


class SizeDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        r = doc.d[cur].rect
        super().__init__(parent, "Đổi khổ giấy", f"Trang hiện tại: {r.width / 72 * 25.4:.0f} × {r.height / 72 * 25.4:.0f} mm", "Đổi khổ", "fitp")
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.k = QComboBox()
        for n, (w, h) in overlay.SIZES.items():
            self.k.addItem(f"{n}  ({w / 72 * 25.4:.0f} × {h / 72 * 25.4:.0f} mm)", (w, h))
        self.k.addItem("Tự nhập (mm)", None)
        self.row("Khổ giấy:", self.k)
        self.w, self.h = QSpinBox(), QSpinBox()
        for s, v in ((self.w, 210), (self.h, 297)):
            s.setRange(30, 2000)
            s.setValue(v)
            s.valueChanged.connect(lambda: self.k.setCurrentIndex(self.k.count() - 1))
        self.row("Rộng × cao (mm):", self.w, QLabel("×"), self.h)
        self.k.currentIndexChanged.connect(self._show)
        self.fit, self.auto = QCheckBox("Co giãn nội dung cho vừa khổ mới"), QCheckBox("Tự giữ hướng dọc / ngang của từng trang")
        self.fit.setChecked(True)
        self.auto.setChecked(True)
        self.body.addWidget(self.fit)
        self.body.addWidget(self.auto)

    def _show(self):
        if self.k.currentData():
            for s, x in zip((self.w, self.h), self.k.currentData()):
                s.blockSignals(True)
                s.setValue(round(x / 72 * 25.4))
                s.blockSignals(False)

    def size(self):
        return self.k.currentData() or (self.w.value() / 25.4 * 72, self.h.value() / 25.4 * 72)

    def check(self):
        self.rp.pages()


class ReplaceDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Thay thế trang", doc.title, "Thay thế", "replacepg")
        self.n = len(doc)
        from .dialogs import to_ranges
        self.t = QLineEdit(to_ranges(sel or [cur]))
        self.row("Thay các trang:", self.t)
        self.f = FilePick("Chọn tệp PDF, Word, ảnh…", f"Mọi tệp ({ops.filt(ops.ALL)})")
        self.row("Bằng tệp:", self.f).setStretchFactor(self.f, 1)
        self.r = QLineEdit()
        self.r.setPlaceholderText("để trống = tất cả;  ví dụ: 1-3, 5")
        self.row("Lấy trang:", self.r)

    def pages(self):
        return sorted(set(ops.parse_ranges(self.t.text(), self.n)))

    def check(self):
        if not self.pages():
            return "Thầy chưa nhập trang cần thay."
        if not os.path.isfile(self.f.path()):
            return "Thầy chưa chọn tệp."


class SwapDlg(Dlg):
    def __init__(self, parent, doc, cur):
        super().__init__(parent, "Hoán đổi hai trang", doc.title, "Hoán đổi", "swap")
        self.a, self.b = QSpinBox(), QSpinBox()
        for s in (self.a, self.b):
            s.setRange(1, len(doc))
        self.a.setValue(cur + 1)
        self.b.setValue(min(len(doc), cur + 2))
        self.row("Đổi trang:", self.a, QLabel("với trang"), self.b)

    def check(self):
        if self.a.value() == self.b.value():
            return "Hai trang phải khác nhau."


class MixDlg(Dlg):
    def __init__(self, parent, doc):
        super().__init__(parent, "Trộn xen kẽ trang", "Ghép mặt trước với mặt sau khi quét hai lượt.", "Trộn", "mix")
        self.f = FilePick("Tệp chứa các mặt sau…", f"Mọi tệp ({ops.filt(ops.ALL)})")
        self.row("Trộn với tệp:", self.f).setStretchFactor(self.f, 1)
        self.rev = QCheckBox("Tệp thứ hai bị ngược thứ tự (quét từ trang cuối)")
        self.body.addWidget(self.rev)

    def check(self):
        if not os.path.isfile(self.f.path()):
            return "Thầy chưa chọn tệp."


# ---------------------------------------------------------------- con dấu, chữ kí
STAMPS = [("ĐÃ DUYỆT", "#C70D26"), ("ĐÃ CHẤM", "#C70D26"), ("ĐỀ CHÍNH THỨC", "#7B1230"), ("ĐÁP ÁN", "#0E7A3F"), ("BẢN NHÁP", "#6B6B6B"), ("MẬT", "#C70D26"), ("BẢN SAO", "#1A4FA3"),
          ("ĐẠT", "#0E7A3F"), ("CHƯA ĐẠT", "#C70D26"), ("HOÀN THÀNH TỐT", "#0E7A3F"), ("CẦN CỐ GẮNG", "#D9700B"), ("XUẤT SẮC", "#B8860B"), ("ĐÃ NỘP", "#1A4FA3"), ("LƯU HÀNH NỘI BỘ", "#7B1230")]


class StampDlg(Dlg):
    def __init__(self, parent):
        super().__init__(parent, "Đóng dấu", "Chọn mẫu hoặc gõ dấu riêng, rồi bấm vào chỗ cần đóng trên trang.", "Chọn dấu này", "stamp", 640)
        self.l = QListWidget()
        self.l.setViewMode(QListWidget.ViewMode.IconMode)
        self.l.setIconSize(QSize(170, 46))
        self.l.setGridSize(QSize(190, 62))
        self.l.setMovement(QListWidget.Movement.Static)
        self.l.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.l.setFixedHeight(268)
        for t, c in STAMPS:
            it = QListWidgetItem(QIcon(pix(overlay.stamp_src(t, "", rgb(c)), 170, 46)), "")
            it.setData(Qt.ItemDataRole.UserRole, (t, c))
            it.setToolTip(t)
            self.l.addItem(it)
        self.l.setCurrentRow(0)
        self.l.currentItemChanged.connect(lambda it, _: it and (self.t.setText(it.data(Qt.ItemDataRole.UserRole)[0]), self._color(it.data(Qt.ItemDataRole.UserRole)[1])))
        self.l.itemDoubleClicked.connect(lambda *_: self._ok())
        self.body.addWidget(self.l)
        self.t = QLineEdit(STAMPS[0][0])
        self.c = ColorPick(STAMPS[0][1])
        self.row("Nội dung dấu:", self.t, QLabel("Màu:"), self.c)
        self.sub = QLineEdit()
        self.sub.setPlaceholderText("dòng nhỏ bên dưới (có thể để trống)")
        self.date = QCheckBox("Thêm ngày hôm nay")
        self.row("Dòng phụ:", self.sub, self.date)
        self.img = FilePick("hoặc chọn ảnh con dấu (PNG, JPG)…", f"Ảnh ({ops.filt(IMG)})")
        self.row("Dấu ảnh:", self.img).setStretchFactor(self.img, 1)
        self.clear = QCheckBox("Bỏ nền trắng của ảnh")
        self.clear.setChecked(True)
        self.row("", self.clear)

    def _color(self, c):
        self.c.color = QColor(c)
        self.c.update()

    def check(self):
        if not self.img.path() and not self.t.text().strip():
            return "Thầy chưa gõ nội dung dấu."
        if self.img.path() and not os.path.isfile(self.img.path()):
            return "Không thấy tệp ảnh."

    def src(self):
        if self.img.path():
            return overlay.image_src(self.img.path(), self.clear.isChecked(), 130)
        sub = " – ".join(x for x in (self.sub.text().strip(), f"{datetime.date.today():%d/%m/%Y}" if self.date.isChecked() else "") if x)
        return overlay.stamp_src(self.t.text().strip(), sub, self.c.rgb())


class Pad(QWidget):
    """Khung kí tên bằng chuột, bàn di hoặc bút."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(190)
        self.strokes, self.color, self.w = [], QColor("#0D3399"), 2.6
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(theme.LINE), 1.4))
        p.setBrush(QColor("#fff"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 14, 14)
        y = self.height() * .76
        p.setPen(QPen(QColor("#E3B8C4"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(30, y), QPointF(self.width() - 30, y))
        if not self.strokes:
            p.setPen(QColor("#C9A3AD"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Kí tên vào đây")
        p.setPen(QPen(self.color, self.w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        for s in self.strokes:
            p.drawPolyline(QPolygonF([QPointF(*q) for q in s]))

    def mousePressEvent(self, e):
        self.strokes.append([(e.position().x(), e.position().y())])

    def mouseMoveEvent(self, e):
        if self.strokes:
            self.strokes[-1].append((e.position().x(), e.position().y()))
            self.update()

    def mouseReleaseEvent(self, e):
        self.update()

    def clear(self):
        self.strokes = []
        self.update()


class SignDlg(Dlg):
    """Chữ kí tay: vẽ, lấy từ ảnh, hoặc chọn chữ kí đã lưu."""

    def __init__(self, parent):
        super().__init__(parent, "Chữ kí tay", "Kí bằng chuột / bàn di, hoặc chụp ảnh chữ kí trên giấy rồi chọn ảnh.", "Dùng chữ kí này", "signature", 600)
        self.pad = Pad()
        self.body.addWidget(self.pad)
        h = QHBoxLayout()
        for c in ("#0D3399", "#111111", "#C70D26"):
            h.addWidget(ColorDot(c, lambda q: (setattr(self.pad, "color", QColor(q)), self.pad.update()), d=26))
        h.addWidget(PopButton("Xoá kí lại", "eraser", "soft", on=self.pad.clear))
        h.addWidget(PopButton("Lấy từ ảnh…", "image", "soft", on=self._img))
        h.addStretch()
        self.keep = QCheckBox("Lưu để dùng lại")
        self.keep.setChecked(True)
        h.addWidget(self.keep)
        self.body.addLayout(h)
        self.l = QListWidget()
        self.l.setViewMode(QListWidget.ViewMode.IconMode)
        self.l.setIconSize(QSize(150, 60))
        self.l.setGridSize(QSize(170, 76))
        self.l.setMovement(QListWidget.Movement.Static)
        self.l.setFixedHeight(96)
        self.lb = QLabel("Chữ kí đã lưu (nháy đúp để dùng):")
        self.body.addWidget(self.lb)
        self.body.addWidget(self.l)
        self.l.itemDoubleClicked.connect(lambda *_: self._ok())
        self.l.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.l.customContextMenuRequested.connect(self._menu)
        self.img = None
        self._load()

    def _load(self):
        self.l.clear()
        for f in sorted(glob.glob(os.path.join(SIGNS, "*.pdf"))):
            try:
                it = QListWidgetItem(QIcon(pix(fitz.open(f), 150, 60)), "")
            except Exception:
                continue
            it.setData(Qt.ItemDataRole.UserRole, f)
            self.l.addItem(it)
        for w in (self.l, self.lb):
            w.setVisible(self.l.count() > 0)

    def _menu(self, p):
        it = self.l.itemAt(p)
        if it:
            from PySide6.QtWidgets import QMenu
            m = QMenu(self)
            m.addAction("Xoá chữ kí này", lambda: (os.remove(it.data(Qt.ItemDataRole.UserRole)), self._load()))
            m.exec(self.l.mapToGlobal(p))

    def _img(self):
        f, _ = QFileDialog.getOpenFileName(self, "Ảnh chữ kí", last_dir(), f"Ảnh ({ops.filt(IMG)})")
        if f:
            try:
                self.img = overlay.image_src(f, True, 170)
            except Exception as ex:
                QMessageBox.warning(self, "PDF-HT", f"Không đọc được ảnh: {ex}")
                return
            self._ok()

    def check(self):
        if self.img is None and not self.pad.strokes and not self.l.currentItem():
            return "Thầy chưa kí. Hãy kí vào khung trắng hoặc chọn chữ kí đã lưu."

    def src(self):
        if self.img is None and not self.pad.strokes:
            return fitz.open(self.l.currentItem().data(Qt.ItemDataRole.UserRole))
        if self.img is not None:
            s = self.img
        else:
            k = 150 / 560
            from .annots import smooth
            s = overlay.ink_src([[(x * k, y * k) for x, y in smooth(q)] for q in self.pad.strokes], self.pad.w * k * 1.6, rgb(self.pad.color))
        if self.keep.isChecked():
            os.makedirs(SIGNS, exist_ok=True)
            s.save(os.path.join(SIGNS, f"{datetime.datetime.now():%Y%m%d-%H%M%S}.pdf"))
        return s


# ---------------------------------------------------------------- liên kết, biểu mẫu
class LinkDlg(Dlg):
    def __init__(self, parent, n, cur, link=None):
        super().__init__(parent, "Liên kết", "Bấm vào vùng này sẽ mở trang web hoặc nhảy tới trang.", "Đồng ý", "link")
        self.a, self.b = QRadioButton("Trang web:"), QRadioButton("Tới trang:")
        self.u = QLineEdit("https://")
        self.p = QSpinBox()
        self.p.setRange(1, n)
        self.p.setValue(cur + 1)
        self.a.setChecked(True)
        if link:
            if link["kind"] == fitz.LINK_GOTO:
                self.b.setChecked(True)
                self.p.setValue(link["page"] + 1)
            elif link.get("uri"):
                self.u.setText(link["uri"])
        self.u.textEdited.connect(lambda: self.a.setChecked(True))
        self.p.valueChanged.connect(lambda: self.b.setChecked(True))
        self.row("", self.a, self.u)
        self.row("", self.b, self.p)

    def check(self):
        u = self.u.text().strip()
        if self.a.isChecked() and (u in ("", "https://") or (":" in u.split("/")[0] and not u.lower().startswith(("http://", "https://", "mailto:")))):
            return "Địa chỉ web chưa đúng."

    def spec(self):
        if self.b.isChecked():
            return dict(kind=fitz.LINK_GOTO, page=self.p.value() - 1, to=fitz.Point(0, 0))
        u = self.u.text().strip()
        return dict(kind=fitz.LINK_URI, uri=u if ":" in u.split("/")[0] else "https://" + u)


class FieldDlg(Dlg):
    def __init__(self, parent, kind, names, last=""):
        super().__init__(parent, overlay.FIELD[kind][0], "Tên ô sẽ là tên cột khi gộp phiếu ra Excel.", "Đặt ô", "field_" + kind)
        self.kind = kind
        base = {"text": "Ô chữ", "check": "Ô đánh dấu", "radio": "Nhóm", "combo": "Danh sách", "list": "Danh sách"}[kind]
        k = 1
        while f"{base} {k}" in names:
            k += 1
        self.n = QLineEdit(last if kind == "radio" and last else f"{base} {k}")
        self.n.selectAll()
        self.row("Tên nhóm:" if kind == "radio" else "Tên ô:", self.n)
        if kind == "radio":
            self.body.addWidget(QLabel("Các nút cùng tên nhóm thì chỉ chọn được một nút."))
        self.size = QSpinBox()
        self.size.setRange(6, 40)
        self.size.setValue(12)
        if kind in ("text", "combo", "list"):
            self.row("Cỡ chữ:", self.size)
        self.multi = QCheckBox("Cho gõ nhiều dòng")
        if kind == "text":
            self.body.addWidget(self.multi)
        self.ch = QPlainTextEdit()
        self.ch.setPlaceholderText("Mỗi dòng một lựa chọn")
        self.ch.setFixedHeight(110)
        if kind in ("combo", "list"):
            self.row("Các lựa chọn:", self.ch)
        self.names = names
        self.n.setFocus()

    def keyPressEvent(self, e):
        if self.ch.hasFocus():
            return
        super().keyPressEvent(e)

    def choices(self):
        return [x.strip() for x in self.ch.toPlainText().split("\n") if x.strip()]

    def check(self):
        n = self.n.text().strip()
        if not n:
            return "Thầy chưa đặt tên."
        if "." in n:
            return "Tên ô không được có dấu chấm."
        if self.kind != "radio" and n in self.names:
            return "Đã có ô mang tên này."
        if self.kind in ("combo", "list") and not self.choices():
            return "Thầy chưa nhập lựa chọn nào."


# ---------------------------------------------------------------- mật khẩu, kí số
class PassDlg(Dlg):
    def __init__(self, parent):
        super().__init__(parent, "Đặt mật khẩu cho tệp", "Lưu thành bản mới; tệp gốc giữ nguyên. Mã hoá AES-256.", "Lưu bản có mật khẩu…", "lock", 560)
        P = QLineEdit.EchoMode.Password
        self.u, self.u2, self.o = QLineEdit(), QLineEdit(), QLineEdit()
        for e in (self.u, self.u2, self.o):
            e.setEchoMode(P)
        self.u.setPlaceholderText("phải gõ mới mở được tệp (có thể để trống)")
        self.u2.setPlaceholderText("gõ lại cho chắc")
        self.o.setPlaceholderText("phải gõ mới sửa, in, sao chép được (có thể để trống)")
        g = QGroupBox("Mật khẩu mở tệp")
        v = QVBoxLayout(g)
        v.addWidget(self.u)
        v.addWidget(self.u2)
        self.body.addWidget(g)
        g = QGroupBox("Mật khẩu quyền (khoá in, sao chép, sửa)")
        v = QVBoxLayout(g)
        v.addWidget(self.o)
        h = QHBoxLayout()
        self.c = {k: QCheckBox(t) for k, t in (("print", "Cho in"), ("copy", "Cho sao chép"), ("edit", "Cho sửa"))}
        self.c["print"].setChecked(True)
        for w in self.c.values():
            h.addWidget(w)
        h.addStretch()
        v.addLayout(h)
        self.body.addWidget(g)

    def check(self):
        if self.u.text() != self.u2.text():
            return "Hai lần gõ mật khẩu mở tệp không khớp."
        if not self.u.text() and not self.o.text():
            return "Thầy chưa gõ mật khẩu nào."
        if self.o.text() and self.o.text() == self.u.text():
            return "Mật khẩu quyền phải khác mật khẩu mở tệp."

    def sec(self):
        u, o = self.u.text(), self.o.text()
        if not o:
            return dict(user=u, owner=u, perm=-1)
        p = fitz.PDF_PERM_ACCESSIBILITY
        if self.c["print"].isChecked():
            p |= fitz.PDF_PERM_PRINT | fitz.PDF_PERM_PRINT_HQ
        if self.c["copy"].isChecked():
            p |= fitz.PDF_PERM_COPY
        if self.c["edit"].isChecked():
            p |= fitz.PDF_PERM_MODIFY | fitz.PDF_PERM_ANNOTATE | fitz.PDF_PERM_FORM | fitz.PDF_PERM_ASSEMBLE
        return dict(user=u, owner=o, perm=p)


class IdentityDlg(Dlg):
    def __init__(self, parent):
        super().__init__(parent, "Tạo chữ kí số", "Chứng thư tự tạo, lưu trên máy này và khoá bằng mật khẩu của thầy.", "Tạo", "sign", 520)
        self.n, self.g, self.p, self.p2 = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        for e in (self.p, self.p2):
            e.setEchoMode(QLineEdit.EchoMode.Password)
        self.g.setPlaceholderText("tên trường (có thể để trống)")
        self.row("Họ và tên:", self.n)
        self.row("Đơn vị:", self.g)
        self.row("Mật khẩu:", self.p)
        self.row("Gõ lại:", self.p2)
        lb = QLabel("Chữ kí tự tạo giúp phát hiện tệp bị sửa sau khi kí. Văn bản cần giá trị pháp lí thì phải dùng chứng thư của nhà cung cấp (VNPT, Viettel…).")
        lb.setWordWrap(True)
        lb.setStyleSheet(f"color:{theme.MUTED}; font-size:12px;")
        self.body.addWidget(lb)

    def check(self):
        if not self.n.text().strip():
            return "Thầy chưa nhập họ tên."
        if len(self.p.text()) < 6:
            return "Mật khẩu cần ít nhất 6 kí tự."
        if self.p.text() != self.p2.text():
            return "Hai lần gõ mật khẩu không khớp."


class DigitalSignDlg(Dlg):
    def __init__(self, parent, where):
        super().__init__(parent, "Kí số", where, "Kí và lưu…", "sign", 540)
        self.f = FilePick("tệp .p12 hoặc .pfx", "Chứng thư số (*.p12 *.pfx)")
        self.f.e.setText(extra.ID_FILE if os.path.exists(extra.ID_FILE) else "")
        self.row("Chứng thư:", self.f).setStretchFactor(self.f, 1)
        self.p = QLineEdit()
        self.p.setEchoMode(QLineEdit.EchoMode.Password)
        self.row("Mật khẩu:", self.p)
        self.r = QLineEdit()
        self.r.setPlaceholderText("ví dụ: Phê duyệt đề kiểm tra (có thể để trống)")
        self.row("Lí do kí:", self.r)
        h = QHBoxLayout()
        h.addWidget(PopButton("Tạo chữ kí số mới…", "plus", "soft", on=self._new))
        h.addStretch()
        self.body.addLayout(h)

    def _new(self):
        if os.path.exists(extra.ID_FILE) and QMessageBox.question(
                self, "PDF-HT", "Thầy đã có một chữ kí số trên máy. Tạo mới sẽ thay chữ kí cũ. Tiếp tục?") != QMessageBox.StandardButton.Yes:
            return
        d = IdentityDlg(self)
        if d.exec():
            extra.make_identity(d.n.text().strip(), d.g.text().strip(), d.p.text())
            self.f.e.setText(extra.ID_FILE)
            self.p.setText(d.p.text())

    def check(self):
        if not os.path.isfile(self.f.path()):
            return "Thầy chưa có chứng thư. Bấm “Tạo chữ kí số mới…”."
        extra.load_identity(self.f.path(), self.p.text())


# ---------------------------------------------------------------- so sánh, hàng loạt, thông tin
class CompareDlg(Dlg):
    def __init__(self, parent, opened, cur):
        super().__init__(parent, "So sánh hai tệp", "Phần bị bỏ tô đỏ, phần thêm mới tô xanh.", "So sánh", "compare", 600)
        self.opened = opened
        self.w = []
        for t, k in (("Tệp cũ:", cur), ("Tệp mới:", next((i for i in range(len(opened)) if i != cur), -1))):
            c = QComboBox()
            for i, v in enumerate(opened):
                c.addItem("Đang mở: " + v.doc.title, i)
            c.addItem("Chọn tệp khác…", -1)
            c.setCurrentIndex(k if 0 <= k < len(opened) else len(opened))
            f = FilePick("Chọn tệp PDF, Word…", f"Mọi tệp ({ops.filt(ops.ALL)})")
            f.e.textEdited.connect(lambda _=0, c=c: c.setCurrentIndex(c.count() - 1))
            self.row(t, c)
            self.row("", f).setStretchFactor(f, 1)
            f.setVisible(c.currentData() == -1)
            c.currentIndexChanged.connect(lambda _, c=c, f=f: f.setVisible(c.currentData() == -1))
            self.w.append((c, f))

    def check(self):
        for c, f in self.w:
            if c.currentData() == -1 and not os.path.isfile(f.path()):
                return "Thầy chưa chọn đủ hai tệp."
        if self.w[0][0].currentData() == self.w[1][0].currentData() != -1:
            return "Thầy đang chọn cùng một tệp."


class BatchDlg(Dlg):
    def __init__(self, parent, files=()):
        super().__init__(parent, "Xử lí hàng loạt", "Làm một việc cho nhiều tệp cùng lúc. Tệp gốc luôn được giữ nguyên.", "Chạy", "batch", 720)
        self.k = QComboBox()
        for t, d in extra.BATCH:
            self.k.addItem(t, d)
        self.row("Việc cần làm:", self.k)
        self.arg = QLineEdit()
        self.al = QLabel()
        h = self.row("", self.al, self.arg)
        self.k.currentIndexChanged.connect(self._kind)
        self.t = FileTable(["Tệp", "Thư mục"], ops.ALL)
        self.body.addWidget(self.t)
        self.body.addLayout(file_buttons(self, self.t, f"Mọi tệp ({ops.filt(ops.ALL)})"))
        self.dir = FilePick("để trống = cùng thư mục với tệp gốc", folder=True)
        self.row("Lưu vào:", self.dir).setStretchFactor(self.dir, 1)
        self.t.add(files)
        self._kind()

    def _kind(self):
        d = self.k.currentData()
        on = d in ("mark", "lock")
        self.arg.setVisible(on)
        self.al.setVisible(on)
        self.al.setText("Nội dung hình mờ:" if d == "mark" else "Mật khẩu mở tệp:")
        self.arg.setEchoMode(QLineEdit.EchoMode.Password if d == "lock" else QLineEdit.EchoMode.Normal)

    def check(self):
        if not self.t.rowCount():
            return "Thầy hãy thêm tệp."
        if self.k.currentData() in ("mark", "lock") and not self.arg.text().strip():
            return "Thầy chưa nhập " + self.al.text().rstrip(":").lower() + "."
        if self.dir.path() and not os.path.isdir(self.dir.path()):
            return "Thư mục lưu không tồn tại."


class PropsDlg(Dlg):
    KEYS = (("title", "Tiêu đề:"), ("author", "Tác giả:"), ("subject", "Chủ đề:"), ("keywords", "Từ khoá:"))

    def __init__(self, parent, doc):
        super().__init__(parent, "Thuộc tính tệp", doc.title, "Lưu thông tin", "info", 560)
        m = doc.d.metadata or {}
        self.e = {}
        for k, t in self.KEYS:
            self.e[k] = QLineEdit(m.get(k) or "")
            self.row(t, self.e[k])
        r = doc.d[0].rect
        size = f"{os.path.getsize(doc.path) / 1048576:.2f} MB" if doc.path and os.path.exists(doc.path) else "chưa lưu"
        date = lambda s: f"{s[8:10]}/{s[6:8]}/{s[2:6]} {s[10:12]}:{s[12:14]}" if s and s.startswith("D:") and len(s) >= 16 else "không rõ"
        rows = [("Số trang", len(doc)), ("Khổ trang đầu", f"{r.width / 72 * 25.4:.0f} × {r.height / 72 * 25.4:.0f} mm"), ("Dung lượng", size), ("Phiên bản", m.get("format") or "PDF"),
                ("Tạo bằng", m.get("creator") or m.get("producer") or "không rõ"), ("Ngày tạo", date(m.get("creationDate"))), ("Ngày sửa", date(m.get("modDate"))),
                ("Bảo mật", "Bị khoá quyền" if doc.lock else "Có mật khẩu" if doc.sec else "Không có mật khẩu"), ("Vị trí", doc.path or "—")]
        import html
        lb = QLabel("<table cellpadding=4>" + "".join(f"<tr><td style='color:{theme.MUTED}'>{a}</td><td>{html.escape(str(b))}</td></tr>" for a, b in rows) + "</table>")
        lb.setWordWrap(True)
        lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.addWidget(lb)


class TextDlg(Dlg):
    def __init__(self, parent, title, sub, text, name="Văn bản"):
        super().__init__(parent, title, sub, "Đóng", "check", 680)
        self.t = QPlainTextEdit(text)
        self.t.setMinimumHeight(340)
        self.t.setStyleSheet("font-size:14px;")
        self.body.addWidget(self.t)
        self.name = name
        self.foot.insertWidget(0, PopButton("Sao chép", "copy", "soft", on=self._copy))
        self.foot.insertWidget(1, PopButton("Lưu thành tệp…", "save", "soft", on=self._save))
        self.foot.itemAt(3).widget().hide()

    def _copy(self):
        QGuiApplication.clipboard().setText(self.t.toPlainText())

    def _save(self):
        f, _ = QFileDialog.getSaveFileName(self, "Lưu văn bản", os.path.join(last_dir(), self.name + ".txt"), "Văn bản (*.txt)")
        if f:
            with open(f, "w", encoding="utf-8") as h:
                h.write(self.t.toPlainText())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.reject()


class AttachDlg(Dlg):
    """Tệp đính kèm trong PDF."""

    def __init__(self, parent, doc):
        super().__init__(parent, "Tệp đính kèm", doc.title, "Đóng", "attach", 560)
        self.doc = doc
        self.l = QListWidget()
        self.l.setMinimumHeight(180)
        self.body.addWidget(self.l)
        h = QHBoxLayout()
        h.addWidget(PopButton("Đính kèm tệp…", "plus", "soft", on=self._add))
        h.addWidget(PopButton("Lưu ra ngoài…", "save", "soft", on=self._out))
        h.addWidget(PopButton("Xoá", "trash", "soft", on=self._del))
        h.addStretch()
        self.body.addLayout(h)
        self.foot.itemAt(1).widget().hide()
        self._load()

    def _load(self):
        self.l.clear()
        for n in self.doc.d.embfile_names():
            i = self.doc.d.embfile_info(n)
            it = QListWidgetItem(icons.icon("attach", 18), f"{i.get('ufilename') or i.get('filename') or n}   ({i.get('size', i.get('length', 0)) / 1024:.0f} KB)")
            it.setData(Qt.ItemDataRole.UserRole, n)
            self.l.addItem(it)

    def _add(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Đính kèm tệp", last_dir())
        if fs:
            self.doc.begin("Đính kèm")
            for f in fs:
                n = os.path.basename(f)
                k = n
                j = 2
                while k in self.doc.d.embfile_names():
                    k = f"{n} ({j})"
                    j += 1
                with open(f, "rb") as h:
                    self.doc.d.embfile_add(k, h.read(), filename=n, ufilename=n)
            self.doc.end([])
            self._load()

    def _out(self):
        it = self.l.currentItem()
        if it:
            n = it.data(Qt.ItemDataRole.UserRole)
            f, _ = QFileDialog.getSaveFileName(self, "Lưu tệp đính kèm", os.path.join(last_dir(), os.path.basename(n)))
            if f:
                with open(f, "wb") as h:
                    h.write(self.doc.d.embfile_get(n))

    def _del(self):
        it = self.l.currentItem()
        if it:
            self.doc.begin("Xoá đính kèm")
            self.doc.d.embfile_del(it.data(Qt.ItemDataRole.UserRole))
            self.doc.end([])
            self._load()


class ScrubDlg(Dlg):
    ITEMS = (("metadata", "Thông tin tác giả, tiêu đề, ngày tạo", True), ("attached_files", "Tệp đính kèm", True), ("javascript", "Mã lệnh nhúng (JavaScript)", True),
             ("thumbnails", "Ảnh thu nhỏ nhúng sẵn", True), ("notes", "Ghi chú, nét vẽ, con dấu", False), ("links", "Liên kết", False))

    def __init__(self, parent, doc):
        super().__init__(parent, "Xoá thông tin ẩn", "Nên làm trước khi gửi tệp cho người khác.", "Xoá", "eraser", 480)
        self.c = {}
        for k, t, on in self.ITEMS:
            self.c[k] = QCheckBox(t)
            self.c[k].setChecked(on)
            self.body.addWidget(self.c[k])

    def check(self):
        if not any(c.isChecked() for c in self.c.values()):
            return "Thầy chưa chọn mục nào."


class MarksDlg(Dlg):
    def __init__(self, parent):
        super().__init__(parent, "Tạo dấu trang tự động", "Dò các đề mục trong tệp để tạo mục lục ở cột trái.", "Tạo dấu trang", "bookmark", 500)
        self.a, self.b, self.c = QCheckBox("Theo tên mục: Chương, Phần, Bài, Chủ đề, Đề số…"), QCheckBox("Theo chữ lớn hơn chữ thường"), QCheckBox("Cả “Câu 1”, “Câu 2”… (mục con)")
        self.a.setChecked(True)
        self.b.setChecked(True)
        self.k = QCheckBox("Xoá dấu trang cũ")
        self.k.setChecked(True)
        for w in (self.a, self.b, self.c, self.k):
            self.body.addWidget(w)


class NewDlg(Dlg):
    PAPERS = [("Trang trắng", "blank"), ("Kẻ ngang", "line"), ("Ô li", "grid"), ("Chấm bi", "dot"), ("Phiếu trả lời trắc nghiệm", "quiz")]

    def __init__(self, parent):
        super().__init__(parent, "Tạo tệp PDF mới", "Trang trắng hoặc giấy mẫu để viết, phát cho học sinh.", "Tạo", "blank", 480)
        self.k, self.s, self.n, self.q = QComboBox(), QComboBox(), QSpinBox(), QSpinBox()
        for t, d in self.PAPERS:
            self.k.addItem(t, d)
        for t in ("A4", "A5", "A3", "Slide 16:9"):
            self.s.addItem(t, overlay.SIZES[t])
        self.n.setRange(1, 200)
        self.q.setRange(10, 100)
        self.q.setValue(40)
        self.row("Mẫu giấy:", self.k)
        self.row("Khổ:", self.s)
        self.row("Số trang:", self.n)
        self.ql = QLabel("câu (dùng cho phiếu trắc nghiệm)")
        self.row("Số câu:", self.q, self.ql)
