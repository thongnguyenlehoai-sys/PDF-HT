"""Các hộp thoại công cụ."""
import os
import re
import subprocess
import tempfile
import threading
import pymupdf as fitz
from PySide6.QtCore import Qt, QTimer, QSize, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPixmap, QPainter, QIcon
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QSpinBox, QComboBox, QCheckBox, QRadioButton,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFileDialog, QMessageBox, QGroupBox, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QScrollArea, QWidget, QColorDialog, QDoubleSpinBox)
from . import theme, ops, icons, fonts, nen
from .theme import PopButton
from .progress import Banner, run_task


class Dlg(QDialog):
    def __init__(self, parent, title, sub="", ok="Đồng ý", icon="check", w=520):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(w)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(16, 16, 16, 14)
        self.v.setSpacing(10)
        self.v.addWidget(Banner(title, sub))
        self.body = QVBoxLayout()
        self.body.setSpacing(9)
        self.v.addLayout(self.body, 1)
        h = QHBoxLayout()
        self.foot = h
        h.addStretch()
        h.addWidget(PopButton("Huỷ", None, "soft", on=self.reject))
        self.ok = PopButton(ok, icon, "primary", on=self._ok)
        self.ok.setDefault = lambda *_: None
        h.addWidget(self.ok)
        self.v.addLayout(h)

    def row(self, label, *ws):
        h = QHBoxLayout()
        if label:
            lb = QLabel(label)
            lb.setMinimumWidth(110)
            h.addWidget(lb)
        for w in ws:
            h.addWidget(w, 1 if isinstance(w, (QLineEdit, QComboBox)) else 0)
        if not any(isinstance(w, (QLineEdit, QComboBox)) for w in ws):
            h.addStretch()
        self.body.addLayout(h)
        return h

    def check(self):
        """Trả về chuỗi lỗi hoặc None."""

    def _ok(self):
        try:
            e = self.check()
        except ValueError as ex:
            e = str(ex)
        if e:
            QMessageBox.warning(self, "PDF-HT", e)
            return
        self.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._ok()
        else:
            super().keyPressEvent(e)


class RangePick(QWidget):
    """Chọn trang: hiện tại / tất cả / phạm vi."""

    def __init__(self, n, cur, sel=None, default="all"):
        super().__init__()
        self.n, self.cur, self.sel = n, cur, sel or []
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(18)
        self.a, self.c, self.r = QRadioButton(f"Tất cả {n} trang"), QRadioButton(f"Trang hiện tại ({cur + 1})"), QRadioButton("Các trang:")
        self.t = QLineEdit(to_ranges(self.sel) if len(self.sel) > 1 else f"1-{n}")
        self.t.setPlaceholderText("ví dụ: 1-3, 5, 8-")
        self.t.textEdited.connect(lambda: self.r.setChecked(True))
        g.addWidget(self.a, 0, 0)
        g.addWidget(self.c, 0, 1)
        g.addWidget(self.r, 1, 0)
        g.addWidget(self.t, 1, 1)
        (self.r if len(self.sel) > 1 or default == "range" else self.c if default == "cur" else self.a).setChecked(True)

    def pages(self):
        if self.a.isChecked():
            return list(range(self.n))
        if self.c.isChecked():
            return [self.cur]
        p = ops.parse_ranges(self.t.text(), self.n)
        if not p:
            raise ValueError("Thầy chưa nhập trang nào.")
        return p


def to_ranges(p):
    p = sorted(set(p))
    out, k = [], 0
    while k < len(p):
        j = k
        while j + 1 < len(p) and p[j + 1] == p[j] + 1:
            j += 1
        out.append(f"{p[k] + 1}-{p[j] + 1}" if j > k else str(p[k] + 1))
        k = j + 1
    return ", ".join(out)


class FileTable(QTableWidget):
    """Danh sách tệp, kéo thả từ Finder và kéo để sắp xếp."""

    def __init__(self, cols, exts):
        super().__init__(0, len(cols))
        self.exts = exts
        self.setHorizontalHeaderLabels(cols)
        self.verticalHeader().hide()
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for k in range(1, len(cols)):
            self.horizontalHeader().setSectionResizeMode(k, QHeaderView.ResizeMode.ResizeToContents)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setShowGrid(False)
        self.setAcceptDrops(True)
        self.setMinimumHeight(220)

    def add(self, files):
        for f in files:
            if os.path.isdir(f):
                self.add(sorted(os.path.join(f, x) for x in os.listdir(f)))
                continue
            if os.path.splitext(f)[1].lower() not in self.exts or os.path.basename(f).startswith(("~$", ".")):
                continue
            r = self.rowCount()
            self.insertRow(r)
            a = QTableWidgetItem(icons.icon("extract", 18), os.path.basename(f))
            a.setData(Qt.ItemDataRole.UserRole, f)
            a.setFlags(a.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.setItem(r, 0, a)
            d = os.path.dirname(f).replace(os.path.expanduser("~"), "~")
            b = QTableWidgetItem(d)
            b.setFlags(b.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.setItem(r, self.columnCount() - 1, b)
            if self.columnCount() == 3:
                self.setItem(r, 1, QTableWidgetItem(""))

    def rows(self):
        return [[self.item(r, 0).data(Qt.ItemDataRole.UserRole)] + [self.item(r, c).text() for c in range(1, self.columnCount())] for r in range(self.rowCount())]

    def move(self, d):
        rs = sorted({i.row() for i in self.selectedIndexes()})
        if not rs or (d < 0 and rs[0] == 0) or (d > 0 and rs[-1] == self.rowCount() - 1):
            return
        for r in rs if d < 0 else reversed(rs):
            a = [self.takeItem(r, c) for c in range(self.columnCount())]
            b = [self.takeItem(r + d, c) for c in range(self.columnCount())]
            for c in range(self.columnCount()):
                self.setItem(r + d, c, a[c])
                self.setItem(r, c, b[c])
        self.clearSelection()
        self.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for r in rs:
            self.selectRow(r + d)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)

    def remove(self):
        for r in sorted({i.row() for i in self.selectedIndexes()}, reverse=True):
            self.removeRow(r)

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        self.add([u.toLocalFile() for u in e.mimeData().urls()])


def file_buttons(dlg, table, flt):
    h = QHBoxLayout()

    def add():
        fs, _ = QFileDialog.getOpenFileNames(dlg, "Thêm tệp", last_dir(), flt)
        if fs:
            last_dir(os.path.dirname(fs[0]))
            table.add(fs)

    def addf():
        d = QFileDialog.getExistingDirectory(dlg, "Thêm thư mục", last_dir())
        if d:
            table.add([d])
    h.addWidget(PopButton("Thêm tệp", "plus", "soft", on=add))
    h.addWidget(PopButton("Thêm thư mục", "folder", "soft", on=addf))
    h.addWidget(PopButton("", "up", "icon", "Lên", on=lambda: table.move(-1)))
    h.addWidget(PopButton("", "down", "icon", "Xuống", on=lambda: table.move(1)))
    h.addWidget(PopButton("Bỏ tệp", "trash", "soft", on=table.remove))
    h.addStretch()
    return h


_last = None


def last_dir(d=None):
    global _last
    if d:
        _last = d
    return _last or os.path.expanduser("~/Documents")


# ------------------------------------------------------------------ Ghép
class MergeDlg(Dlg):
    def __init__(self, parent, files=()):
        super().__init__(parent, "Ghép tệp thành 1 PDF", "PDF, Word, Excel, PowerPoint, ảnh. Kéo thả tệp vào danh sách; cột “Trang” để trống là lấy tất cả.",
                         "Ghép và lưu…", "merge", 760)
        self.t = FileTable(["Tệp", "Trang", "Thư mục"], ops.ALL)
        self.body.addWidget(self.t)
        self.body.addLayout(file_buttons(self, self.t, f"Mọi tệp ghép được ({ops.filt(ops.ALL)})"))
        self.bm, self.op = QCheckBox("Tạo dấu trang (bookmark) theo tên từng tệp"), QCheckBox("Mở tệp kết quả sau khi ghép")
        self.bm.setChecked(True)
        self.op.setChecked(True)
        self.body.addWidget(self.bm)
        self.body.addWidget(self.op)
        self.t.add(files)

    def check(self):
        if self.t.rowCount() < 1:
            return "Thầy hãy thêm ít nhất một tệp."


class BatchPdfDlg(Dlg):
    def __init__(self, parent, files=()):
        super().__init__(parent, "Chuyển sang PDF hàng loạt", "Word, Excel, PowerPoint (cần Microsoft Office), ảnh, văn bản.", "Chuyển sang PDF", "word2pdf", 720)
        ex = tuple(e for e in ops.ALL if e != ".pdf")
        self.t = FileTable(["Tệp", "Thư mục"], ex)
        self.body.addWidget(self.t)
        self.body.addLayout(file_buttons(self, self.t, f"Tệp chuyển được ({ops.filt(ex)})"))
        g = QGroupBox("Nơi lưu PDF")
        gl = QGridLayout(g)
        self.same, self.other = QRadioButton("Cùng thư mục với từng tệp gốc"), QRadioButton("Thư mục khác:")
        self.same.setChecked(True)
        self.dir = QLineEdit()
        gl.addWidget(self.same, 0, 0, 1, 3)
        gl.addWidget(self.other, 1, 0)
        gl.addWidget(self.dir, 1, 1)

        def pick():
            d = QFileDialog.getExistingDirectory(self, "Chọn thư mục", last_dir())
            if d:
                self.dir.setText(d)
                self.other.setChecked(True)
        gl.addWidget(PopButton("", "folder", "icon", "Chọn thư mục", pick), 1, 2)
        self.over = QCheckBox("Ghi đè nếu đã có tệp PDF cùng tên")
        gl.addWidget(self.over, 2, 0, 1, 3)
        self.body.addWidget(g)
        self.t.add(files)

    def check(self):
        if not self.t.rowCount():
            return "Thầy hãy thêm tệp cần chuyển."
        if self.other.isChecked() and not os.path.isdir(self.dir.text()):
            return "Thư mục lưu không tồn tại."


class SplitDlg(Dlg):
    def __init__(self, parent, doc, cur):
        super().__init__(parent, "Tách PDF", f"{doc.title} — {len(doc)} trang", "Tách", "split")
        self.n = len(doc)
        self.r1, self.r2, self.r3 = QRadioButton("Mỗi tệp có số trang:"), QRadioButton("Chia đều thành số tệp:"), QRadioButton("Theo khoảng trang:")
        self.r1.setChecked(True)
        self.s1, self.s2 = QSpinBox(), QSpinBox()
        self.s1.setRange(1, max(1, self.n))
        self.s1.setValue(min(2, self.n))
        self.s2.setRange(2, max(2, self.n))
        self.t = QLineEdit()
        self.t.setPlaceholderText("mỗi nhóm cách nhau dấu ;  ví dụ: 1-4; 5-8; 9,10")
        self.s1.valueChanged.connect(lambda: self.r1.setChecked(True))
        self.s2.valueChanged.connect(lambda: self.r2.setChecked(True))
        self.t.textEdited.connect(lambda: self.r3.setChecked(True))
        self.row("", self.r1, self.s1)
        self.row("", self.r2, self.s2)
        self.row("", self.r3, self.t)

    def parts(self):
        n = self.n
        if self.r1.isChecked():
            k = self.s1.value()
            gs = [list(range(i, min(i + k, n))) for i in range(0, n, k)]
        elif self.r2.isChecked():
            k = min(self.s2.value(), n)
            gs = [list(range(i * n // k, (i + 1) * n // k)) for i in range(k)]
        else:
            gs = [ops.parse_ranges(x, n) for x in self.t.text().split(";") if x.strip()]
            if not gs:
                raise ValueError("Thầy chưa nhập khoảng trang.")
        return [(f"phần {k + 1} (trang {to_ranges(g)})", g) for k, g in enumerate(gs)]

    def check(self):
        self.parts()


class PagesDlg(Dlg):
    """Chọn trang chung cho: trích xuất, xoá, xoay, nhân bản…"""

    def __init__(self, parent, title, doc, cur, sel, ok, icon, default="cur", extra=None):
        super().__init__(parent, title, f"{doc.title} — {len(doc)} trang", ok, icon)
        self.rp = RangePick(len(doc), cur, sel, default)
        self.body.addWidget(self.rp)
        if extra:
            extra(self)

    def check(self):
        self.rp.pages()

    def pages(self):
        return self.rp.pages()


class MoveDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Di chuyển trang", "Mẹo: cũng có thể kéo thả hình trang ở cột bên trái.", "Di chuyển", "move")
        self.n = len(doc)
        self.t = QLineEdit(to_ranges(sel or [cur]))
        self.row("Chuyển trang:", self.t)
        self.w = QComboBox()
        self.w.addItems(["Sau trang", "Trước trang", "Lên đầu tệp", "Xuống cuối tệp"])
        self.p = QSpinBox()
        self.p.setRange(1, self.n)
        self.p.setValue(min(self.n, cur + 2))
        self.w.currentIndexChanged.connect(lambda k: self.p.setVisible(k < 2))
        self.row("Đến:", self.w, self.p)

    def check(self):
        if not ops.parse_ranges(self.t.text(), self.n):
            return "Thầy chưa nhập trang."

    def order(self):
        mv = list(dict.fromkeys(ops.parse_ranges(self.t.text(), self.n)))
        k = self.w.currentIndex()
        tgt = {0: self.p.value(), 1: self.p.value() - 1, 2: 0, 3: self.n}[k]
        a = [i for i in range(tgt) if i not in mv]
        b = [i for i in range(tgt, self.n) if i not in mv]
        return a + mv + b


class InsertDlg(Dlg):
    """Chèn trang trắng hoặc chèn từ tệp khác."""

    def __init__(self, parent, doc, cur, blank):
        super().__init__(parent, "Chèn trang trắng" if blank else "Chèn trang từ tệp khác", doc.title, "Chèn", "blank" if blank else "insert")
        self.blank, self.n = blank, len(doc)
        if blank:
            self.k = QSpinBox()
            self.k.setRange(1, 200)
            self.row("Số trang:", self.k)
            self.sz = QComboBox()
            self.sz.addItems(["Giống trang hiện tại", "A4 dọc", "A4 ngang"])
            self.row("Khổ giấy:", self.sz)
        else:
            self.f = QLineEdit()
            self.f.setPlaceholderText("Chọn tệp PDF, Word, Excel, ảnh…")

            def pick():
                f, _ = QFileDialog.getOpenFileName(self, "Chọn tệp", last_dir(), f"Mọi tệp chèn được ({ops.filt(ops.ALL)})")
                if f:
                    last_dir(os.path.dirname(f))
                    self.f.setText(f)
            self.row("Tệp:", self.f, PopButton("", "folder", "icon", on=pick))
            self.rng = QLineEdit()
            self.rng.setPlaceholderText("để trống = tất cả;  ví dụ: 1-3, 5")
            self.row("Lấy trang:", self.rng)
        self.w = QComboBox()
        self.w.addItems(["Sau trang", "Trước trang", "Đầu tệp", "Cuối tệp"])
        self.p = QSpinBox()
        self.p.setRange(1, self.n)
        self.p.setValue(cur + 1)
        self.w.currentIndexChanged.connect(lambda k: self.p.setVisible(k < 2))
        self.row("Chèn vào:", self.w, self.p)

    def at(self):
        return {0: self.p.value(), 1: self.p.value() - 1, 2: 0, 3: self.n}[self.w.currentIndex()]

    def check(self):
        if not self.blank and not os.path.isfile(self.f.text()):
            return "Thầy chưa chọn tệp."


class NumberDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Đánh số trang", doc.title, "Đánh số", "number")
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.fmt = QComboBox()
        self.fmt.setEditable(True)
        self.fmt.addItems(["Trang {n}/{N}", "Trang {n}", "{n}/{N}", "{n}", "- {n} -"])
        self.row("Kiểu số:", self.fmt)
        self.pos = QComboBox()
        for t, d in (("Chân trang – giữa", "bc"), ("Chân trang – phải", "br"), ("Chân trang – trái", "bl"), ("Đầu trang – giữa", "tc"),
                     ("Đầu trang – phải", "tr"), ("Đầu trang – trái", "tl")):
            self.pos.addItem(t, d)
        self.row("Vị trí:", self.pos)
        self.start, self.size = QSpinBox(), QSpinBox()
        self.start.setRange(0, 9999)
        self.start.setValue(1)
        self.size.setRange(6, 40)
        self.size.setValue(11)
        self.row("Bắt đầu từ:", self.start, QLabel("Cỡ chữ:"), self.size)
        self.fam = QComboBox()
        self.fam.addItems(list(fonts.FAMILIES))
        self.fam.setCurrentText("Times New Roman")
        self.row("Font:", self.fam)

    def check(self):
        self.rp.pages()


class CropDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Cắt lề trang", "Chỉ che phần lề, không xoá nội dung — luôn khôi phục được.", "Cắt", "crop")
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.auto, self.man, self.reset, self.draw = (QRadioButton("Tự dò và bỏ lề thừa"), QRadioButton("Bỏ lề theo số đo (mm):"),
                                                      QRadioButton("Khôi phục trang gốc"), QRadioButton("Kéo khung trực tiếp trên trang"))
        self.auto.setChecked(True)
        for w in (self.auto, self.draw, self.man):
            self.body.addWidget(w)
        self.m = []
        ws = []
        for t in ("Trên", "Dưới", "Trái", "Phải"):
            s = QSpinBox()
            s.setRange(0, 200)
            s.valueChanged.connect(lambda: self.man.setChecked(True))
            self.m.append(s)
            ws += [QLabel(t), s]
        self.row("", *ws)
        self.body.addWidget(self.reset)

    def check(self):
        self.rp.pages()


class ImagesDlg(Dlg):
    def __init__(self, parent, doc, cur, sel):
        super().__init__(parent, "Xuất trang thành ảnh", doc.title, "Xuất ảnh", "pdf2img")
        self.rp = RangePick(len(doc), cur, sel)
        self.body.addWidget(self.rp)
        self.dpi = QComboBox()
        for t, d in (("Thường – 150 dpi", 150), ("Nét – 200 dpi", 200), ("In ấn – 300 dpi", 300), ("Xem nhanh – 96 dpi", 96)):
            self.dpi.addItem(t, d)
        self.dpi.setCurrentIndex(1)
        self.fmt = QComboBox()
        self.fmt.addItems(["png", "jpg"])
        self.row("Độ nét:", self.dpi)
        self.row("Định dạng:", self.fmt)

    def check(self):
        self.rp.pages()


# ------------------------------------------------------------------ Công thức LaTeX
TEX = nen.which_tex()


def latex_pdf(code, size=12, color=(0, 0, 0)):
    """Công thức LaTeX → fitz PDF 1 trang (vector). Có TeX thì dùng TeX, không thì ziamath."""
    body = code.strip()
    if TEX:
        wrap = body if re.match(r"\\\[|\$|\\begin\{(align|equation|gather|tikz|tabular|center|itemize|enumerate)", body) else "$\\displaystyle " + body + "$"
        d = tempfile.mkdtemp(prefix="pdfht_tex_")
        tex = (r"\documentclass[border=1pt]{standalone}\usepackage[utf8]{inputenc}\usepackage[T5]{fontenc}\usepackage{lmodern}"
               r"\usepackage{amsmath,amssymb,esvect,xcolor,tikz}\renewcommand{\heva}[1]{}" + "\n").replace(r"\renewcommand{\heva}[1]{}", "")
        tex += r"\newcommand{\heva}[1]{\left\{\begin{aligned}#1\end{aligned}\right.}\newcommand{\hoac}[1]{\left[\begin{aligned}#1\end{aligned}\right.}"
        tex += r"\definecolor{c}{rgb}{%.3f,%.3f,%.3f}\begin{document}\color{c}" % color + wrap + r"\end{document}"
        with open(d + "/f.tex", "w", encoding="utf-8") as f:
            f.write(tex)
        # -no-shell-escape: công thức không thể chạy lệnh ngoài
        r = subprocess.run([TEX, "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "f.tex"], cwd=d, capture_output=True, text=True,
                           timeout=25, errors="replace")
        if r.returncode == 0 and os.path.exists(d + "/f.pdf"):
            src = fitz.open(stream=open(d + "/f.pdf", "rb").read(), filetype="pdf")
            k = size / 10
            out = fitz.open()
            rc = src[0].rect
            pg = out.new_page(width=rc.width * k, height=rc.height * k)
            pg.show_pdf_page(pg.rect, src, 0)
            return out
        m = re.search(r"^! (.*)$", r.stdout, re.M)
        raise ValueError("LaTeX báo lỗi: " + (m.group(1) if m else "không rõ"))
    import ziamath
    hx = "#%02x%02x%02x" % tuple(int(c * 255) for c in color)
    svg = ziamath.Latex(body.strip("$"), size=size * 1.333, color=hx).svg()
    s = fitz.open(stream=svg.encode(), filetype="svg")
    return fitz.open(stream=s.convert_to_pdf(), filetype="pdf")


PRESETS = {
    "Toán": [("Phân số", r"\frac{a}{b}"), ("Căn", r"\sqrt{a^2+b^2}"), ("Hệ PT", r"\heva{&x+y=5\\&x-y=1}"), ("Hoặc", r"\hoac{&x=1\\&x=2}"),
             ("Nghiệm bậc 2", r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}"), ("Delta", r"\Delta=b^2-4ac"), ("Góc", r"\widehat{ABC}=90^\circ"),
             ("Tam giác", r"\triangle ABC\backsim\triangle DEF"), ("Vectơ", r"\vv{AB}+\vv{BC}=\vv{AC}"), ("Song song", r"AB\parallel CD"),
             ("Vuông góc", r"AH\perp BC"), ("Viète", r"\heva{&x_1+x_2=-\frac{b}{a}\\&x_1x_2=\frac{c}{a}}"), ("Trị tuyệt đối", r"\left|x-1\right|\le 3"),
             ("Tích phân", r"\int_0^1 x^2\,dx=\frac13"), ("Giới hạn", r"\lim_{x\to 0}\frac{\sin x}{x}=1"), ("Tổng", r"\sum_{k=1}^{n}k=\frac{n(n+1)}{2}"),
             ("Lượng giác", r"\sin^2\alpha+\cos^2\alpha=1"), ("Ma trận", r"\begin{pmatrix}a&b\\c&d\end{pmatrix}"), ("Cung", r"\overset{\frown}{AB}")],
    "Lý": [("Newton II", r"\vv{F}=m\vv{a}"), ("Dao động", r"x=A\cos(\omega t+\varphi)"), ("Nhiệt", r"Q=mc\Delta t"), ("Nguyên lí I", r"\Delta U=A+Q"),
           ("Khí lí tưởng", r"pV=nRT"), ("Ôm", r"I=\frac{U}{R}"), ("Cu-lông", r"F=k\frac{|q_1q_2|}{r^2}"), ("Thấu kính", r"\frac1f=\frac1d+\frac1{d'}")],
    "Hoá": [("Phản ứng", r"\mathrm{2H_2+O_2\xrightarrow{t^\circ}2H_2O}"), ("Cân bằng", r"\mathrm{N_2+3H_2\rightleftharpoons 2NH_3}"), ("Ion", r"\mathrm{SO_4^{2-}}")],
}


class FormulaDlg(Dlg):
    ready = Signal(object, object, int)

    def __init__(self, parent, color=(0, 0, 0)):
        super().__init__(parent, "Chèn công thức LaTeX", "Gõ mã LaTeX hoặc bấm mẫu có sẵn. Chèn xong kéo để đặt vị trí.", "Chèn vào trang", "formula", 700)
        self.color, self.n, self.pdf = color, 0, None
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFixedHeight(148)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        for g, items in PRESETS.items():
            gl = QGridLayout()
            gl.setSpacing(0)
            lb = QLabel(g)
            lb.setStyleSheet(f"color:{theme.BUR}; font-weight:700;")
            lb.setFixedWidth(36)
            gl.addWidget(lb, 0, 0)
            for k, (t, c) in enumerate(items):
                gl.addWidget(PopButton(t, None, "soft", c, on=lambda c=c: self._ins(c)), k // 5, 1 + k % 5)
            gl.setColumnStretch(6, 1)
            v.addLayout(gl)
        sc.setWidget(w)
        self.body.addWidget(sc)
        self.t = QPlainTextEdit()
        self.t.setFixedHeight(80)
        self.t.setStyleSheet(f"font-family:{nen.MONO}; font-size:14px;")
        self.t.setPlaceholderText(r"\frac{a+b}{c}")
        self.body.addWidget(self.t)
        self.size = QSpinBox()
        self.size.setRange(6, 96)
        self.size.setValue(14)
        self.row("Cỡ chữ (pt):", self.size)
        self.pv = QLabel("Xem trước")
        self.pv.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pv.setMinimumHeight(110)
        self.pv.setStyleSheet(f"background:#fff; border:1px solid {theme.LINE}; border-radius:12px; color:{theme.MUTED};")
        self.body.addWidget(self.pv)
        self.tm = QTimer(self)
        self.tm.setSingleShot(True)
        self.tm.timeout.connect(self._go)
        self.t.textChanged.connect(lambda: self.tm.start(500))
        self.size.valueChanged.connect(lambda: self.tm.start(300))
        self.ready.connect(self._show)

    def keyPressEvent(self, e):
        QDialog.keyPressEvent(self, e) if e.key() == Qt.Key.Key_Escape else None

    def _ins(self, c):
        self.t.insertPlainText(c)
        self.t.setFocus()

    def _go(self):
        code = self.t.toPlainText().strip()
        self.n += 1
        if not code:
            self.pdf = None
            self.pv.setText("Xem trước")
            return
        n, size = self.n, self.size.value()

        def work():
            try:
                b = latex_pdf(code, size, self.color).tobytes()
                self.ready.emit(b, None, n)
            except Exception as ex:
                self.ready.emit(None, str(ex), n)
        threading.Thread(target=work, daemon=True).start()

    def _show(self, b, err, n):
        if n != self.n:
            return
        if err:
            self.pdf = None
            self.pv.setText("⚠️ " + err)
            return
        self.pdf = fitz.open(stream=b, filetype="pdf")
        r = self.pdf[0].rect
        s = min(3.0, (self.pv.width() - 30) / r.width * 2, 4 * 100 / max(r.height, 1))
        pm = self.pdf[0].get_pixmap(matrix=fitz.Matrix(s, s))
        px = QPixmap.fromImage(QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888).copy())
        px.setDevicePixelRatio(2)
        self.pv.setPixmap(px)

    def check(self):
        code = self.t.toPlainText().strip()
        if not code:
            return "Thầy chưa gõ công thức."
        if self.tm.isActive() or self.pdf is None:
            self.tm.stop()
            try:
                self.pdf = latex_pdf(code, self.size.value(), self.color)
            except Exception as ex:
                return str(ex)


def info(parent, title, html, w=620):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.setMinimumWidth(w)
    v = QVBoxLayout(d)
    v.setContentsMargins(16, 16, 16, 14)
    v.addWidget(Banner(title))
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    lb = QLabel(nen.keys(html))
    lb.setWordWrap(True)
    lb.setTextFormat(Qt.TextFormat.RichText)
    lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lb.setAlignment(Qt.AlignmentFlag.AlignTop)
    lb.setStyleSheet("padding:8px; line-height:150%;")
    sc.setWidget(lb)
    sc.setMinimumHeight(min(540, lb.heightForWidth(w - 50) + 30))
    v.addWidget(sc)
    h = QHBoxLayout()
    h.addStretch()
    h.addWidget(PopButton("Đóng", "check", "primary", on=d.accept))
    v.addLayout(h)
    d.exec()
