"""In ấn: bố trí trang (n trang/tờ, sách gấp…) rồi giao thẳng cho máy in qua CUPS — không phải chờ."""
import os
import re
import subprocess
import tempfile
import pymupdf as fitz
from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QLabel, QComboBox, QSpinBox, QCheckBox, QRadioButton,
                               QLineEdit, QSlider, QWidget, QButtonGroup, QFileDialog, QMessageBox, QScrollArea)
from . import theme, ops, nen
from .theme import PopButton
from .progress import Banner, run_task

PAPER = {"A4": (595.28, 841.89), "A5": (419.53, 595.28), "A3": (841.89, 1190.55), "Letter": (612, 792), "B5": (498.9, 708.66)}
LAYOUT = {2: (1, 2), 3: (1, 3), 4: (2, 2), 6: (2, 3), 8: (2, 4), 9: (3, 3), 16: (4, 4)}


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


def draw_sheet(dst, src, sh, o):
    W, H = sheet_size(src, sh, o)
    pg = dst.new_page(-1, width=W, height=H)
    if o["mode"] == "fit":
        i = sh[0]
        if i is None:
            return pg
        r = src[i].rect
        m = 0 if o["scale"] in ("real",) else 10
        rot = 0
        if o["autorot"] and (r.width > r.height) != (W > H):
            rot = 90
            r = fitz.Rect(0, 0, r.height, r.width)
        if o["scale"] == "real":
            k = 1
        elif o["scale"] == "custom":
            k = o["pct"] / 100
        else:
            k = min((W - 2 * m) / r.width, (H - 2 * m) / r.height)
            if o["scale"] == "shrink":
                k = min(1, k)
        w, h = r.width * k, r.height * k
        x, y = ((W - w) / 2, (H - h) / 2) if o["center"] else (m, m)
        pg.show_pdf_page(fitz.Rect(x, y, x + w, y + h), src, i, rotate=rot)
        return pg
    if o["mode"] == "booklet":
        rows, cols = 1, 2
    else:
        rows, cols = LAYOUT[o["nup"]]
        if rows != cols and (W < H) and cols > rows:
            rows, cols = cols, rows
    m, g = 12, 6 if o["mode"] == "nup" else 0
    cw, ch = (W - 2 * m - (cols - 1) * g) / cols, (H - 2 * m - (rows - 1) * g) / rows
    for k, i in enumerate(sh):
        if i is None:
            continue
        r, c = (divmod(k, cols) if o["order"] == 0 else divmod(k, rows)[::-1])
        box = fitz.Rect(m + c * (cw + g), m + r * (ch + g), m + c * (cw + g) + cw, m + r * (ch + g) + ch)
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
        self.setWindowTitle("In tài liệu")
        self.resize(1000, 680)
        st = QSettings("PDF-HT", "PDF-HT")
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 16, 16, 14)
        v.addWidget(Banner("In tài liệu", f"{doc.title} — {len(doc)} trang"))
        g = QGroupBox("Máy in")
        gl = QHBoxLayout(g)
        self.pr = QComboBox()
        ps, d = printers()
        for q, name in ps:
            self.pr.addItem(name, q)
        want = st.value("printer") or d
        k = self.pr.findData(want)
        self.pr.setCurrentIndex(max(0, k))
        if not ps:
            self.pr.addItem("(Chưa có máy in nào)", None)
        self.copies = QSpinBox()
        self.copies.setRange(1, 999)
        self.collate = QCheckBox("Đối chiếu bộ")
        self.collate.setChecked(True)
        gl.addWidget(QLabel("Tên:"))
        gl.addWidget(self.pr, 1)
        gl.addWidget(PopButton("Thuộc tính…", None, "soft", on=self._props))
        gl.addWidget(QLabel("Số bản:"))
        gl.addWidget(self.copies)
        gl.addWidget(self.collate)
        v.addWidget(g)
        h = QHBoxLayout()
        v.addLayout(h, 1)
        # xem trước
        pv = QGroupBox("Xem trước")
        pl = QVBoxLayout(pv)
        self.info = QLabel()
        self.info.setStyleSheet(f"color:{theme.MUTED}; font-size:12px;")
        pl.addWidget(self.info)
        self.img = QLabel()
        self.img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img.setMinimumSize(330, 330)
        self.img.setStyleSheet("background:#EBDCE0; border-radius:12px;")
        pl.addWidget(self.img, 1)
        sl = QHBoxLayout()
        self.sl = QSlider(Qt.Orientation.Horizontal)
        sl.addWidget(PopButton("", "prev", "icon", on=lambda: self.sl.setValue(self.sl.value() - 1)))
        sl.addWidget(self.sl, 1)
        sl.addWidget(PopButton("", "next", "icon", on=lambda: self.sl.setValue(self.sl.value() + 1)))
        pl.addLayout(sl)
        self.cnt = QLabel()
        self.cnt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pl.addWidget(self.cnt)
        h.addWidget(pv, 5)
        # giữa
        mid = QVBoxLayout()
        g = QGroupBox("Phạm vi in")
        gl = QGridLayout(g)
        self.r_cur, self.r_all, self.r_rng = QRadioButton(f"Trang hiện tại ({cur + 1})"), QRadioButton(f"Tất cả ({len(doc)} trang)"), QRadioButton("Các trang:")
        self.r_all.setChecked(True)
        self.rng = QLineEdit(f"1-{len(doc)}")
        self.rng.textEdited.connect(lambda: self.r_rng.setChecked(True))
        self.subset = QComboBox()
        self.subset.addItems(["Mọi trang trong phạm vi", "Chỉ trang lẻ", "Chỉ trang chẵn"])
        self.rev = QCheckBox("Đảo ngược thứ tự trang")
        gl.addWidget(self.r_cur, 0, 0, 1, 2)
        gl.addWidget(self.r_all, 1, 0, 1, 2)
        gl.addWidget(self.r_rng, 2, 0)
        gl.addWidget(self.rng, 2, 1)
        gl.addWidget(QLabel("Tập con:"), 3, 0)
        gl.addWidget(self.subset, 3, 1)
        gl.addWidget(self.rev, 4, 0, 1, 2)
        mid.addWidget(g)
        g = QGroupBox("Cách in trang")
        gl = QVBoxLayout(g)
        tb = QHBoxLayout()
        self.mode = "fit"
        self.mb = {}
        for key, t in (("fit", "Co giãn"), ("nup", "Nhiều trang/tờ"), ("booklet", "Sách gấp")):
            b = PopButton(t, None, "soft", checkable=True, on=lambda key=key: self._mode(key))
            tb.addWidget(b)
            self.mb[key] = b
        gl.addLayout(tb)
        self.w_fit, self.w_nup, self.w_book = QWidget(), QWidget(), QWidget()
        fl = QGridLayout(self.w_fit)
        fl.setContentsMargins(0, 0, 0, 0)
        self.scale = QComboBox()
        for t, d_ in (("Vừa khổ giấy", "fit"), ("Thu nhỏ trang quá khổ", "shrink"), ("Kích thước thực (100%)", "real"), ("Tự chọn tỉ lệ", "custom")):
            self.scale.addItem(t, d_)
        self.pct = QSpinBox()
        self.pct.setRange(10, 400)
        self.pct.setValue(100)
        self.pct.setSuffix(" %")
        fl.addWidget(QLabel("Tỉ lệ:"), 0, 0)
        fl.addWidget(self.scale, 0, 1)
        fl.addWidget(self.pct, 0, 2)
        nl = QGridLayout(self.w_nup)
        nl.setContentsMargins(0, 0, 0, 0)
        self.nup = QComboBox()
        for x in LAYOUT:
            self.nup.addItem(str(x), x)
        self.order = QComboBox()
        self.order.addItems(["Ngang (trái → phải)", "Dọc (trên → dưới)"])
        self.border = QCheckBox("In viền quanh mỗi trang")
        nl.addWidget(QLabel("Số trang mỗi tờ:"), 0, 0)
        nl.addWidget(self.nup, 0, 1)
        nl.addWidget(QLabel("Thứ tự:"), 1, 0)
        nl.addWidget(self.order, 1, 1)
        nl.addWidget(self.border, 2, 0, 1, 2)
        bl = QVBoxLayout(self.w_book)
        bl.setContentsMargins(0, 0, 0, 0)
        lb = QLabel("In 2 mặt rồi gấp đôi xấp giấy là thành sách. Tự bật “In hai mặt – lật cạnh ngắn”.")
        lb.setWordWrap(True)
        bl.addWidget(lb)
        for w in (self.w_fit, self.w_nup, self.w_book):
            gl.addWidget(w)
        gl.addStretch()
        mid.addWidget(g, 1)
        h.addLayout(mid, 4)
        # phải
        rt = QVBoxLayout()
        g = QGroupBox("Giấy")
        gl = QGridLayout(g)
        self.paper = QComboBox()
        self.paper.addItems(list(PAPER))
        self.orient = QComboBox()
        for t, d_ in (("Tự động", "a"), ("Dọc", "p"), ("Ngang", "l")):
            self.orient.addItem(t, d_)
        self.duplex = QCheckBox("In hai mặt")
        self.flip = QComboBox()
        self.flip.addItems(["Lật theo cạnh dài", "Lật theo cạnh ngắn"])
        self.autorot, self.center = QCheckBox("Tự xoay trang cho vừa giấy"), QCheckBox("Tự căn giữa")
        self.autorot.setChecked(True)
        self.center.setChecked(True)
        gl.addWidget(QLabel("Khổ:"), 0, 0)
        gl.addWidget(self.paper, 0, 1)
        gl.addWidget(QLabel("Hướng:"), 1, 0)
        gl.addWidget(self.orient, 1, 1)
        for k, w in enumerate((self.duplex, self.flip, self.autorot, self.center)):
            gl.addWidget(w, 2 + k, 0, 1, 2)
        rt.addWidget(g)
        g = QGroupBox("Kiểu bản in")
        gl = QVBoxLayout(g)
        self.kind = QComboBox()
        for t, d_ in (("Văn bản đen trắng", "bw"), ("Tài liệu chụp / scan (làm trắng nền)", "scan"), ("In màu", "color")):
            self.kind.addItem(t, d_)
        gl.addWidget(self.kind)
        rt.addWidget(g)
        g = QGroupBox("In gì")
        gl = QVBoxLayout(g)
        self.what = QComboBox()
        self.what.addItems(["Tài liệu và chú thích, nét vẽ", "Chỉ tài liệu"])
        gl.addWidget(self.what)
        rt.addWidget(g)
        rt.addStretch()
        h.addLayout(rt, 4)
        b = QHBoxLayout()
        b.addWidget(PopButton("Lưu thành tệp PDF", "save", "soft", on=self.save_pdf))
        b.addWidget(PopButton("Mở bằng Xem trước", "default", "soft", "Dùng hộp thoại in của macOS", on=self.to_preview))
        b.addStretch()
        b.addWidget(PopButton("Huỷ", None, "soft", on=self.reject))
        self.b_print = PopButton("In ngay", "print", "primary", on=self.do_print)
        self.b_print.setEnabled(bool(ps))
        b.addWidget(self.b_print)
        v.addLayout(b)
        self.tm = QTimer(self)
        self.tm.setSingleShot(True)
        self.tm.timeout.connect(self._preview)
        for w in (self.subset, self.scale, self.nup, self.order, self.paper, self.orient, self.kind, self.what, self.flip):
            w.currentIndexChanged.connect(self._ch)
        for w in (self.r_cur, self.r_all, self.r_rng, self.rev, self.border, self.autorot, self.center, self.duplex):
            w.toggled.connect(self._ch)
        self.rng.textChanged.connect(self._ch)
        self.pct.valueChanged.connect(self._ch)
        self.sl.valueChanged.connect(lambda *_: self.tm.start(20))
        self._mode("fit")
        if nen.WIN:                     # lấy sẵn lựa chọn hai mặt đã đặt trong Thuộc tính của máy in
            self.pr.currentIndexChanged.connect(self._from_driver)
            self._from_driver()

    def _mode(self, m):
        was, self.mode = self.mode, m
        for k, b in self.mb.items():
            b.setChecked(k == m)
        self.w_fit.setVisible(m == "fit")
        self.w_nup.setVisible(m == "nup")
        self.w_book.setVisible(m == "booklet")
        if m == "booklet" and was != m:
            self._dup0 = (self.duplex.isChecked(), self.flip.currentIndex())
            self.duplex.setChecked(True)
            self.flip.setCurrentIndex(1)
        elif was == "booklet":
            self.duplex.setChecked(self._dup0[0])
            self.flip.setCurrentIndex(self._dup0[1])
        self._ch()

    def opts(self):
        return dict(mode=self.mode, nup=self.nup.currentData(), order=self.order.currentIndex(), border=self.border.isChecked(),
                    paper=self.paper.currentText(), orient=self.orient.currentData(), subset=self.subset.currentIndex(), reverse=self.rev.isChecked(),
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
        self.pct.setVisible(self.scale.currentData() == "custom")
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
                         + (f"  —  {(len(sh) + 1) // 2} tờ giấy" if self.duplex.isChecked() else ""))
        d = fitz.open()
        pg = draw_sheet(d, self.src, sh[k], o)
        W, H = pg.rect.width, pg.rect.height
        self.info.setText(f"Giấy {o['paper']}: {W / 72 * 2.54:.1f} × {H / 72 * 2.54:.1f} cm")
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
        return (pg == sorted(set(pg)) and o["mode"] == "fit" and o["scale"] in ("fit", "shrink") and o["kind"] != "scan" and o["subset"] == 0 and o["orient"] == "a"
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
