"""In ấn: bố trí trang (n trang/tờ, sách gấp…) rồi giao thẳng cho máy in qua CUPS — không phải chờ."""
import os
import re
import subprocess
import tempfile
import pymupdf as fitz
from PySide6.QtCore import Qt, QTimer, QSettings, Signal, QRectF, QPointF
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QLabel, QComboBox, QSpinBox, QCheckBox, QRadioButton,
                               QLineEdit, QSlider, QWidget, QButtonGroup, QDoubleSpinBox, QFrame, QFileDialog, QMessageBox, QScrollArea)
from . import theme, ops, nen
from .theme import PopButton
from .progress import run_task

PAPER = {"A4": (595.28, 841.89), "A5": (419.53, 595.28), "A3": (841.89, 1190.55), "Letter": (612, 792), "B5": (498.9, 708.66)}
LAYOUT = {2: (1, 2), 3: (1, 3), 4: (2, 2), 6: (2, 3), 8: (2, 4), 9: (3, 3), 16: (4, 4)}


LE = (10.0, 10.0, 10.0, 10.0)        # lề giấy mặc định: trái, trên, phải, dưới (điểm)


def printers():
    """[(mã hàng đợi, tên dễ đọc)], mặc định. Không dựa vào chữ của lpstat vì nó đổi theo ngôn ngữ máy."""
    if nen.WIN:
        from PySide6.QtPrintSupport import QPrinterInfo
        return [[n, n] for n in QPrinterInfo.availablePrinterNames()], QPrinterInfo.defaultPrinterName() or None
    def run(*a):
        return subprocess.run(a, capture_output=True, text=True, timeout=4).stdout
    out, d = [], None
    try:
        for q in run("lpstat", "-e").split():
            m = re.search(r"printer-info=('[^']*'|\S+)", run("lpoptions", "-p", q))
            out.append([q, m.group(1).strip("'") if m else q.replace("_", " ")])
        t = run("lpstat", "-d")
        d = t.split(":")[-1].strip() if ":" in t else None
    except Exception:
        pass
    return out, d


def sheets(n_pages_list, o):
    """Danh sách tờ; mỗi tờ là list chỉ số trang (None = trống)."""
    pg = list(n_pages_list)
    if o["subset"] == 1:
        pg = pg[0::2]
    elif o["subset"] == 2:
        pg = pg[1::2]
    if o["mode"] == "booklet":
        while len(pg) % 4:
            pg.append(None)
        out = []
        L = len(pg)
        for k in range(L // 2):
            a, b = L - 1 - k, k
            out.append([pg[a], pg[b]] if k % 2 == 0 else [pg[b], pg[a]])
    else:
        per = o["nup"] if o["mode"] == "nup" else 1
        out = [pg[i:i + per] for i in range(0, len(pg), per)]
    if o["reverse"]:
        out.reverse()
    return out


def sheet_size(src, sh, o):
    w, h = PAPER[o["paper"]]
    ls = o["orient"] == "l"
    if o["orient"] == "a":
        i = next((x for x in sh if x is not None), None)
        if o["mode"] == "fit":
            ls = i is not None and src[i].rect.width > src[i].rect.height
        else:
            port = i is None or src[i].rect.width <= src[i].rect.height
            per = 2 if o["mode"] == "booklet" else o["nup"]
            ls = (per in (2, 3, 6, 8)) == port
    if o["mode"] == "booklet":
        ls = True
    return (h, w) if ls else (w, h)


def khung_in(W, H, o):
    """Phần giấy nằm trong lề: (trái, trên, rộng, cao)."""
    l, t, r, b = o.get("le") or LE
    l, r = (l, r) if l + r < W - 30 else (0, 0)
    t, b = (t, b) if t + b < H - 30 else (0, 0)
    return l, t, W - l - r, H - t - b


def ti_le(r, W, H, o):
    """(tỉ lệ phóng, có xoay trang?) khi in mỗi tờ một trang."""
    xoay = o["autorot"] and (r.width > r.height) != (W > H)
    w, h = (r.height, r.width) if xoay else (r.width, r.height)
    if o["scale"] == "real":
        return 1, xoay
    if o["scale"] == "custom":
        return o["pct"] / 100, xoay
    _, _, a, b = khung_in(W, H, o)
    k = min(a / w, b / h)
    return (min(1, k) if o["scale"] == "shrink" else k), xoay


def draw_sheet(dst, src, sh, o):
    W, H = sheet_size(src, sh, o)
    pg = dst.new_page(-1, width=W, height=H)
    X, Y, A, B = khung_in(W, H, o)
    if o["mode"] == "fit":
        i = sh[0]
        if i is None:
            return pg
        r = src[i].rect
        k, xoay = ti_le(r, W, H, o)
        w, h = (r.height * k, r.width * k) if xoay else (r.width * k, r.height * k)
        if o["scale"] == "real":                    # đúng cỡ thật: canh theo cả tờ giấy
            X, Y, A, B = 0, 0, W, H
        x, y = (X + (A - w) / 2, Y + (B - h) / 2) if o["center"] else (X, Y)
        pg.show_pdf_page(fitz.Rect(x, y, x + w, y + h), src, i, rotate=90 if xoay else 0)
        return pg
    if o["mode"] == "booklet":
        rows, cols = 1, 2
    else:
        rows, cols = LAYOUT[o["nup"]]
        if rows != cols and (W < H) and cols > rows:
            rows, cols = cols, rows
    g = 6 if o["mode"] == "nup" else 0
    cw, ch = (A - (cols - 1) * g) / cols, (B - (rows - 1) * g) / rows
    for k, i in enumerate(sh):
        if i is None:
            continue
        r, c = (divmod(k, cols) if o["order"] == 0 else divmod(k, rows)[::-1])
        box = fitz.Rect(X + c * (cw + g), Y + r * (ch + g), X + c * (cw + g) + cw, Y + r * (ch + g) + ch)
        s = src[i].rect
        rot = 90 if o["autorot"] and (s.width > s.height) != (cw > ch) and o["mode"] == "nup" else 0
        sw, shh = (s.height, s.width) if rot else (s.width, s.height)
        kk = min(cw / sw, ch / shh)
        w, h = sw * kk, shh * kk
        t = fitz.Rect(box.x0 + (cw - w) / 2, box.y0 + (ch - h) / 2, box.x0 + (cw + w) / 2, box.y0 + (ch + h) / 2)
        pg.show_pdf_page(t, src, i, rotate=rot)
        if o["border"]:
            pg.draw_rect(t, color=(.45, .45, .45), width=.6)
    return pg


def whiten(img_pix):
    """Tài liệu chụp/scan: làm trắng nền, đậm chữ."""
    import cv2
    import numpy as np
    a = np.frombuffer(img_pix.samples, np.uint8).reshape(img_pix.height, img_pix.stride)[:, :img_pix.width]
    bg = cv2.medianBlur(cv2.dilate(a, np.ones((9, 9), np.uint8)), 41)
    n = cv2.divide(a, bg, scale=255)
    n = np.clip((n.astype(np.float32) - 90) * (255 / 140), 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".png", n)
    return buf.tobytes()


def impose(data, pages, o, annots=True):
    """Generator → trả về fitz doc đã bố trí."""
    src = fitz.open(stream=data, filetype="pdf")
    if not annots:
        for i in pages:
            pg = src[i]
            for a in list(pg.annots() or []):
                pg.delete_annot(a)
    else:
        try:
            src.bake(annots=True, widgets=True)      # show_pdf_page không mang theo chú thích
        except Exception:
            pass
    sh = sheets(pages, o)
    n = len(sh)
    out = fitz.open()
    for k, s in enumerate(sh):
        yield k, n, f"Đang dàn tờ {k + 1}/{n}"
        draw_sheet(out, src, s, o)
        if o["kind"] == "scan":
            pg = out[k]
            png = whiten(pg.get_pixmap(dpi=200, colorspace=fitz.csGRAY))
            r = pg.rect
            out.delete_page(k)
            out.new_page(k, width=r.width, height=r.height).insert_image(fitz.Rect(0, 0, r.width, r.height), stream=png)
        elif o["kind"] == "bw" and o.get("gray_pdf"):
            try:
                out[k].recolor(1)
            except Exception:
                pass
    return out


class Chon(QWidget):
    """Nhóm nút tròn để tích chọn một mục; dùng như QComboBox nhưng thấy hết các lựa chọn."""
    currentIndexChanged = Signal(int)

    def __init__(self, items, cols=1, parent=None):
        super().__init__(parent)
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setHorizontalSpacing(16)
        self.g.setVerticalSpacing(7)
        self.nhom = QButtonGroup(self)
        self.data = []
        for k, (t, d) in enumerate(items):
            b = QRadioButton(t)
            self.nhom.addButton(b, k)
            self.g.addWidget(b, k // cols, k % cols)
            self.data.append(d)
        self.g.setColumnStretch(cols, 1)
        self.nhom.button(0).setChecked(True)
        self.nhom.idToggled.connect(lambda k, on: on and self.currentIndexChanged.emit(k))

    def nut(self, k):
        return self.nhom.button(k)

    def currentIndex(self):
        return self.nhom.checkedId()

    def currentData(self):
        return self.data[self.currentIndex()]

    def setCurrentIndex(self, k):
        self.nhom.button(k).setChecked(True)

    def dat(self, d):
        self.setCurrentIndex(self.data.index(d))


class TrangGiay(QDialog):
    """Thiết lập trang: khổ giấy, hướng giấy, bốn lề."""

    def __init__(self, parent, kho, huong, le):
        super().__init__(parent)
        self.setWindowTitle("Thiết lập trang")
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 16, 16, 14)
        h = QHBoxLayout()
        v.addLayout(h)
        g = QGroupBox("Giấy và lề")
        gl = QGridLayout(g)
        gl.setVerticalSpacing(10)
        self.huong = Chon((("Tự động", "a"), ("Dọc", "p"), ("Ngang", "l")), 3)
        self.huong.dat(huong)
        self.kho = QComboBox()
        for t, (a, b) in PAPER.items():
            self.kho.addItem(f"{t}  ({a / 72 * 2.54:.1f} × {b / 72 * 2.54:.1f} cm)".replace(".", ","), t)
        self.kho.setCurrentIndex(self.kho.findData(kho))
        gl.addWidget(QLabel("Hướng giấy:"), 0, 0)
        gl.addWidget(self.huong, 0, 1)
        gl.addWidget(QLabel("Khổ giấy:"), 1, 0)
        gl.addWidget(self.kho, 1, 1)
        self.o = []
        for k, t in enumerate(("Lề trái:", "Lề trên:", "Lề phải:", "Lề dưới:")):
            x = QDoubleSpinBox()
            x.setRange(0, 6)
            x.setSingleStep(.1)
            x.setDecimals(2)
            x.setSuffix(" cm")
            x.setValue(le[k] / 72 * 2.54)
            x.valueChanged.connect(self._ve)
            self.o.append(x)
        for h_, k in enumerate((0, 2, 1, 3)):
            gl.addWidget(QLabel(("Lề trái:", "Lề trên:", "Lề phải:", "Lề dưới:")[k]), 2 + h_, 0)
            gl.addWidget(self.o[k], 2 + h_, 1)
        gl.setRowStretch(6, 1)
        h.addWidget(g, 1)
        g = QGroupBox("Xem trước")
        gl = QVBoxLayout(g)
        self.img = QLabel()
        self.img.setFixedSize(230, 270)
        self.img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gl.addWidget(self.img)
        h.addWidget(g)
        b = QHBoxLayout()
        b.addWidget(PopButton("Về mặc định", "undo", "soft", on=self._goc))
        b.addStretch()
        b.addWidget(PopButton("Huỷ", None, "soft", on=self.reject))
        b.addWidget(PopButton("Đồng ý", "check", "primary", on=self.accept))
        v.addLayout(b)
        self.huong.currentIndexChanged.connect(self._ve)
        self.kho.currentIndexChanged.connect(self._ve)
        self._ve()

    def _goc(self):
        for x, a in zip(self.o, LE):
            x.setValue(a / 72 * 2.54)
        self.kho.setCurrentIndex(0)
        self.huong.setCurrentIndex(0)

    def le(self):
        """Lề theo điểm. Ô nào chưa sửa (làm tròn 2 số lẻ vẫn bằng mặc định) thì giữ đúng mặc định."""
        return tuple(m if abs(x.value() - round(m / 72 * 2.54, 2)) < .001 else x.value() / 2.54 * 72 for x, m in zip(self.o, LE))

    def _ve(self, *_):
        W, H = PAPER[self.kho.currentData()]
        if self.huong.currentData() == "l":
            W, H = H, W
        px = QPixmap(460, 540)
        px.setDevicePixelRatio(2)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = min(180 / W, 220 / H)
        r = QRectF(0, 0, W * s, H * s)
        r.moveCenter(QPointF(122, 142))
        p.setPen(QPen(QColor(theme.BUR), 1.3))
        p.setBrush(QColor("#fff"))
        p.drawRect(r)
        x, y, a, b = khung_in(W, H, dict(le=self.le()))
        p.setPen(QPen(QColor(theme.ROSE), 1, Qt.PenStyle.DashLine))
        p.drawRect(QRectF(r.x() + x * s, r.y() + y * s, a * s, b * s))
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(r.x(), r.y() - 22, r.width(), 18), Qt.AlignmentFlag.AlignCenter, f"{W / 72 * 2.54:.1f} cm".replace(".", ","))
        p.translate(r.x() - 12, r.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-60, -9, 120, 18), Qt.AlignmentFlag.AlignCenter, f"{H / 72 * 2.54:.1f} cm".replace(".", ","))
        p.end()
        self.img.setPixmap(px)


class PrintDialog(QDialog):
    def __init__(self, parent, doc, cur):
        super().__init__(parent)
        self.doc, self.cur = doc, cur
        self.data = doc.snap()
        self.src = fitz.open(stream=self.data, filetype="pdf")
        try:
            self.src.bake(annots=True, widgets=True)
        except Exception:
            pass
        self.setWindowTitle(f"In — {doc.title}")
        self.st = st = QSettings("PDF-HT", "PDF-HT")
        try:
            self.le = tuple(float(x) for x in st.value("in_le") or LE)
            assert len(self.le) == 4
        except Exception:
            self.le = LE
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 8, 14, 12)
        v.setSpacing(10)
        ngang = QHBoxLayout()
        ngang.setSpacing(12)
        v.addLayout(ngang, 1)
        trai = QWidget()
        cuon = QScrollArea()                        # màn hình thấp thì cuộn được, không mất nút
        cuon.setWidgetResizable(True)
        cuon.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        cuon.setWidget(trai)
        trai.setObjectName("trai")
        trai.setStyleSheet("#trai{background:transparent;}")
        ngang.addWidget(cuon, 1)
        L = QGridLayout(trai)
        L.setContentsMargins(0, 0, 4, 0)
        L.setHorizontalSpacing(12)
        L.setVerticalSpacing(4)
        # ---- máy in
        g = QGroupBox("Máy in")
        gl = QGridLayout(g)
        self.pr = QComboBox()
        self.pr.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.pr.setMinimumContentsLength(16)
        ps, d = printers()
        for q, name in ps:
            self.pr.addItem(name, q)
        self.pr.setCurrentIndex(max(0, self.pr.findData(st.value("printer") or d)))
        if not ps:
            self.pr.addItem("(Chưa có máy in nào)", None)
        self.copies = QSpinBox()
        self.copies.setRange(1, 999)
        self.copies.setMinimumWidth(80)
        self.collate = QCheckBox("In xong từng bộ")
        self.collate.setToolTip("1, 2, 3 rồi lại 1, 2, 3. Bỏ tích thì in 1, 1 rồi 2, 2 rồi 3, 3.")
        self.collate.setChecked(True)
        gl.addWidget(QLabel("Tên:"), 0, 0)
        gl.addWidget(self.pr, 0, 1, 1, 3)
        gl.addWidget(PopButton("Thuộc tính…", None, "soft", on=self._props), 0, 4)
        gl.addWidget(QLabel("Số bản:"), 1, 0)
        gl.addWidget(self.copies, 1, 1)
        gl.addWidget(self.collate, 1, 2)
        gl.setColumnStretch(3, 1)
        L.addWidget(g, 0, 0, 1, 2)
        # ---- phạm vi
        g = QGroupBox("Phạm vi in")
        gl = QGridLayout(g)
        gl.setVerticalSpacing(7)
        self.r_all, self.r_cur, self.r_rng = QRadioButton(f"Tất cả ({len(doc)} trang)"), QRadioButton(f"Trang hiện tại ({cur + 1})"), QRadioButton("Các trang:")
        self.r_all.setChecked(True)
        self.rng = QLineEdit(f"1-{len(doc)}")
        self.rng.setMinimumWidth(90)
        self.rng.setToolTip("Ví dụ: 1,5-9,12")
        self.rng.textEdited.connect(lambda: self.r_rng.setChecked(True))
        self.subset = QComboBox()
        self.subset.addItems(["Mọi trang trong phạm vi", "Chỉ trang lẻ", "Chỉ trang chẵn"])
        self.rev = QCheckBox("Đảo ngược thứ tự trang")
        vd = QLabel("Ví dụ: 1,5-9,12")
        vd.setStyleSheet(f"color:{theme.MUTED}; font-size:12px;")
        gl.addWidget(self.r_all, 0, 0, 1, 2)
        gl.addWidget(self.r_cur, 1, 0, 1, 2)
        gl.addWidget(self.r_rng, 2, 0)
        gl.addWidget(self.rng, 2, 1)
        gl.addWidget(vd, 3, 1)
        gl.addWidget(QLabel("Tập con:"), 4, 0)
        gl.addWidget(self.subset, 4, 1)
        gl.addWidget(self.rev, 5, 0, 1, 2)
        gl.setColumnStretch(1, 1)
        gl.setRowStretch(6, 1)
        L.addWidget(g, 1, 0)
        # ---- hai mặt, xoay, căn
        g = QGroupBox("Mặt giấy")
        gl = QVBoxLayout(g)
        gl.setSpacing(8)
        self.duplex = QCheckBox("In hai mặt")
        self.flip = Chon((("Lật theo cạnh dài", 0), ("Lật theo cạnh ngắn", 1)))
        self.flip.g.setContentsMargins(26, 0, 0, 0)
        self.autorot, self.center = QCheckBox("Tự xoay trang cho vừa giấy"), QCheckBox("Tự căn giữa")
        self.autorot.setChecked(True)
        self.center.setChecked(True)
        for w in (self.duplex, self.flip, self.autorot, self.center):
            gl.addWidget(w)
        gl.addStretch()
        L.addWidget(g, 1, 1)
        # ---- cách in trang
        g = QGroupBox("Cách in trang")
        gl = QVBoxLayout(g)
        gl.setSpacing(8)
        self.mode = "fit"
        self.cach = Chon((("Co giãn", "fit"), ("Nhiều trang mỗi tờ", "nup"), ("Sách gấp", "booklet")), 3)
        for k in range(3):
            self.cach.nut(k).setStyleSheet("font-weight:600;")
        gl.addWidget(self.cach)
        ke = QFrame()
        ke.setFixedHeight(1)
        ke.setStyleSheet(f"background:{theme.LINE};")
        gl.addWidget(ke)
        self.w_fit, self.w_nup, self.w_book = QWidget(), QWidget(), QWidget()
        fl = QGridLayout(self.w_fit)
        fl.setContentsMargins(0, 0, 0, 0)
        self.scale = Chon((("Vừa lề giấy", "fit"), ("Chỉ thu nhỏ trang quá khổ", "shrink"), ("Không co giãn (100%)", "real"), ("Tự chọn tỉ lệ:", "custom")))
        self.pct = QSpinBox()
        self.pct.setRange(10, 400)
        self.pct.setValue(100)
        self.pct.setSuffix(" %")
        self.pct.setMinimumWidth(84)
        self.scale.g.addWidget(self.pct, 3, 1)
        fl.addWidget(self.scale, 0, 0)
        nl = QGridLayout(self.w_nup)
        nl.setContentsMargins(0, 0, 0, 0)
        self.nup = QComboBox()
        for x in LAYOUT:
            self.nup.addItem(f"{x} trang", x)
        self.order = Chon((("Trái sang phải", 0), ("Trên xuống dưới", 1)), 2)
        self.border = QCheckBox("In viền quanh mỗi trang")
        nl.addWidget(QLabel("Mỗi tờ:"), 0, 0)
        nl.addWidget(self.nup, 0, 1)
        nl.addWidget(QLabel("Thứ tự:"), 1, 0)
        nl.addWidget(self.order, 1, 1)
        nl.addWidget(self.border, 2, 0, 1, 2)
        nl.setColumnStretch(1, 1)
        bl = QVBoxLayout(self.w_book)
        bl.setContentsMargins(0, 0, 0, 0)
        lb = QLabel("In hai mặt rồi gấp đôi xấp giấy là thành sách. PDF-HT tự bật “In hai mặt, lật theo cạnh ngắn”.")
        lb.setWordWrap(True)
        bl.addWidget(lb)
        for w in (self.w_fit, self.w_nup, self.w_book):
            gl.addWidget(w)
        gl.addStretch()
        L.addWidget(g, 2, 0, 3, 1)
        # ---- bên phải
        g = QGroupBox("Hướng giấy")
        gl = QVBoxLayout(g)
        self.orient = Chon((("Tự động", "a"), ("Dọc", "p"), ("Ngang", "l")), 3)
        gl.addWidget(self.orient)
        L.addWidget(g, 2, 1)
        g = QGroupBox("In gì")
        gl = QVBoxLayout(g)
        self.what = Chon((("Tài liệu và chú thích, nét vẽ", 0), ("Chỉ tài liệu", 1)))
        gl.addWidget(self.what)
        L.addWidget(g, 3, 1)
        g = QGroupBox("Kiểu bản in")
        gl = QVBoxLayout(g)
        self.kind = Chon((("Đen trắng", "bw"), ("Bản chụp / scan (làm trắng nền)", "scan"), ("In màu", "color")))
        gl.addWidget(self.kind)
        L.addWidget(g, 4, 1)
        L.setColumnStretch(0, 1)
        L.setColumnStretch(1, 1)
        L.setRowStretch(5, 1)
        # ---- xem trước
        pv = QGroupBox("Xem trước")
        pl = QVBoxLayout(pv)
        self.info = QLabel()
        self.info.setStyleSheet("font-size:12px;")
        self.info.setMinimumHeight(34)
        pl.addWidget(self.info)
        self.img = QLabel()
        self.img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img.setMinimumSize(270, 240)
        self.img.setStyleSheet("background:#EBDCE0; border-radius:12px;")
        pl.addWidget(self.img, 1)
        sl = QHBoxLayout()
        self.sl = QSlider(Qt.Orientation.Horizontal)
        self.sl.setMinimumWidth(60)
        sl.addWidget(PopButton("", "prev", "icon", "Tờ trước", on=lambda: self.sl.setValue(self.sl.value() - 1)))
        sl.addWidget(self.sl, 1)
        sl.addWidget(PopButton("", "next", "icon", "Tờ sau", on=lambda: self.sl.setValue(self.sl.value() + 1)))
        self.cnt = QLabel()
        sl.addWidget(self.cnt)
        pl.addLayout(sl)
        pv.setMinimumWidth(300)
        ngang.addWidget(pv, 1)
        # ---- nút
        b = QHBoxLayout()
        b.addWidget(PopButton("Thiết lập trang…", "blank", "soft", "Khổ giấy, hướng giấy, lề", on=self.thiet_lap))
        b.addWidget(PopButton("Lưu PDF", "save", "soft", "Lưu bản in thành tệp PDF", on=self.save_pdf))
        b.addWidget(PopButton("Mở bằng ứng dụng khác" if nen.WIN else "Mở bằng Xem trước", "default", "soft", "Mở bản in đã dàn trang bằng ứng dụng PDF mặc định" if nen.WIN else "Dùng hộp thoại in của macOS", on=self.to_preview))
        b.addStretch()
        b.addWidget(PopButton("Huỷ", None, "soft", on=self.reject))
        self.b_print = PopButton("In ngay", "print", "primary", on=self.do_print)
        self.b_print.setEnabled(bool(ps))
        b.addWidget(self.b_print)
        v.addLayout(b)
        self.paper = st.value("in_kho") if st.value("in_kho") in PAPER else "A4"
        self.tm = QTimer(self)
        self.tm.setSingleShot(True)
        self.tm.timeout.connect(self._preview)
        for w in (self.subset, self.scale, self.nup, self.order, self.orient, self.kind, self.what, self.flip):
            w.currentIndexChanged.connect(self._ch)
        for w in (self.r_cur, self.r_all, self.r_rng, self.rev, self.border, self.autorot, self.center, self.duplex):
            w.toggled.connect(self._ch)
        self.cach.currentIndexChanged.connect(lambda *_: self._mode(self.cach.currentData()))
        self.rng.textChanged.connect(self._ch)
        self.pct.valueChanged.connect(self._ch)
        self.sl.valueChanged.connect(lambda *_: self.tm.start(20))
        self._mode("fit")
        s = self.screen().availableGeometry()
        trai.setMinimumWidth(trai.minimumSizeHint().width())
        cuon.setMinimumWidth(min(trai.minimumWidth() + 14, s.width() - 380))
        cuon.setMinimumHeight(260)
        self.resize(min(1120, s.width() - 30), min(trai.sizeHint().height() + 96, s.height() - 60))
        if nen.WIN:                     # lấy sẵn lựa chọn hai mặt đã đặt trong Thuộc tính của máy in
            self.pr.currentIndexChanged.connect(self._from_driver)
            self._from_driver()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "tm"):
            self.tm.start(60)

    def thiet_lap(self):
        d = TrangGiay(self, self.paper, self.orient.currentData(), self.le)
        if d.exec():
            self.paper, self.le = d.kho.currentData(), d.le()
            self.st.setValue("in_le", [str(x) for x in self.le])
            self.st.setValue("in_kho", self.paper)
            self.orient.dat(d.huong.currentData())
            self._ch()

    def _mode(self, m):
        was, self.mode = self.mode, m
        if self.cach.currentData() != m:
            self.cach.blockSignals(True)
            self.cach.dat(m)
            self.cach.blockSignals(False)
        self.w_fit.setVisible(m == "fit")
        self.w_nup.setVisible(m == "nup")
        self.w_book.setVisible(m == "booklet")
        if m == "booklet" and was != m:
            self._dup0 = (self.duplex.isChecked(), self.flip.currentIndex())
            self.duplex.setChecked(True)
            self.flip.setCurrentIndex(1)
        elif was == "booklet" and was != m:
            self.duplex.setChecked(self._dup0[0])
            self.flip.setCurrentIndex(self._dup0[1])
        self._ch()

    def opts(self):
        return dict(mode=self.mode, nup=self.nup.currentData(), order=self.order.currentIndex(), border=self.border.isChecked(),
                    paper=self.paper, le=self.le, orient=self.orient.currentData(), subset=self.subset.currentIndex(), reverse=self.rev.isChecked(),
                    scale=self.scale.currentData(), pct=self.pct.value(), autorot=self.autorot.isChecked(), center=self.center.isChecked(),
                    kind=self.kind.currentData())

    def pages(self):
        n = len(self.src)
        if self.r_cur.isChecked():
            return [self.cur]
        if self.r_all.isChecked():
            return list(range(n))
        return ops.parse_ranges(self.rng.text(), n)

    def _ch(self, *_):
        self.pct.setEnabled(self.scale.currentData() == "custom")
        self.center.setEnabled(self.mode == "fit")
        self.autorot.setEnabled(self.mode != "booklet")
        self.flip.setEnabled(self.duplex.isChecked())
        self.tm.start(80)

    def _preview(self):
        try:
            o = self.opts()
            sh = sheets(self.pages(), o)
            if not sh:
                raise ValueError("Không có trang nào để in.")
        except ValueError as ex:
            self.info.setText(f"⚠️ {ex}")
            self.b_print.setEnabled(False)
            return
        self.b_print.setEnabled(self.pr.currentData() is not None)
        self.sl.setRange(0, len(sh) - 1)
        k = min(self.sl.value(), len(sh) - 1)
        self.cnt.setText(f"{'Mặt' if self.duplex.isChecked() else 'Tờ'} {k + 1} / {len(sh)}"
                         + (f" ({(len(sh) + 1) // 2} tờ)" if self.duplex.isChecked() else ""))
        d = fitz.open()
        pg = draw_sheet(d, self.src, sh[k], o)
        W, H = pg.rect.width, pg.rect.height
        cm = lambda a, b: f"{a / 72 * 2.54:.1f} × {b / 72 * 2.54:.1f} cm".replace(".", ",")
        t = f"Giấy {o['paper']}: <b>{cm(W, H)}</b>"
        i = next((x for x in sh[k] if x is not None), None)
        if i is not None:
            t += f"<br>Trang PDF: <b>{cm(self.src[i].rect.width, self.src[i].rect.height)}</b>"
            if o["mode"] == "fit":
                t = f"Tỉ lệ: <b>{100 * ti_le(self.src[i].rect, W, H, o)[0]:.4g}%</b> &nbsp;&nbsp; ".replace(".", ",") + t
        self.info.setText(t)
        s = min((self.img.width() - 24) / W, (self.img.height() - 24) / H) * 2
        pm = pg.get_pixmap(matrix=fitz.Matrix(s, s), colorspace=fitz.csRGB if o["kind"] == "color" else fitz.csGRAY)
        f = QImage.Format.Format_RGB888 if o["kind"] == "color" else QImage.Format.Format_Grayscale8
        px = QPixmap.fromImage(QImage(pm.samples, pm.width, pm.height, pm.stride, f).copy())
        px.setDevicePixelRatio(2)
        self.img.setPixmap(px)

    def _build(self, gray_pdf=False):
        o = self.opts()
        o["gray_pdf"] = gray_pdf
        ok, d = run_task(self, "Chuẩn bị bản in", impose(self.data, self.pages(), o, self.what.currentIndex() == 0), quiet=True)
        return d if ok else None

    def save_pdf(self):
        base = os.path.splitext(self.doc.path or os.path.expanduser("~/Documents/") + self.doc.title)[0]
        f, _ = QFileDialog.getSaveFileName(self, "Lưu thành tệp PDF", base + " - bản in.pdf", "PDF (*.pdf)")
        if not f:
            return
        d = self._build(True)
        if d:
            d.save(f, garbage=3, deflate=True)
            nen.reveal(f)

    def _from_driver(self, *_):
        if not self.pr.currentData() or self.mode == "booklet":
            return
        try:
            on, short = printer_duplex(self.pr.currentData())
        except Exception:
            return
        self.duplex.setChecked(on)
        if on:
            self.flip.setCurrentIndex(1 if short else 0)

    def _props(self):
        if nen.WIN:
            if self.pr.currentData():
                p = subprocess.Popen(["rundll32", "printui.dll,PrintUIEntry", "/e", "/n", self.pr.currentData()], creationflags=nen.NO_WIN)
                t = QTimer(self)                # đóng hộp Thuộc tính xong thì cập nhật lại ô "In hai mặt"
                t.timeout.connect(lambda: p.poll() is not None and (t.stop(), self._from_driver()))
                t.start(500)
        else:
            subprocess.Popen(["open", "x-apple.systempreferences:com.apple.Print-Scan-Settings.extension"])

    def to_preview(self):
        d = self._build()
        if d:
            f = os.path.join(tempfile.mkdtemp(prefix="pdfht_"), "Ban in PDF-HT.pdf")
            d.save(f, garbage=1)
            nen.open_file(f, "Preview")

    def simple(self, o):
        """Trường hợp in thẳng không cần dàn lại — nhanh nhất."""
        pg = self.pages()
        return (o["le"] == LE and o["center"] and o["autorot"] and pg == sorted(set(pg)) and o["mode"] == "fit" and o["scale"] in ("fit", "shrink") and o["kind"] != "scan" and o["subset"] == 0 and o["orient"] == "a"
                and self.what.currentIndex() == 0)

    def print_windows(self, o, pages):
        """Windows: vẽ từng tờ ra máy in qua Qt (không có lệnh lp)."""
        if self.simple(o):
            d = fitz.open(stream=self.data, filetype="pdf")
            d.select(pages[::-1] if o["reverse"] else pages)
        else:
            d = self._build()
            if not d:
                return
        ok, err = run_task(self, "Đang gửi tới máy in", draw_to_printer(d, self.pr.currentData(), dict(
            copies=self.copies.value(), collate=self.collate.isChecked(), duplex=self.duplex.isChecked(), short=self.flip.currentIndex() == 1,
            color=o["kind"] == "color", paper=o["paper"], title=self.doc.title, fit=o["mode"] == "fit")))
        if ok:
            QSettings("PDF-HT", "PDF-HT").setValue("printer", self.pr.currentData())
            self.accept()

    def lp_args(self, o, pages):
        a = ["lp", "-d", self.pr.currentData(), "-n", str(self.copies.value()), "-t", self.doc.title]
        a += ["-o", "collate=" + ("true" if self.collate.isChecked() else "false")]
        land = self.flip.currentIndex() == 1
        a += ["-o", "sides=" + (("two-sided-short-edge" if land else "two-sided-long-edge") if self.duplex.isChecked() else "one-sided")]
        a += ["-o", "media=" + {"B5": "iso_b5_176x250mm"}.get(o["paper"], o["paper"])]
        a += ["-o", "print-color-mode=" + ("color" if o["kind"] == "color" else "monochrome")]
        a += ["-o", "ColorModel=" + ("RGB" if o["kind"] == "color" else "Gray")]
        return a

    def do_print(self):
        o = self.opts()
        try:
            pages = self.pages()
        except ValueError as ex:
            QMessageBox.warning(self, "PDF-HT", str(ex))
            return
        if nen.WIN:
            return self.print_windows(o, pages)
        tmp = os.path.join(tempfile.mkdtemp(prefix="pdfht_"), "in.pdf")
        args = self.lp_args(o, pages)
        if self.simple(o):
            with open(tmp, "wb") as f:
                f.write(self.data)
            if len(pages) != len(self.src):
                args += ["-o", "page-ranges=" + ",".join(str(p + 1) for p in pages)]
            if o["reverse"]:
                args += ["-o", "outputorder=reverse"]
            args += ["-o", "fit-to-page"]
        else:
            d = self._build()
            if not d:
                return
            d.save(tmp, garbage=1)
        r = subprocess.run(args + [tmp], capture_output=True, text=True)
        if r.returncode:
            QMessageBox.warning(self, "PDF-HT", "Máy in báo lỗi:\n" + (r.stderr or r.stdout))
            return
        QSettings("PDF-HT", "PDF-HT").setValue("printer", self.pr.currentData())
        self.accept()


def printer_duplex(name):
    """(in hai mặt?, lật cạnh ngắn?) theo cài đặt sẵn của máy in (Windows)."""
    from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
    # QPrinter lấy đúng "Printing Preferences" của người dùng (QPrinterInfo chỉ thấy mặc định chung của máy in)
    m = QPrinter(QPrinterInfo.printerInfo(name), QPrinter.PrinterMode.HighResolution).duplex()
    if m == QPrinter.DuplexMode.DuplexAuto:
        m = QPrinter.DuplexMode.DuplexLongSide
    return m != QPrinter.DuplexMode.DuplexNone, m == QPrinter.DuplexMode.DuplexShortSide


def draw_to_printer(d, name, o, pr=None):
    """Vẽ các trang của d ra máy in (Windows). yield tiến độ.

    Hướng giấy chỉ đặt MỘT lần trước khi in: đổi hướng giữa chừng làm nhiều máy in (Brother, Canon…)
    tách mỗi trang ra một tờ, mất chế độ in hai mặt. Trang khác hướng thì xoay hình cho vừa."""
    from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
    from PySide6.QtGui import QPainter, QPageSize, QPageLayout, QTransform
    from PySide6.QtCore import QRectF, QMarginsF
    if pr is None:
        pr = QPrinter(QPrinterInfo.printerInfo(name), QPrinter.PrinterMode.HighResolution)
    pr.setDocName(o["title"])
    pr.setCopyCount(o["copies"])
    pr.setCollateCopies(o["collate"])
    pr.setColorMode(QPrinter.ColorMode.Color if o["color"] else QPrinter.ColorMode.GrayScale)
    ids = {"A4": QPageSize.PageSizeId.A4, "A5": QPageSize.PageSizeId.A5, "A3": QPageSize.PageSizeId.A3, "Letter": QPageSize.PageSizeId.Letter,
           "B5": QPageSize.PageSizeId.B5}
    pr.setPageSize(QPageSize(ids.get(o["paper"], QPageSize.PageSizeId.A4)))
    n = len(d)
    land = sum(d[k].rect.width > d[k].rect.height for k in range(n)) * 2 > n
    pr.setPageOrientation(QPageLayout.Orientation.Landscape if land else QPageLayout.Orientation.Portrait)
    pr.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Point)
    pr.setFullPage(True)
    # đặt hai mặt SAU khi đã chọn khổ và hướng giấy
    pr.setDuplex(QPrinter.DuplexMode.DuplexNone if not o["duplex"] else QPrinter.DuplexMode.DuplexShortSide if o["short"] else QPrinter.DuplexMode.DuplexLongSide)
    dpi = min(300, pr.resolution())
    p = None
    try:
        for k in range(n):
            yield k, n, f"Đang gửi trang {k + 1}/{n}"
            pg = d[k]
            if p is None:
                p = QPainter()
                if not p.begin(pr):
                    raise RuntimeError("Không mở được máy in “%s”." % name)
            else:
                pr.newPage()
            pm = pg.get_pixmap(dpi=dpi, alpha=False, colorspace=fitz.csRGB if o["color"] else fitz.csGRAY)
            im = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888 if o["color"] else QImage.Format.Format_Grayscale8)
            if (pm.width > pm.height) != land and pm.width != pm.height:
                im = im.transformed(QTransform().rotate(90))
            a = QRectF(p.viewport())
            s = min(a.width() / im.width(), a.height() / im.height())
            w, h = im.width() * s, im.height() * s
            p.drawImage(QRectF(a.x() + (a.width() - w) / 2, a.y() + (a.height() - h) / 2, w, h), im)
    finally:
        if p is not None:
            p.end()
    return True
