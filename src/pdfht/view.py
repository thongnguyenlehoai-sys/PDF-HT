"""Vùng xem và thao tác trên trang PDF."""
import math
import time
import pymupdf as fitz
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, Signal, QEvent
from PySide6.QtGui import (QPainter, QColor, QImage, QPen, QBrush, QPainterPath, QPolygonF, QCursor, QGuiApplication, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QAbstractScrollArea, QMenu, QInputDialog, QMessageBox, QPlainTextEdit
from . import theme, annots, icons, overlay, oli
from .document import Document
from .editor import InlineEditor
from .textmodel import Edit, Style, put_texts, Item, TextPage
from . import fonts

PX = 96 / 72           # 100% = 1.333 điểm ảnh mỗi pt
THEMES = {
    "Nền trắng": None, "Giấy kem": ("mul", "#FFF3DC"), "Xanh dịu": ("mul", "#E3F0FB"), "Hồng phấn": ("mul", "#FBE9EC"),
    "Bảng xanh": ("inv", "#14432F"), "Ban đêm": ("inv", "#1B1D22"), "Nền đen": ("inv", "#000000"),
}
RECT = {"link", "redact", "white", "region", "area", "sign"}      # công cụ kéo khung
SEG = {"measure", "callout"}
STYLABLE = {fitz.PDF_ANNOT_INK, fitz.PDF_ANNOT_LINE, fitz.PDF_ANNOT_SQUARE, fitz.PDF_ANNOT_CIRCLE, fitz.PDF_ANNOT_POLYGON, fitz.PDF_ANNOT_POLY_LINE}
MAU = [("Đen", (0, 0, 0)), ("Đỏ", (.86, .15, .15)), ("Xanh dương", (.12, .39, .86)), ("Xanh lá", (.09, .6, .3)), ("Cam", (.95, .55, .1)),
       ("Tím", (.5, .25, .75)), ("Đỏ đô", (.5, .08, .17)), ("Xám", (.5, .5, .5))]                                              # công cụ kéo đoạn
DRAW = {"pen", "marker", "line", "arrow", "darrow", "rect", "oval", "tri", "para", "star", "poly"}


class FieldEdit(QPlainTextEdit):
    """Ô gõ chữ đặt ngay trên ô biểu mẫu."""

    def __init__(self, view, r, text, multi, save, px):
        super().__init__(view.viewport())
        self.save, self.multi, self.done = save, multi, False
        f = self.font()
        f.setPixelSize(int(min(px, 40)))
        self.setFont(f)
        self.setStyleSheet(f"QPlainTextEdit{{font-size:{int(min(px, 40))}px; background:#FFFDF6; border:2px solid {theme.BUR}; border-radius:6px; padding:0 2px;}}")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if not multi else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setLineWrapMode(self.LineWrapMode.WidgetWidth if multi else self.LineWrapMode.NoWrap)
        self.setTabChangesFocus(True)
        self.document().setDocumentMargin(2)
        h = max(r.height() + 4, px * 1.5 + 8)
        self.setGeometry(int(r.x() - 2), int(r.center().y() - h / 2), int(max(60, r.width() + 4)), int(h))
        self.setPlainText(text)
        self.selectAll()
        self.show()
        self.setFocus()
        view.verticalScrollBar().valueChanged.connect(self.commit)
        view.zoomChanged.connect(self.commit)

    def commit(self, *_, keep=True):
        if self.done:
            return
        self.done = True
        t = self.toPlainText()
        self.hide()
        self.deleteLater()
        if keep:
            self.save(t)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.commit(keep=False)
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (not self.multi or e.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.commit()
        else:
            super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() != Qt.FocusReason.PopupFocusReason:
            self.commit()


class Sel:
    def __init__(self, page, kind, rect, ref):
        self.page, self.kind, self.rect, self.ref = page, kind, fitz.Rect(rect), ref


class PdfView(QAbstractScrollArea):
    pageChanged = Signal(int)
    zoomChanged = Signal(float)
    message = Signal(str)
    toolChanged = Signal(str)
    selChanged = Signal()
    hitChanged = Signal()
    fileDropped = Signal(list)
    rectDone = Signal(str, int, object)      # công cụ kéo khung: (tên, trang, khung U)
    keMenu = Signal(object, int, int)        # chuột phải trên ô ly: (menu, trang, mã)
    keViet = Signal(int, object, object)     # kẻ ô ly: (trang, khung theo mắt nhìn hoặc None nếu chỉ bấm, điểm U)
    segDone = Signal(str, int, object)       # công cụ kéo đoạn: (tên, trang, (điểm đầu, điểm cuối))
    placed = Signal(int, object)             # công cụ đặt dấu: (trang, điểm U)
    linkMenu = Signal(int, object)
    GAP = 16

    def __init__(self, doc: Document, opts, parent=None):
        super().__init__(parent)
        self.doc, self.o = doc, opts
        self.z = PX
        self.fit = "width"
        self.two = False
        self.rects, self.sizes = [], []
        self.cache = {}
        self.cur = 0
        self.tool = "select"
        self.busy = None
        self.sel = []
        self.hover = None
        self.filter = "all"
        self.txt = None               # (trang, i0, i1) vùng chữ đang bôi
        self.stroke = None
        self.poly = None
        self.hits, self.hit_i = [], -1
        self.editor = None
        self.drag = None
        self.laser_pts = []
        self.speak = None             # (trang, khung) đoạn đang đọc to
        self._anc = {}
        self._chars = {}
        self.hold = QTimer(self)
        self.hold.setSingleShot(True)
        self.hold.timeout.connect(self._hold)
        self.lt = QTimer(self)
        self.lt.timeout.connect(self._laser_tick)
        self.rt = QTimer(self)
        self.rt.setSingleShot(True)
        self.rt.timeout.connect(self._render_one)
        self.setFrameShape(self.Shape.NoFrame)
        self.viewport().setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, False)
        self.verticalScrollBar().valueChanged.connect(self._scrolled)
        self.horizontalScrollBar().valueChanged.connect(self._scrolled)
        doc.pagesChanged.connect(self._doc_changed)
        self._read_sizes()
        self.relayout()

    # ------------------------------------------------------------------ bố trí
    def _read_sizes(self):
        self.sizes = []
        for i in range(len(self.doc)):
            r = self.doc.d[i].rect
            self.sizes.append((r.width, r.height))

    def _doc_changed(self, pages):
        self.sel, self.hover, self.txt = [], None, None
        self._anc.clear()
        self._chars.clear()
        if pages is None:
            cur = self.cur
            self._read_sizes()
            self.cache = {k: v for k, v in self.cache.items() if k < len(self.sizes)}
            self.relayout(keep=True)
            self.cur = min(cur, len(self.sizes) - 1)
        self.hits = []
        self.viewport().update()
        self.rt.start(0)
        self.selChanged.emit()

    def relayout(self, keep=False):
        W, H = self.viewport().width(), self.viewport().height()
        n = len(self.sizes)
        if not n:
            return
        ref = self.sizes[min(self.cur, n - 1)]
        anchor = None
        if self.rects and self.cur < len(self.rects):
            r = self.rects[self.cur]
            anchor = (self.cur, (self.verticalScrollBar().value() - r.y()) / max(1, r.height()),
                      (self.horizontalScrollBar().value() + W / 2 - r.x()) / max(1, r.width()))
        cols = 2 if self.two else 1
        if self.fit == "width":
            mw = max(s[0] for s in self.sizes) if len({round(s[0]) for s in self.sizes}) < 4 else ref[0]
            self.z = max(.15, (W - 2 * self.GAP - (cols - 1) * self.GAP - 14) / (mw * cols))
        elif self.fit == "page":
            self.z = max(.1, min((W - 2 * self.GAP - (cols - 1) * self.GAP) / (ref[0] * cols), (H - 2 * self.GAP) / ref[1]))
        z = self.z
        tot_w = max((sum(s[0] for s in self.sizes[i:i + cols]) * z + (cols - 1) * self.GAP) for i in range(0, n, cols)) + 2 * self.GAP
        cw = max(W, tot_w)
        y = self.GAP
        self.rects = []
        for i in range(0, n, cols):
            row = self.sizes[i:i + cols]
            rw = sum(s[0] for s in row) * z + (len(row) - 1) * self.GAP
            x = (cw - rw) / 2
            rh = max(s[1] for s in row) * z
            for s in row:
                self.rects.append(QRectF(round(x), round(y), s[0] * z, s[1] * z))
                x += s[0] * z + self.GAP
            y += rh + self.GAP
        vb, hb = self.verticalScrollBar(), self.horizontalScrollBar()
        vb.blockSignals(True)
        hb.blockSignals(True)
        vb.setRange(0, int(max(0, y - H)))
        vb.setPageStep(H)
        vb.setSingleStep(40)
        hb.setRange(0, int(max(0, cw - W)))
        hb.setPageStep(W)
        hb.setSingleStep(40)
        if anchor and anchor[0] < len(self.rects):
            r = self.rects[anchor[0]]
            vb.setValue(int(r.y() + anchor[1] * r.height()))
            hb.setValue(int(r.x() + anchor[2] * r.width() - W / 2))
        vb.blockSignals(False)
        hb.blockSignals(False)
        self.zoomChanged.emit(self.z / PX)
        self.viewport().update()
        self.rt.start(60)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout()

    def set_zoom(self, k, at=None):
        """k: 1.0 = 100%"""
        self.commit_editor()
        z = max(.1, min(8, k)) * PX
        at = at or QPointF(self.viewport().width() / 2, self.viewport().height() / 2)
        c = at + self._off()
        i = self.page_at(c, near=True)
        r = self.rects[i]
        fx, fy = (c.x() - r.x()) / r.width(), (c.y() - r.y()) / r.height()
        self.fit, self.z = None, z
        self.relayout()
        r = self.rects[i]
        self.horizontalScrollBar().setValue(int(r.x() + fx * r.width() - at.x()))
        self.verticalScrollBar().setValue(int(r.y() + fy * r.height() - at.y()))

    def set_fit(self, f):
        self.commit_editor()
        self.fit = f
        self.relayout()
        if f == "page":
            self.goto(self.cur)

    def set_two(self, on):
        self.two = on
        self.relayout()
        self.goto(self.cur)

    def goto(self, i, y=None):
        if not self.rects:
            return
        i = max(0, min(len(self.rects) - 1, i))
        r = self.rects[i]
        top = r.y() - self.GAP / 2 if y is None else r.y() + y - self.viewport().height() * .35
        self.verticalScrollBar().setValue(int(top))
        self._set_cur(i)

    def _set_cur(self, i):
        if i != self.cur:
            self.cur = i
            self.pageChanged.emit(i)

    def _scrolled(self, *_):
        if self.editor:
            self.commit_editor()
        y = self.verticalScrollBar().value() + self.viewport().height() * .4
        for i, r in enumerate(self.rects):
            if r.bottom() + self.GAP >= y:
                self._set_cur(i)
                break
        self.viewport().update()
        self.rt.start(0)

    def _off(self):
        return QPointF(self.horizontalScrollBar().value(), self.verticalScrollBar().value())

    def page_at(self, c, near=False):
        best, bd = -1, 1e18
        for i, r in enumerate(self.rects):
            if r.contains(c):
                return i
            if near:
                d = max(r.left() - c.x(), 0, c.x() - r.right()) + max(r.top() - c.y(), 0, c.y() - r.bottom())
                if d < bd:
                    best, bd = i, d
        return best

    # toạ độ U (trang chưa xoay) <-> viewport
    def to_U(self, i, vp):
        c = vp + self._off()
        r = self.rects[i]
        return fitz.Point((c.x() - r.x()) / self.z, (c.y() - r.y()) / self.z) * self.doc.d[i].derotation_matrix

    def to_V(self, i, p):
        q = fitz.Point(*p[:2])
        if self.doc.d[i].rotation:
            q = q * self.doc.d[i].rotation_matrix
        r, o = self.rects[i], self._off()
        return QPointF(r.x() + q.x * self.z - o.x(), r.y() + q.y * self.z - o.y())

    def _goc(self, i):
        """Góc trên trái của trang trong khung xem."""
        r, o = self.rects[i], self._off()
        return (r.x() - o.x(), r.y() - o.y())

    def _dich(self, i, dx, dy):
        """Phép dời (dx, dy) như mắt nhìn, đổi sang toạ độ trang chưa xoay."""
        m = self.doc.d[i].derotation_matrix
        return fitz.Matrix(1, 0, 0, 1, dx * m.a + dy * m.c, dx * m.b + dy * m.d)

    def rect_V(self, i, r):
        a, b = self.to_V(i, (r.x0, r.y0)), self.to_V(i, (r.x1, r.y1))
        return QRectF(a, b).normalized()

    # ------------------------------------------------------------------ vẽ trang
    def _visible(self, pad=0):
        o, H = self._off(), self.viewport().height()
        return [i for i, r in enumerate(self.rects) if r.bottom() >= o.y() - pad and r.top() <= o.y() + H + pad]

    def _scale(self, i):
        dpr = self.viewport().devicePixelRatioF()
        s = self.z * dpr
        w, h = self.sizes[i]
        mp = w * h * s * s
        if mp > 16e6:
            s *= math.sqrt(16e6 / mp)
        return s

    def _key(self, i):
        return (self.doc.page_rev(i), round(self._scale(i), 4), self.o.theme, self.o.hide)

    def _render_one(self):
        H = self.viewport().height()
        for i in self._visible() + self._visible(H):
            c = self.cache.get(i)
            k = self._key(i)
            if c is None or c[0] != k:
                self.cache[i] = (k, self._render(i, self._scale(i)))
                self._trim()
                self.viewport().update()
                self.rt.start(0)
                return

    def _trim(self):
        tot = sum(c[1].sizeInBytes() for c in self.cache.values())
        if tot > 500e6:
            for k in sorted(self.cache, key=lambda k: -abs(k - self.cur)):
                if abs(k - self.cur) < 3:
                    break
                tot -= self.cache.pop(k)[1].sizeInBytes()
                if tot < 350e6:
                    break

    def _render(self, i, s, theme_name=None):
        pm = self.doc.d[i].get_pixmap(matrix=fitz.Matrix(s, s), alpha=False, annots=not self.o.hide)
        img = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888).convertToFormat(QImage.Format.Format_RGB32)
        t = THEMES.get(theme_name or self.o.theme)
        if t:
            if t[0] == "inv":
                img.invertPixels()
            p = QPainter(img)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply if t[0] == "mul" else QPainter.CompositionMode.CompositionMode_Screen)
            p.fillRect(img.rect(), QColor(t[1]))
            p.end()
        return img

    def paintEvent(self, e):
        p = QPainter(self.viewport())
        dark = THEMES.get(self.o.theme) and THEMES[self.o.theme][0] == "inv"
        p.fillRect(self.viewport().rect(), QColor("#2A1218" if dark else "#EBDCE0"))
        o = self._off()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        vis = self._visible()
        for i in vis:
            r = self.rects[i].translated(-o)
            for k in range(4):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(90, 11, 34, 16))
                p.drawRoundedRect(r.adjusted(-k, -k + 2, k, k + 3), 3, 3)
            c = self.cache.get(i)
            if c:
                p.drawImage(r, c[1])
            else:
                t = THEMES.get(self.o.theme)
                p.fillRect(r, QColor(t[1]) if t else QColor("#fff"))
                p.setPen(QColor("#C9A3AD"))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, f"Đang tải trang {i + 1}…")
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i in vis:
            if self.o.grid:
                self._paint_grid(p, i)
            self._paint_over(p, i)
        self._paint_tool(p)
        p.end()

    def _paint_grid(self, p, i):
        r = self.rects[i].translated(-self._off())
        g = self.o.grid_size * self.z
        if g < 4:
            return
        p.save()
        p.setClipRect(r)
        p.setPen(QPen(QColor(70, 130, 200, 70), 1))
        x = r.x() + g
        k = 1
        while x < r.right():
            p.setPen(QPen(QColor(70, 130, 200, 110 if k % 5 == 0 else 55), 1))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            x += g
            k += 1
        y = r.y() + g
        k = 1
        while y < r.bottom():
            p.setPen(QPen(QColor(70, 130, 200, 110 if k % 5 == 0 else 55), 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            y += g
            k += 1
        p.restore()

    def _paint_over(self, p, i):
        for k, h in enumerate(self.hits):
            if h["page"] == i:
                cur = k == self.hit_i
                p.setPen(QPen(QColor("#D9700B"), 1.6) if cur else Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 140, 0, 110) if cur else QColor(255, 222, 60, 110))
                p.drawRoundedRect(self.rect_V(i, h["rect"]).adjusted(-1, -1, 1, 1), 3, 3)
        if self.tool in ("select", "hand") and not self.o.hide:
            for x, t, r in self.fields_of(i):
                p.setPen(QPen(QColor(224, 169, 59, 120), 1))
                p.setBrush(QColor(224, 169, 59, 34))
                p.drawRoundedRect(self.rect_V(i, r), 3, 3)
        if self.speak and self.speak[0] == i and self.speak[1] is not None:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(224, 169, 59, 70))
            p.drawRoundedRect(self.rect_V(i, self.speak[1]).adjusted(-4, -3, 4, 3), 6, 6)
        if self.txt and self.txt[0] == i:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(163, 43, 78, 70))
            for r in self._txt_rects():
                p.drawRect(self.rect_V(i, r))
        if self.hover and self.hover.page == i and not self.drag and not any(s.ref is self.hover.ref for s in self.sel):
            p.setPen(QPen(QColor(theme.BUR_L), 1.2, Qt.PenStyle.DashLine))
            p.setBrush(QColor(163, 43, 78, 14))
            p.drawRoundedRect(self.rect_V(i, self.hover.rect).adjusted(-3, -3, 3, 3), 4, 4)
        mine = [s for s in self.sel if s.page == i]
        if mine:
            T = self.drag["T"] if self.drag and self.drag.get("T") else None
            if T:
                for s in mine:
                    src = self._crop(i, s.rect)
                    p.setOpacity(.75)
                    if src is not None:
                        p.drawImage(self.rect_V(i, s.rect * T), src)
                    p.setOpacity(1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for s in mine:
                r = self.rect_V(i, s.rect * T if T else s.rect)
                p.setPen(QPen(QColor(theme.BUR), 1, Qt.PenStyle.DotLine))
                p.drawRect(r)
            R = self.rect_V(i, self._sel_rect() * T if T else self._sel_rect())
            p.setPen(QPen(QColor(theme.BUR), 1.6))
            p.drawRect(R)
            p.setBrush(QColor("#fff"))
            for h in self._handles(R):
                p.drawRoundedRect(QRectF(h.x() - 4, h.y() - 4, 8, 8), 2, 2)

    def _paint_tool(self, p):
        if self.stroke:
            i = self.stroke["page"]
            s = self._stroke_spec(preview=True)
            self._draw_spec(p, i, s)
        if self.poly:
            i = self.poly["page"]
            s = dict(kind="polyline", pts=self.poly["pts"] + [self.poly["cur"]], color=self.o.color, width=self.o.width, dash=self.o.dash)
            self._draw_spec(p, i, s)
        if self.drag and self.drag.get("ke"):            # xem trước ô ly ngay khi kéo, nhảy từng ô
            q = QRectF(self.drag["p0"], self.drag["p1"]).normalized()
            if q.width() > 12 and q.height() > 12:
                k, o, mau = self.o.oli(self.doc.d[self.drag["page"]])
                m, n, W, H = oli.khop(k, o, q.width() / self.z, q.height() / self.z)
                r = QRectF(q.x(), q.y(), W * self.z, H * self.z)
                p.fillRect(r, QColor(163, 43, 78, 14))
                oli.ve(p, r, k, o, mau, self.z)
                t = f"{m} × {n} ô" if m else f"{n} dòng"
                f = QRectF(r.x(), r.y() - 26, p.fontMetrics().horizontalAdvance(t) + 18, 22)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(theme.BUR))
                p.drawRoundedRect(f, 11, 11)
                p.setPen(QColor("#fff"))
                p.drawText(f, Qt.AlignmentFlag.AlignCenter, t)
        if self.drag and self.drag.get("rubber"):
            p.setPen(QPen(QColor(theme.BUR), 1.2, Qt.PenStyle.DashLine))
            p.setBrush(QColor(163, 43, 78, 28))
            p.drawRect(QRectF(self.drag["p0"], self.drag["p1"]).normalized())
        if self.drag and self.drag.get("seg"):
            p.setPen(QPen(QColor(theme.BUR), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(self.drag["p0"], self.drag["p1"])
        if self.laser_pts:
            now = time.time()
            for (pt, t), (pt2, _) in zip(self.laser_pts, self.laser_pts[1:]):
                a = max(0, 1 - (now - t) / .7)
                p.setPen(QPen(QColor(255, 30, 60, int(200 * a)), 2 + 5 * a, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(pt, pt2)
        if self.tool == "laser" and self.underMouse():
            pt = QPointF(self.viewport().mapFromGlobal(QCursor.pos()))
            g = QRadialGradient(pt, 16)
            g.setColorAt(0, QColor(255, 255, 255, 255))
            g.setColorAt(.25, QColor(255, 30, 60, 240))
            g.setColorAt(1, QColor(255, 30, 60, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(pt, 16, 16)
        if self.tool == "eraser" and self.underMouse():
            pt = QPointF(self.viewport().mapFromGlobal(QCursor.pos()))
            p.setPen(QPen(QColor(theme.BUR), 1.2))
            p.setBrush(QColor(255, 255, 255, 120))
            p.drawEllipse(pt, 10, 10)

    def _draw_spec(self, p, i, s):
        c = QColor.fromRgbF(*s["color"])
        c.setAlphaF(s.get("opacity", 1))
        w = max(1, s.get("width", 1.5) * self.z)
        pen = QPen(c, w, Qt.PenStyle.DashLine if s.get("dash") else Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if s.get("fill"):
            f = QColor.fromRgbF(*s["fill"])
            f.setAlphaF(s.get("opacity", 1))
            p.setBrush(f)
        k = s["kind"]
        if k == "ink":
            for st in s["strokes"]:
                p.drawPolyline(QPolygonF([self.to_V(i, q) for q in st]))
        elif k in ("rect", "oval"):
            r = QRectF(self.to_V(i, s["pts"][0]), self.to_V(i, s["pts"][1])).normalized()
            p.drawRect(r) if k == "rect" else p.drawEllipse(r)
        elif k == "poly":
            p.drawPolygon(QPolygonF([self.to_V(i, q) for q in s["pts"]]))
        else:
            P = [self.to_V(i, q) for q in s["pts"]]
            p.drawPolyline(QPolygonF(P))
            for a, b, on in ((P[0], P[-1], s.get("end")), (P[-1], P[0], s.get("start"))):
                if on:
                    t = math.atan2(b.y() - a.y(), b.x() - a.x())
                    L = 5 + 3 * w
                    for d in (.5, -.5):
                        p.drawLine(b, QPointF(b.x() - L * math.cos(t + d), b.y() - L * math.sin(t + d)))

    def _crop(self, i, r, pad=0):
        c = self.cache.get(i)
        if not c:
            return None
        img = c[1]
        q = fitz.Rect(r) + (-pad, -pad, pad, pad)
        if self.doc.d[i].rotation:
            q = q * self.doc.d[i].rotation_matrix
        k = img.width() / self.sizes[i][0]
        return img.copy(int(q.x0 * k), int(q.y0 * k), max(1, int(q.width * k)), max(1, int(q.height * k)))

    # ------------------------------------------------------------------ công cụ
    def set_tool(self, t):
        self.commit_editor()
        self._finish_poly()
        if t != self.tool and not (t in ("edit", "select") and self.sel):
            self.sel = []
        self.tool = t
        self.hover = None
        self.txt = None if t != "select" else self.txt
        self.stroke = None
        cur = {"select": Qt.CursorShape.ArrowCursor, "hand": Qt.CursorShape.OpenHandCursor, "edit": Qt.CursorShape.ArrowCursor,
               "laser": Qt.CursorShape.BlankCursor, "eraser": Qt.CursorShape.BlankCursor, "addtext": Qt.CursorShape.IBeamCursor}.get(t, Qt.CursorShape.CrossCursor)
        if t in ("pen", "marker"):
            pm = icons.pixmap("pen" if t == "pen" else "marker", 22, QColor.fromRgbF(*(self.o.color if t == "pen" else self.o.hcolor)).name(), "#E0A93B", 2)
            self.viewport().setCursor(QCursor(pm, 4, 19))
        else:
            self.viewport().setCursor(cur)
        self.toolChanged.emit(t)
        self.selChanged.emit()
        self.viewport().update()

    def annots_of(self, i):
        if i not in self._anc:
            pg = self.doc.d[i]
            self._anc[i] = [(a.xref, a.type[0], fitz.Rect(a.rect)) for a in pg.annots()] if pg.first_annot else []
        return self._anc[i]

    def fields_of(self, i):
        """Ô biểu mẫu trên trang: [(xref, loại, khung)]"""
        k = ("W", i)
        if k not in self._anc:
            self._anc[k] = [(w.xref, w.field_type, fitz.Rect(w.rect)) for w in self.doc.d[i].widgets()]
        return self._anc[k]

    def field_hit(self, i, u):
        return next((f for f in reversed(self.fields_of(i)) if f[2].contains(fitz.Point(u))), None)

    def o_viet(self, i):
        """Mã các khung ô ly, dòng chấm trên trang (nằm dưới, không tranh bấm với nét bút)."""
        k = ("K", i)
        if k not in self._anc:
            self._anc[k] = {x for x, t, _ in self.annots_of(i) if t == fitz.PDF_ANNOT_STAMP and oli.doc_ts(self.doc.d, x)}
        return self._anc[k]

    def o_viet_hit(self, i, u):
        ke = self.o_viet(i)
        return next((a for a in reversed(self.annots_of(i)) if a[0] in ke and a[2].contains(fitz.Point(u))), None)

    def annot_hit(self, i, u, tol=None):
        pg = self.doc.d[i]
        tol = tol or 5 / self.z
        ke = self.o_viet(i)
        for xref, t, r in reversed(self.annots_of(i)):
            if xref in ke:
                continue
            if (r + (-tol, -tol, tol, tol)).contains(fitz.Point(u)):
                a = pg.load_annot(xref)
                if a and annots.hit(a, u, tol):
                    return xref, t, r
        return None

    def find_object(self, i, u):
        """Đối tượng dưới con trỏ (chữ > chú thích > ảnh/hình nhỏ nhất)."""
        h = self.annot_hit(i, u)
        if h and h[1] not in annots.MARK:
            return Sel(i, "annot", h[2], h[0])
        f = self.field_hit(i, u)
        if f:
            return Sel(i, "field", f[2], f[0])
        tp = self.doc.text(i)
        P = fitz.Point(u)
        W, H = self.doc.d[i].cropbox.width, self.doc.d[i].cropbox.height
        tol = 3 / self.z
        best = None
        if self.filter in ("all", "text"):
            for q in tp.paras:
                if (q.rect + (-2, -1, 2, 1)).contains(P):
                    a = abs(q.rect.width * q.rect.height)
                    if best is None or a < best[0]:
                        best = (a, Sel(i, "para", q.rect, q))
            if best:
                return best[1]
        for o in tp.model.objs:
            if id(o) in tp.attached or self.filter == "text":
                continue
            if self.filter == "image" and o.kind == "path" or self.filter == "shape" and o.kind == "image":
                continue
            b = o.bbox
            r = fitz.Rect(b.x0 - tol, b.y0 - tol, b.x1 + tol, b.y1 + tol)
            if not (r.x0 <= P.x <= r.x1 and r.y0 <= P.y <= r.y1):
                continue
            a = max(.1, b.width) * max(.1, b.height)
            if o.kind == "path" and not o.filled and b.width > 40 and b.height > 40:
                # khung rỗng: chỉ bắt khi trỏ gần viền
                if min(abs(P.x - b.x0), abs(P.x - b.x1), abs(P.y - b.y0), abs(P.y - b.y1)) > 5 / self.z and \
                        min(b.width, b.height) > 120:
                    continue
            if b.width > .93 * W and b.height > .93 * H:
                continue
            if best is None or a < best[0]:
                best = (a, Sel(i, "obj", o.bbox, o))
        if best:
            return best[1]
        k = self.o_viet_hit(i, u)
        return Sel(i, "annot", k[2], k[0]) if k else None

    def _sel_rect(self):
        r = fitz.Rect(self.sel[0].rect)
        for s in self.sel[1:]:
            r = fitz.Rect(min(r.x0, s.rect.x0), min(r.y0, s.rect.y0), max(r.x1, s.rect.x1), max(r.y1, s.rect.y1))
        if r.width < 1:
            r.x0 -= .5
            r.x1 += .5
        if r.height < 1:
            r.y0 -= .5
            r.y1 += .5
        return r

    @staticmethod
    def _handles(R):
        c = R.center()
        return [R.topLeft(), QPointF(c.x(), R.top()), R.topRight(), QPointF(R.right(), c.y()), R.bottomRight(),
                QPointF(c.x(), R.bottom()), R.bottomLeft(), QPointF(R.left(), c.y())]

    # ------------------------------------------------------------------ chuột
    def mousePressEvent(self, e):
        self.setFocus()
        if self.editor:
            self.commit_editor()
            return
        pos = e.position()
        if e.button() == Qt.MouseButton.LeftButton and self.tool in ("hand", "select"):
            i = self.page_at(pos + self._off())
            f = self.field_hit(i, self.to_U(i, pos)) if i >= 0 else None
            if f:
                self._fill(i, f)
                return
        if e.button() == Qt.MouseButton.MiddleButton or (e.button() == Qt.MouseButton.LeftButton and self.tool == "hand"):
            self.drag = dict(pan=pos, off=self._off())
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        c = pos + self._off()
        i = self.page_at(c)
        if i < 0:
            if self.tool in ("edit", "select"):
                self.sel, self.txt = [], None
                self.selChanged.emit()
                self.viewport().update()
            return
        u = self.to_U(i, pos)
        self._set_cur(i)
        t = self.tool
        if t in ("edit", "select") and self.sel and self.sel[0].page == i:
            R = self.rect_V(i, self._sel_rect())
            if self._resizable():
                for k, h in enumerate(self._handles(R)):
                    if abs(h.x() - pos.x()) < 8 and abs(h.y() - pos.y()) < 8:
                        self.drag = dict(resize=k, u0=u, page=i, T=None, r0=self._sel_rect())
                        return
        if t == "edit":
            hit = self.find_object(i, u)
            shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            if hit is None:
                if not shift:
                    self.sel = []
                self.drag = dict(rubber=True, p0=pos, p1=pos, page=i, add=shift)
            else:
                have = next((s for s in self.sel if s.ref is hit.ref or (s.kind == hit.kind == "annot" and s.ref == hit.ref)), None)
                if shift:
                    if have:
                        self.sel.remove(have)
                    elif not self.sel or self.sel[0].page == i:
                        self.sel.append(hit)
                elif not have:
                    self.sel = [hit]
                self.drag = dict(move=True, u0=u, page=i, T=None, p0=pos)
            self.selChanged.emit()
            self.viewport().update()
        elif t == "select":
            h = self.annot_hit(i, u)
            if h and h[1] not in annots.MARK:
                self.sel, self.txt = [Sel(i, "annot", h[2], h[0])], None
                self.drag = dict(move=True, u0=u, page=i, T=None, p0=pos)
            else:
                lk = self._link(i, u)
                if lk:
                    self._follow(lk)
                    return
                self.sel = []
                k = self._char_at(i, u)
                self.txt = None
                self.drag = dict(text=i, k0=k)
            self.selChanged.emit()
            self.viewport().update()
        elif t == "eraser":
            self.drag = dict(erase=True, begun=False, page=i)
            self._erase(i, u)
        elif t == "laser":
            self.drag = dict(laser=True)
        elif t == "addtext":
            self.start_text(i, u)
        elif t == "note":
            self._add_note(i, u)
        elif t == "oli":
            self.drag = dict(ke=True, p0=pos, p1=pos, page=i)
        elif t in RECT or t.startswith("field:"):
            self.drag = dict(rubber=True, p0=pos, p1=pos, page=i, rect=t)
        elif t in SEG:
            self.drag = dict(seg=t, p0=pos, p1=pos, page=i)
        elif t == "place":
            self.placed.emit(i, u)
        elif t == "crop_pick":
            self.drag = dict(rubber=True, p0=pos, p1=pos, page=i, crop=True)
        elif t == "poly":
            u = self._snap(i, u)
            if not self.poly:
                self.poly = dict(page=i, pts=[tuple(u)], cur=tuple(u))
            else:
                a = self.to_V(self.poly["page"], self.poly["pts"][0])
                if len(self.poly["pts"]) > 2 and math.hypot(a.x() - pos.x(), a.y() - pos.y()) < 10:
                    self._finish_poly(closed=True)
                else:
                    self.poly["pts"].append(tuple(self.poly["cur"]))
        elif t in DRAW or t.startswith("shape:"):
            if t not in ("pen", "marker"):
                u = self._snap(i, u)
            self.stroke = dict(page=i, pts=[(u.x, u.y)], tool=t, rec=None)
            pj = self._ruler_edge(pos) if t in ("pen", "marker") else None
            if pj:                                  # bút đặt sát mép thước: kẻ thẳng theo mép
                u = self.to_U(i, pj(pos))
                self.stroke.update(pts=[(u.x, u.y)], ruler=pj)
            elif t == "pen":
                self.hold.start(650)

    def mouseMoveEvent(self, e):
        pos = e.position()
        d = self.drag
        if self.tool in ("laser", "eraser"):
            if d and d.get("laser"):
                self.laser_pts.append((pos, time.time()))
                if not self.lt.isActive():
                    self.lt.start(30)
            self.viewport().update()
        if d and "pan" in d:
            q = d["off"] - (pos - d["pan"])
            self.horizontalScrollBar().setValue(int(q.x()))
            self.verticalScrollBar().setValue(int(q.y()))
            return
        if self.poly:
            i = self.poly["page"]
            u = self._snap(i, self.to_U(i, pos), self.poly["pts"][-1], e.modifiers())
            self.poly["cur"] = (u.x, u.y)
            self.viewport().update()
            return
        if self.stroke:
            s = self.stroke
            i = s["page"]
            u = self.to_U(i, pos)
            if s.get("ruler"):
                u = self.to_U(i, s["ruler"](pos))
                s["pts"] = [s["pts"][0], (u.x, u.y)]
            elif s["tool"] in ("pen", "marker"):
                lx, ly = s["pts"][-1]
                if math.hypot(u.x - lx, u.y - ly) > .8 / self.z:
                    if s["rec"]:
                        s["rec"] = None
                    s["pts"].append((u.x, u.y))
                    if math.hypot(u.x - lx, u.y - ly) * self.z > 2.5 and s["tool"] == "pen":
                        self.hold.start(650)
            else:
                u = self._snap(i, u, s["pts"][0], e.modifiers(), s["tool"])
                s["pts"] = [s["pts"][0], (u.x, u.y)]
            self.viewport().update()
            return
        if d:
            if d.get("rubber") or d.get("seg") or d.get("ke"):
                d["p1"] = pos
                if d.get("seg") and e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    q = pos - d["p0"]
                    d["p1"] = QPointF(pos.x(), d["p0"].y()) if abs(q.x()) > abs(q.y()) else QPointF(d["p0"].x(), pos.y())
                self.viewport().update()
            elif "text" in d:
                i = d["text"]
                k = self._char_at(i, self.to_U(i, pos))
                if d["k0"] is not None and k is not None:
                    self.txt = (i, min(d["k0"], k), max(d["k0"], k)) if k != d["k0"] else self.txt
                self.viewport().update()
                y = pos.y()
                if y < 20 or y > self.viewport().height() - 20:
                    self.verticalScrollBar().setValue(self.verticalScrollBar().value() + (-20 if y < 20 else 20))
            elif d.get("erase"):
                i = self.page_at(pos + self._off())
                if i >= 0:
                    self._erase(i, self.to_U(i, pos))
            elif d.get("move"):
                if abs(pos.x() - d["p0"].x()) + abs(pos.y() - d["p0"].y()) > 3 or d["T"]:
                    u = self.to_U(d["page"], pos)
                    dx, dy = u.x - d["u0"].x, u.y - d["u0"].y
                    if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        dx, dy = (dx, 0) if abs(dx) > abs(dy) else (0, dy)
                    d["T"] = fitz.Matrix(1, 0, 0, 1, dx, dy)
                    self.viewport().setCursor(Qt.CursorShape.SizeAllCursor)
                    self.viewport().update()
            elif "resize" in d:
                d["T"] = self._resize_T(d, self.to_U(d["page"], pos), e.modifiers())
                self.viewport().update()
            return
        # rê chuột
        if self.tool in ("edit", "select"):
            c = pos + self._off()
            i = self.page_at(c)
            cur = Qt.CursorShape.ArrowCursor
            hov = None
            if i >= 0:
                u = self.to_U(i, pos)
                if self.tool == "edit":
                    hov = self.find_object(i, u)
                    if hov:
                        cur = Qt.CursorShape.SizeAllCursor if any(s.ref is hov.ref or s.ref == hov.ref for s in self.sel) else Qt.CursorShape.PointingHandCursor
                elif self._link(i, u) or self.annot_hit(i, u):
                    cur = Qt.CursorShape.PointingHandCursor
                elif self._char_at(i, u, True) is not None:
                    cur = Qt.CursorShape.IBeamCursor
                if self.sel and self.sel[0].page == i and self._resizable():
                    for k, h in enumerate(self._handles(self.rect_V(i, self._sel_rect()))):
                        if abs(h.x() - pos.x()) < 8 and abs(h.y() - pos.y()) < 8:
                            cur = [Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeVerCursor, Qt.CursorShape.SizeBDiagCursor, Qt.CursorShape.SizeHorCursor][k % 4]
            if self.viewport().cursor().shape() != cur:
                self.viewport().setCursor(cur)
            if (hov is None) != (self.hover is None) or (hov and self.hover and hov.ref is not self.hover.ref):
                self.hover = hov
                self.viewport().update()

    def mouseReleaseEvent(self, e):
        self.hold.stop()
        d, self.drag = self.drag, None
        if self.stroke:
            self._finish_stroke()
            return
        if not d:
            return
        if "pan" in d:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor if self.tool == "hand" else Qt.CursorShape.ArrowCursor)
        elif d.get("ke"):
            i, q = d["page"], QRectF(d["p0"], d["p1"]).normalized()
            keo = q.width() > 12 and q.height() > 12
            r = fitz.Rect(*((c - o) / self.z for c, o in zip((q.left(), q.top(), q.right(), q.bottom()), self._goc(i) * 2))) if keo else None
            QTimer.singleShot(0, lambda: self.keViet.emit(i, r, self.to_U(i, d["p0"])))
        elif d.get("rubber"):
            i = d["page"]
            a, b = self.to_U(i, d["p0"]), self.to_U(i, d["p1"])
            r = fitz.Rect(min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y))
            if d.get("rect"):
                if r.width > 4 / self.z and r.height > 4 / self.z:
                    QTimer.singleShot(0, lambda: self.rectDone.emit(d["rect"], i, r))
            elif d.get("crop"):
                if r.width > 20 and r.height > 20 and getattr(self, "crop_cb", None):
                    cb, self.crop_cb = self.crop_cb, None
                    cb(i, r)
            elif r.width > 3 / self.z or r.height > 3 / self.z:
                self._rubber(i, r, d.get("add"))
            self.viewport().update()
        elif d.get("seg"):
            i = d["page"]
            a, b = self.to_U(i, d["p0"]), self.to_U(i, d["p1"])
            if math.dist(a, b) * self.z > 8:
                QTimer.singleShot(0, lambda: self.segDone.emit(d["seg"], i, (a, b)))
        elif d.get("T"):
            self.apply_T(d["T"])
        elif d.get("erase") and d["begun"]:
            self.doc.end(sorted(d["pages"]))
        self.viewport().update()

    def mouseDoubleClickEvent(self, e):
        pos = e.position()
        i = self.page_at(pos + self._off())
        if i < 0:
            return
        u = self.to_U(i, pos)
        if self.tool == "poly" and self.poly:
            self._finish_poly()
            return
        if self.tool == "edit":
            h = self.find_object(i, u)
            self.drag = None
            if h and h.kind == "para":
                self.edit_para(i, h.ref, u)
            elif h and h.kind == "annot":
                self._edit_note(i, h.ref)
            elif h and h.kind == "field":
                self._fill(i, next(f for f in self.fields_of(i) if f[0] == h.ref))
        elif self.tool == "select":
            a = self.annot_hit(i, u)
            if a and a[1] == fitz.PDF_ANNOT_TEXT:
                self._edit_note(i, a[0])
                return
            ch = self._page_chars(i)
            k = self._char_at(i, u)
            if k is not None:
                a = b = k
                while a > 0 and ch[a - 1][0].strip() and ch[a - 1][2] == ch[k][2]:
                    a -= 1
                while b < len(ch) - 1 and ch[b + 1][0].strip() and ch[b + 1][2] == ch[k][2]:
                    b += 1
                self.txt = (i, a, b)
                self.viewport().update()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.z / PX * (1 + e.angleDelta().y() / 900), e.position())
            return
        px = e.pixelDelta()
        if not px.isNull():
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - px.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - px.y())
        else:
            super().wheelEvent(e)

    def viewportEvent(self, e):
        if e.type() == QEvent.Type.NativeGesture and e.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
            self.set_zoom(self.z / PX * (1 + e.value()), e.position())
            return True
        return super().viewportEvent(e)

    def keyPressEvent(self, e):
        k, m = e.key(), e.modifiers()
        step = 5 if m & Qt.KeyboardModifier.ShiftModifier else .5
        arrows = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        if self.sel and k in arrows and not m & Qt.KeyboardModifier.ControlModifier:
            dx, dy = arrows[k]
            self.apply_T(self._dich(self.sel[0].page, dx * step, dy * step))
        elif k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and (self.sel or self.poly):
            self.delete_sel()
        elif k == Qt.Key.Key_Escape:
            if self.poly:
                self._finish_poly()
            elif self.sel or self.txt:
                self.sel, self.txt = [], None
                self.selChanged.emit()
            else:
                e.ignore()
                return
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.poly:
            self._finish_poly()
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self.goto(self.cur - (2 if self.two else 1))
        elif k in (Qt.Key.Key_Right, Qt.Key.Key_PageDown, Qt.Key.Key_Space):
            self.goto(self.cur + (2 if self.two else 1))
        elif k == Qt.Key.Key_Home:
            self.goto(0)
        elif k == Qt.Key.Key_End:
            self.goto(len(self.rects) - 1)
        elif k == Qt.Key.Key_Up:
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - 60)
        elif k == Qt.Key.Key_Down:
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() + 60)
        else:
            e.ignore()
            return
        self.viewport().update()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        self.fileDropped.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def contextMenuEvent(self, e):
        m = QMenu(self)
        pos = QPointF(e.pos())
        i = self.page_at(pos + self._off())
        if self.txt:
            m.addAction("Sao chép", self.copy)
            m.addSeparator()
            m.addAction("Tô sáng", lambda: self.mark("hl"))
            m.addAction("Gạch chân", lambda: self.mark("underline"))
            m.addAction("Gạch sóng", lambda: self.mark("wave"))
            m.addAction("Gạch ngang", lambda: self.mark("strike"))
            m.addSeparator()
            m.addAction("Đánh dấu để che", lambda: self.mark("redact"))
        elif i >= 0:
            u = self.to_U(i, pos)
            h = self.annot_hit(i, u)
            o = self.find_object(i, u) if self.tool == "edit" else None
            if o and not any(s.ref is o.ref for s in self.sel):
                self.sel = [o]
                self.selChanged.emit()
                self.viewport().update()
            if o and o.kind == "para":
                m.addAction("Sửa chữ…", lambda: self.edit_para(i, o.ref, u))
            if h and h[1] in STYLABLE:                 # hình, nét vẽ: đổi kiểu nét, màu, độ dày… ngay tại chỗ
                xs = [x.ref for x in self.sel if x.kind == "annot" and x.page == i]
                self._style_menu(m, i, xs if h[0] in xs else [h[0]])
                m.addSeparator()
            if o and o.kind == "annot" and o.ref in self.o_viet(i):
                self.keMenu.emit(m, i, o.ref)
                m.addSeparator()
                m.addAction("Nhân bản", self.duplicate)
            elif o:
                m.addAction("Nhân bản", self.duplicate)
                m.addAction("Xoá", self.delete_sel)
            elif h:
                m.addAction("Xoá chú thích", lambda: self._del_annot(i, h[0]))
                if h[1] == fitz.PDF_ANNOT_TEXT:
                    m.addAction("Sửa ghi chú…", lambda: self._edit_note(i, h[0]))
            elif self.o_viet_hit(i, u):
                self.keMenu.emit(m, i, self.o_viet_hit(i, u)[0])
            elif self._link(i, u):
                m.addAction("Sửa liên kết…", lambda: self.linkMenu.emit(i, self._link(i, u)))
                m.addAction("Xoá liên kết", lambda: self.del_link(i, u))
            else:
                m.addAction("Chỉnh sửa nội dung (E)", lambda: self.set_tool("edit"))
                m.addAction("Thêm chữ ở đây", lambda: self.start_text(i, u))
                m.addSeparator()
                m.addAction("Vừa chiều rộng", lambda: self.set_fit("width"))
                m.addAction("Vừa trang", lambda: self.set_fit("page"))
        if not m.isEmpty():
            m.exec(e.globalPos())

    # ------------------------------------------------------------------ chọn chữ
    def _page_chars(self, i):
        if i not in self._chars:
            out = []
            from .ops import add_spaces
            raw = add_spaces(self.doc.d[i].get_text("rawdict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP))
            ln = 0
            for b in raw["blocks"]:
                for L in b.get("lines", ()):
                    for s in L["spans"]:
                        for c in s["chars"]:
                            out.append((c["c"], fitz.Rect(c["bbox"]), ln, b["number"] if "number" in b else 0))
                    ln += 1
            self._chars[i] = out
        return self._chars[i]

    def _char_at(self, i, u, strict=False):
        best, bd = None, 1e9
        for k, (c, r, *_ ) in enumerate(self._page_chars(i)):
            dx, dy = max(r.x0 - u.x, 0, u.x - r.x1), max(r.y0 - u.y, 0, u.y - r.y1)
            d = dx + 3 * dy
            if d < bd:
                best, bd = k, d
                if d == 0:
                    break
        return best if best is not None and (bd == 0 if strict else bd < 260) else None

    def _txt_rects(self):
        i, a, b = self.txt
        out = []
        last = None
        for c, r, ln, _ in self._page_chars(i)[a:b + 1]:
            if ln == last:
                out[-1] |= r
            else:
                out.append(fitz.Rect(r))
            last = ln
        return out

    def sel_text(self):
        if not self.txt:
            return ""
        i, a, b = self.txt
        s, last = "", None
        for c, r, ln, _ in self._page_chars(i)[a:b + 1]:
            if last is not None and ln != last:
                s += "\n"
            s += c
            last = ln
        return s

    def copy(self):
        if not self.doc.allow("copy"):
            self.message.emit(self.doc.why("copy"))
            return
        t = self.sel_text() or "\n".join(s.ref.text for s in self.sel if s.kind == "para")
        if t:
            QGuiApplication.clipboard().setText(t)
            self.message.emit(f"Đã sao chép {len(t)} ký tự.")

    def select_all(self):
        n = len(self._page_chars(self.cur))
        if n:
            self.txt = (self.cur, 0, n - 1)
            self.viewport().update()

    def mark(self, kind, color=None):
        if not self.txt:
            self.message.emit("Hãy dùng công cụ Chọn (Q), kéo bôi đen chữ rồi bấm nút này.")
            return
        i = self.txt[0]
        rs = [r for r in self._txt_rects() if r.width > .5]
        self.doc.begin("Tô sáng")
        pg = self.doc.d[i]
        if kind == "redact":
            from .extra import add_redact
            add_redact(self.doc.d, i, [r + (-.5, 0, .5, 0) for r in rs])
            self.txt = None
            self.doc.end([i])
            self.message.emit("Đã đánh dấu. Bấm “Xoá nội dung đã đánh dấu” ở thẻ Bảo vệ để xoá hẳn.")
            return
        a = {"hl": pg.add_highlight_annot, "underline": pg.add_underline_annot, "strike": pg.add_strikeout_annot, "wave": pg.add_squiggly_annot}[kind](rs)
        a.set_colors(stroke=color or (self.o.hcolor if kind == "hl" else self.o.color))
        a.update()
        self.doc.end([i])

    def _link(self, i, u):
        key = ("L", i)
        if key not in self._anc:
            self._anc[key] = self.doc.d[i].get_links()
        return next((l for l in self._anc[key] if l["from"].contains(u)), None)

    def del_link(self, i, u):
        l = self._link(i, u)
        if l:
            self.doc.begin("Xoá liên kết")
            self.doc.d[i].delete_link(next(x for x in self.doc.d[i].get_links() if x["xref"] == l["xref"]))
            self.doc.end([i])

    # ------------------------------------------------------------------ điền biểu mẫu
    def _fill(self, i, f):
        from . import overlay
        x, t, r = f
        W = fitz
        d = self.doc.d
        if t in (W.PDF_WIDGET_TYPE_CHECKBOX, W.PDF_WIDGET_TYPE_RADIOBUTTON):
            on = overlay.button_on(d, x)
            if t == W.PDF_WIDGET_TYPE_RADIOBUTTON and on:
                return
            self.doc.begin("Điền mẫu")
            overlay.set_button(d, x, not on)
            self.doc.end([i])
            return
        pg = d[i]
        w = next((q for q in pg.widgets() if q.xref == x), None)
        if w is None or (w.field_flags or 0) & W.PDF_FIELD_IS_READ_ONLY:
            return
        old = str(w.field_value or "")

        def save(v):
            if v == old:
                return
            self.doc.begin("Điền mẫu")
            try:
                overlay.fill_text(self.doc.d, i, x, v)
            except Exception as ex:
                self.doc.abort()
                self.doc.pagesChanged.emit(None)
                self.message.emit(f"Chưa điền được: {ex}")
                return
            self.doc.end([i])
        if t in (W.PDF_WIDGET_TYPE_COMBOBOX, W.PDF_WIDGET_TYPE_LISTBOX):
            m = QMenu(self)
            for c in w.choice_values or []:
                c = c if isinstance(c, str) else c[-1]
                m.addAction(c, lambda c=c: save(c))
            m.popup(self.viewport().mapToGlobal(self.rect_V(i, r).bottomLeft().toPoint()))
        elif t == W.PDF_WIDGET_TYPE_TEXT:
            multi = bool((w.field_flags or 0) & W.PDF_TX_FIELD_IS_MULTILINE)
            FieldEdit(self, self.rect_V(i, r), old, multi, save, max(11, (w.text_fontsize or 11) * self.z))
        elif t == W.PDF_WIDGET_TYPE_SIGNATURE:
            self.message.emit("Ô chữ kí số: dùng thẻ Bảo vệ → Kí số.")

    def _follow(self, l):
        if l["kind"] == fitz.LINK_GOTO:
            self.goto(l["page"])
        elif l["kind"] == fitz.LINK_URI:
            if QMessageBox.question(self, "PDF-HT", "Mở liên kết này trong trình duyệt?\n\n" + l["uri"]) == QMessageBox.StandardButton.Yes:
                from PySide6.QtGui import QDesktopServices
                from PySide6.QtCore import QUrl
                QDesktopServices.openUrl(QUrl(l["uri"]))

    # ------------------------------------------------------------------ chỉnh sửa đối tượng
    def _resizable(self):
        return bool(self.sel) and not any(s.kind == "annot" and dict((x, t) for x, t, _ in self.annots_of(s.page)).get(s.ref) in (annots.MARK | {fitz.PDF_ANNOT_TEXT}) for s in self.sel)

    def _resize_T(self, d, u, mod):
        r, k = d["r0"], d["resize"]
        ax = {0: r.x1, 6: r.x1, 7: r.x1, 2: r.x0, 3: r.x0, 4: r.x0}.get(k)
        ay = {0: r.y1, 1: r.y1, 2: r.y1, 4: r.y0, 5: r.y0, 6: r.y0}.get(k)
        ox = {0: r.x0, 6: r.x0, 7: r.x0, 2: r.x1, 3: r.x1, 4: r.x1}.get(k)
        oy = {0: r.y0, 1: r.y0, 2: r.y0, 4: r.y1, 5: r.y1, 6: r.y1}.get(k)
        sx = (u.x - ax) / (ox - ax) if ax is not None and abs(ox - ax) > .5 else 1
        sy = (u.y - ay) / (oy - ay) if ay is not None and abs(oy - ay) > .5 else 1
        if k % 2 == 0 and not mod & Qt.KeyboardModifier.ShiftModifier:
            sx = sy = max(sx, sy)
        sx, sy = max(.05, sx), max(.05, sy)
        ax, ay = ax if ax is not None else r.x0, ay if ay is not None else r.y0
        return fitz.Matrix(1, 0, 0, 1, -ax, -ay) * fitz.Matrix(sx, sy) * fitz.Matrix(1, 0, 0, 1, ax, ay)

    def _rubber(self, i, r, add):
        got = list(self.sel) if add else []
        for x, t, b in self.annots_of(i):
            if r.contains(b) and t not in annots.MARK:
                got.append(Sel(i, "annot", b, x))
        got += [Sel(i, "field", b, x) for x, t, b in self.fields_of(i) if r.contains(b)]
        tp = self.doc.text(i)
        if self.filter in ("all", "text"):
            got += [Sel(i, "para", q.rect, q) for q in tp.paras if r.x0 <= q.rect.x0 and r.x1 >= q.rect.x1 and r.y0 <= q.rect.y0 + 2 and r.y1 >= q.rect.y1 - 2]
        if self.filter != "text":
            for o in tp.model.objs:
                b = o.bbox
                if id(o) not in tp.attached and r.x0 <= b.x0 and r.x1 >= b.x1 and r.y0 <= b.y0 and r.y1 >= b.y1 and \
                        not (self.filter == "image" and o.kind == "path") and not (self.filter == "shape" and o.kind == "image"):
                    got.append(Sel(i, "obj", b, o))
        self.sel = got
        self.selChanged.emit()

    def _do(self, label, fn, reselect=None):
        """Chạy fn(i, tp) với hoàn tác; lỗi thì trả lại như cũ."""
        i = self.sel[0].page
        try:
            fn(i)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            self.doc.abort()
            self.doc.pagesChanged.emit(None)
            self.message.emit(f"Chưa thực hiện được: {ex}")
            return False
        self.doc.end([i])
        if reselect:
            self._reselect(i, reselect)
        return True

    def _reselect(self, i, targets):
        """targets: [(kind, rect)] → chọn lại đối tượng sau khi ghi."""
        out = []
        tp = self.doc.text(i)
        for kind, r in targets:
            c = lambda b: abs(b.x0 - r.x0) + abs(b.y0 - r.y0) + abs(b.x1 - r.x1) + abs(b.y1 - r.y1)
            if kind == "para":
                pool = [(c(q.rect), Sel(i, "para", q.rect, q)) for q in tp.paras]
            elif kind == "obj":
                pool = [(c(o.bbox), Sel(i, "obj", o.bbox, o)) for o in tp.model.objs]
            elif kind == "field":
                pool = [(c(b), Sel(i, "field", b, x)) for x, t, b in self.fields_of(i)]
            else:
                pool = [(c(b), Sel(i, "annot", b, x)) for x, t, b in self.annots_of(i)]
            pool.sort(key=lambda t: t[0])
            if pool and pool[0][0] < 40 and all(pool[0][1].ref is not s.ref for s in out):
                out.append(pool[0][1])
        self.sel = out
        self.selChanged.emit()
        self.viewport().update()

    def apply_T(self, T):
        if not self.sel:
            return
        i = self.sel[0].page
        tg = [(s.kind, s.rect * T) for s in self.sel]
        from .overlay import set_rect
        kinds = {s.kind for s in self.sel}
        sel = list(self.sel)
        self.doc.begin("Di chuyển")

        def go(i):
            pg = self.doc.d[i]
            if kinds - {"annot", "field"}:
                tp = self._model_for(i, sel)
                tp.prepare()
                for s in sel:
                    if s.kind == "para":
                        tp.transform_para(s.ref, T)
                    elif s.kind == "obj":
                        tp.model.edit_obj(s.ref, Edit(T=T))
                w = tp.finish()
                if w:
                    self.message.emit("Một vài ký tự đặc biệt không di chuyển được.")
            for s in sel:
                if s.kind == "annot":
                    a = pg.load_annot(s.ref)
                    if a:
                        annots.apply_T(pg, a, T)
                elif s.kind == "field":
                    set_rect(pg, s.ref, s.rect * T)
        self._do("Di chuyển", go, tg)

    def _model_for(self, i, sel):
        tp = self.doc.text(i)
        return tp

    def delete_sel(self):
        if self.poly:
            self.poly = None
            return
        if not self.sel:
            return
        sel = list(self.sel)
        self.doc.begin("Xoá")

        def go(i):
            pg = self.doc.d[i]
            tp = self.doc.text(i)
            if any(s.kind in ("para", "obj") for s in sel):
                tp.prepare()
            for s in sel:
                if s.kind == "para":
                    tp.transform_para(s.ref, delete=True)
                elif s.kind == "obj":
                    tp.model.edit_obj(s.ref, Edit(delete=True))
            if any(s.kind in ("para", "obj") for s in sel):
                tp.finish()
            for s in sel:
                if s.kind == "annot":
                    a = pg.load_annot(s.ref)
                    if a:
                        pg.delete_annot(a)
                elif s.kind == "field":
                    w = next((q for q in pg.widgets() if q.xref == s.ref), None)
                    if w:
                        pg.delete_widget(w)
        if self._do("Xoá", go):
            self.message.emit(f"Đã xoá {len(sel)} đối tượng.")

    def duplicate(self):
        """Nhân bản phần đang chọn (giữ nguyên dạng vector)."""
        if not self.sel:
            return
        i = self.sel[0].page
        sel = list(self.sel)
        self.doc.begin("Nhân bản")
        T = self._dich(i, 14, 14)
        tg = [(s.kind, s.rect * T) for s in sel]

        def go(i):
            pg = self.doc.d[i]
            src = fitz.open("pdf", self.doc.snap())
            for s in sel:
                if s.kind == "annot":
                    a = pg.load_annot(s.ref)
                    sp = annots.spec_of(a) if a else None
                    if sp:
                        annots.create(pg, annots.transform(sp, T))
                    elif a and a.type[0] == fitz.PDF_ANNOT_STAMP:
                        annots.copy_stamp(pg, a, T)
                elif s.kind != "field":
                    r = s.rect + (-1, -1, 1, 1)
                    # bản nguồn chỉ còn đối tượng được chọn
                    from .textmodel import TextPage
                    one = fitz.open()
                    one.insert_pdf(src, from_page=i, to_page=i, annots=False)
                    p1 = one[0]
                    if p1.rotation:
                        p1.set_rotation(0)
                    tp = TextPage(one, p1)
                    tp.prepare()
                    for q in tp.paras:
                        if not (s.kind == "para" and abs(q.rect.x0 - s.rect.x0) + abs(q.rect.y0 - s.rect.y0) < 1.5):
                            tp.transform_para(q, delete=True)
                    keep = {id(o) for q in tp.paras for t in q.toks for o in t.objs}
                    for o in tp.model.objs:
                        ok = s.kind == "obj" and o.kind == s.ref.kind and o.i0 == s.ref.i0 and o.cont.xref == s.ref.cont.xref if s.kind == "obj" else False
                        if not ok and id(o) not in keep:
                            tp.model.edit_obj(o, Edit(delete=True))
                    tp.finish()
                    pg.show_pdf_page(fitz.Rect(r) * T, one, 0, clip=r)
        self._do("Nhân bản", go, [("annot" if k == "annot" else "obj", r) for k, r in tg])

    def edit_para(self, i, para, u=None):
        if not para.editable and u is not None and self.doc.d[i].rotation and self.doc.allow("edit"):
            # chữ nhìn thẳng nhưng nằm trên trang mang cờ xoay: dựng thẳng trang rồi sửa như thường
            tim = lambda tp, p: next((q for q in tp.paras if q.editable and (q.rect + (-2, -1, 2, 1)).contains(p)), None)
            p = fitz.Point(u) * self.doc.d[i].rotation_matrix
            one = overlay.thu_dung_thang(self.doc.d, i)
            if one and tim(TextPage(one, one[0]), p):
                self.doc.begin("Dựng thẳng trang")
                overlay.dung_thang(self.doc.d, i)
                self.doc.end([i])
                q = tim(self.doc.text(i), p)
                if q:
                    self.edit_para(i, q, p)
                    return
        if not para.editable:
            self.message.emit("Công thức riêng / chữ xoay: kéo để di chuyển, kéo ô vuông để co giãn, Delete để xoá.")
            return
        if not self.doc.allow("edit"):
            self.message.emit(self.doc.why("edit"))
            return
        tp = self.doc.text(i)
        if para not in tp.paras:
            return
        if u is not None:                 # nháy đúp đúng vào công thức → sửa từng kí hiệu
            for t in list(para.toks):
                if t.math and t.subs and t.rect.contains(fitz.Point(u)):
                    tp.explode(para, t)
                    self.message.emit("Đang sửa từng kí hiệu trong công thức.")
                    break
        rv = self.rect_V(i, para.rect)
        ed = InlineEditor(self, rv, self.z, para, lambda r: self._crop(i, r))
        self.editor = ed
        self.sel = []
        self.selChanged.emit()

        def fin(rows):
            self.editor = None
            if rows is None:
                self.doc._tp.pop(i, None)
                return
            self.doc.begin("Sửa chữ")
            try:
                tp.prepare()
                tp.change(para, rows)
                warn = tp.finish()
            except Exception as ex:
                import traceback
                traceback.print_exc()
                self.doc.abort()
                self.doc.pagesChanged.emit(None)
                self.message.emit(f"Chưa sửa được: {ex}")
                return
            over = tp.overflow
            self.doc.end([i])
            self.message.emit("Đã sửa chữ." + (" Đoạn dài thêm dòng, thầy kiểm tra phần bên dưới." if over else "")
                              + (" Một vài ký tự không xoá được." if warn else ""))
            self.setFocus()
        ed.done.connect(fin)

    def commit_editor(self):
        if self.editor:
            self.editor.commit()

    def apply_style(self, **kw):
        """Nút Áp dụng: đổi font/cỡ/màu cho đối tượng đang chọn."""
        if self.editor:
            self.editor.set_style(kw.get("family"), kw.get("size"), kw.get("color"))
            return
        ps = [s for s in self.sel if s.kind == "para"]
        ob = [s for s in self.sel if s.kind == "obj"]
        an = [s for s in self.sel if s.kind == "annot"]
        if not self.sel:
            self.message.emit("Hãy chọn một đoạn chữ (công cụ Chỉnh sửa – phím E) trước.")
            return
        i = self.sel[0].page
        tg = [(s.kind, s.rect) for s in self.sel]
        self.doc.begin("Định dạng")

        def go(i):
            tp = self.doc.text(i)
            tp.prepare()
            for s in ps:
                tp.restyle(s.ref, **kw)
            if kw.get("color") is not None:
                for s in ob:
                    tp.model.edit_obj(s.ref, Edit(color=kw["color"]))
            tp.finish()
            pg = self.doc.d[i]
            for s in an:
                a = pg.load_annot(s.ref)
                sp = annots.spec_of(a) if a else None
                if sp and kw.get("color") is not None:
                    sp["color"] = kw["color"]
                    pg.delete_annot(a)
                    annots.create(pg, sp)
        self._do("Định dạng", go, tg)

    def start_text(self, i, u):
        if not self.doc.allow("edit"):
            self.message.emit(self.doc.why("edit"))
            return
        st = Style(self.o.family or "Times New Roman", self.o.fsize, self.o.bold, self.o.italic, False, self.o.fcolor)
        v = self.to_V(i, (u.x, u.y))
        ed = InlineEditor(self, QRectF(v.x(), v.y() - st.size * self.z, 200, st.size * self.z * 1.5), self.z, None, None, st)
        self.editor = ed

        def fin(rows):
            self.editor = None
            if rows is None:
                return
            pg = self.doc.d[i]
            rot, derot = pg.rotation, pg.derotation_matrix
            goc = fitz.Point(u) * pg.rotation_matrix        # điểm bấm theo mắt nhìn: chữ luôn đứng thẳng
            ins = []
            for k, row in enumerate(rows):
                x, y = goc.x, goc.y + k * st.size * 1.3
                k2 = 0
                while k2 < len(row):
                    it = row[k2]
                    txt = ""
                    while k2 < len(row) and row[k2].style == it.style:
                        txt += row[k2].ch
                        k2 += 1
                    s = it.style
                    path = fonts.family_file(s.family or st.family, s.bold, s.italic)
                    from .textmodel import font_obj
                    ins.append((x, y, txt, path, s.size, s.color or st.color or (0, 0, 0)))
                    x += font_obj(path).text_length(txt, s.size)
            thang = rot and overlay.thu_dung_thang(self.doc.d, i) is not None
            self.doc.begin("Thêm chữ")
            pg = self.doc.d[i]
            if thang:                                       # để sau này nháy đúp sửa được chữ vừa thêm
                overlay.dung_thang(self.doc.d, i)
                rot = 0
            try:
                pg.wrap_contents()
            except Exception:
                pass
            if rot:
                ins = [(*(fitz.Point(x, y) * derot), *kh) for x, y, *kh in ins]
            put_texts(pg, ins, rot)
            self.doc.end([i])
            self.message.emit("Đã thêm chữ. Dùng công cụ Chỉnh sửa (E) để di chuyển.")
        ed.done.connect(fin)

    # ------------------------------------------------------------------ vẽ
    # ------------------------------------------------------------------ đổi kiểu hình bằng chuột phải
    def _style_menu(self, m, i, xs):
        pg = self.doc.d[i]
        aa = [a for a in (pg.load_annot(x) for x in xs) if a]
        if not aa:
            return
        a0 = aa[0]
        b, c = a0.border or {}, a0.colors or {}
        w0, dash0 = b.get("width", 1) or 1, list(b.get("dashes") or [])
        types = {a.type[0] for a in aa}
        sw = lambda f: lambda: self._restyle(i, xs, f)
        if len(aa) > 1:
            m.addSection(f"{len(aa)} hình đang chọn")

        def pick(menu, items, cur, f):
            for t, v in items:
                act = menu.addAction(t, sw(lambda a, v=v: f(a, v)))
                act.setCheckable(True)
                act.setChecked(cur == v)

        def kieu(a):
            d = list((a.border or {}).get("dashes") or [])
            return "liền" if not d else "chấm" if d[0] <= max(1.5, ((a.border or {}).get("width") or 1)) else "đứt"
        mm = m.addMenu(icons.icon("line", 16), "Kiểu nét")
        pick(mm, [("━━━  Nét liền", "liền"), ("╍╍╍  Nét đứt", "đứt"), ("┈┈┈  Chấm chấm", "chấm")], kieu(a0), lambda a, v: self._set_dash(a, v))
        mm = m.addMenu("Độ dày")
        pick(mm, [(f"{x:g} pt", x) for x in (0.5, 1, 1.5, 2, 3, 4, 6)], round(w0 * 2) / 2, lambda a, v: self._set_width(a, v))
        mm = m.addMenu("Màu nét")
        cur = tuple(round(x, 2) for x in (c.get("stroke") or (0, 0, 0)))
        pick(mm, MAU, next((v for _, v in MAU if tuple(round(x, 2) for x in v) == cur), None), lambda a, v: a.set_colors(stroke=v, fill=(a.colors or {}).get("fill") or None))
        mm.addSeparator()
        mm.addAction("Màu khác…", lambda: self._other_color(i, xs, "stroke"))
        if types & {fitz.PDF_ANNOT_SQUARE, fitz.PDF_ANNOT_CIRCLE, fitz.PDF_ANNOT_POLYGON}:
            mm = m.addMenu("Màu nền (tô)")
            fl = c.get("fill")
            nhat = lambda v: tuple(1 - (1 - x) * .25 for x in v)
            pick(mm, [("Không tô", None)] + [(t + " nhạt", nhat(v)) for t, v in MAU[1:6]] + [(t + " đậm", v) for t, v in MAU[1:3]],
                 tuple(fl) if fl else None, lambda a, v: self._set_fill(a, v))
            mm.addSeparator()
            mm.addAction("Màu khác…", lambda: self._other_color(i, xs, "fill"))
        if types & {fitz.PDF_ANNOT_LINE, fitz.PDF_ANNOT_POLY_LINE}:
            mm = m.addMenu("Mũi tên")
            le = tuple(a0.line_ends or (0, 0))
            A, N = fitz.PDF_ANNOT_LE_OPEN_ARROW, fitz.PDF_ANNOT_LE_NONE
            cur = "0" if not any(le) else "2" if all(le) else "1"
            pick(mm, [("Không có", "0"), ("Ở cuối", "1"), ("Hai đầu", "2")], cur,
                 lambda a, v: a.set_line_ends(A if v == "2" else N, A if v != "0" else N) if a.type[0] in (fitz.PDF_ANNOT_LINE, fitz.PDF_ANNOT_POLY_LINE) else None)
        mm = m.addMenu("Độ trong")
        op = a0.opacity if 0 <= a0.opacity <= 1 else 1
        pick(mm, [("Đậm (100%)", 1.0), ("75%", .75), ("50%", .5), ("25%", .25)], round(op * 4) / 4, lambda a, v: a.set_opacity(v))

    @staticmethod
    def _dashes(w, v):
        w = max(.5, w)
        return [] if v == "liền" else [max(3, round(w * 4)), max(2, round(w * 2.5))] if v == "đứt" else [max(1, round(w * .8)), max(2, round(w * 2.2))]

    def _set_dash(self, a, v):
        b = a.border or {}
        a.set_border(width=b.get("width", 1) or 1, dashes=self._dashes(b.get("width", 1) or 1, v))

    def _set_width(self, a, w):
        d = list((a.border or {}).get("dashes") or [])
        kind = "liền" if not d else "chấm" if d[0] <= max(1.5, (a.border or {}).get("width", 1) or 1) else "đứt"
        a.set_border(width=w, dashes=self._dashes(w, kind))

    def _set_fill(self, a, v):
        st = (a.colors or {}).get("stroke") or (0, 0, 0)
        a.set_colors(stroke=st, fill=v if v else [])

    def _other_color(self, i, xs, which):
        from PySide6.QtWidgets import QColorDialog
        q = QColorDialog.getColor(QColor(theme.BUR), self, "Chọn màu")
        if q.isValid():
            v = (q.redF(), q.greenF(), q.blueF())
            if which == "stroke":
                self._restyle(i, xs, lambda a: a.set_colors(stroke=v, fill=(a.colors or {}).get("fill") or None))
            else:
                self._restyle(i, xs, lambda a: self._set_fill(a, v))

    def _restyle(self, i, xs, f):
        self.doc.begin("Đổi kiểu hình")
        try:
            pg = self.doc.d[i]
            for x in xs:
                a = pg.load_annot(x)
                if a:
                    f(a)
                    a.update()
        except Exception as ex:
            self.doc.abort()
            self.doc.pagesChanged.emit(None)
            self.message.emit(f"Chưa đổi được: {ex}")
            return
        self.doc.end([i])
        self.viewport().update()

    def _ruler_edge(self, pos):
        for w in self.viewport().children():
            f = getattr(w, "edge_at", None)
            if f:
                pj = f(pos)
                if pj:
                    return pj
        return None

    def _snap(self, i, u, start=None, mod=None, tool=""):
        u = fitz.Point(u)
        if self.o.snap_pt:
            best, bd = None, 9 / self.z
            pg = self.doc.d[i]
            for x, t, r in self.annots_of(i):
                if t in annots.MARK:
                    continue
                if not (r.x0 - 12 <= u.x <= r.x1 + 12 and r.y0 - 12 <= u.y <= r.y1 + 12):
                    continue
                a = pg.load_annot(x)
                if t in (fitz.PDF_ANNOT_LINE, fitz.PDF_ANNOT_POLYGON, fitz.PDF_ANNOT_POLY_LINE):
                    c = list(a.vertices or [])
                    c += [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(c, c[1:])]
                elif t == fitz.PDF_ANNOT_CIRCLE:
                    c = [((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), (r.x0, (r.y0 + r.y1) / 2), (r.x1, (r.y0 + r.y1) / 2), ((r.x0 + r.x1) / 2, r.y0), ((r.x0 + r.x1) / 2, r.y1)]
                elif t == fitz.PDF_ANNOT_SQUARE:
                    c = [(r.x0, r.y0), (r.x1, r.y0), (r.x0, r.y1), (r.x1, r.y1)]
                else:
                    continue
                for q in c:
                    dd = math.dist(q[:2], (u.x, u.y))
                    if dd < bd:
                        best, bd = q, dd
            if best:
                return fitz.Point(*best[:2])
            if self.o.grid:
                g = self.o.grid_size
                q = (round(u.x / g) * g, round(u.y / g) * g)
                if math.dist(q, (u.x, u.y)) < 6 / self.z:
                    return fitz.Point(*q)
        if start is not None and (self.o.snap_angle or (mod is not None and mod & Qt.KeyboardModifier.ShiftModifier)):
            dx, dy = u.x - start[0], u.y - start[1]
            if tool in ("rect", "oval", "para") or tool.startswith("shape:"):
                if mod is not None and mod & Qt.KeyboardModifier.ShiftModifier:
                    s = max(abs(dx), abs(dy))
                    return fitz.Point(start[0] + math.copysign(s, dx), start[1] + math.copysign(s, dy))
            elif tool in ("line", "arrow", "darrow", ""):
                L = math.hypot(dx, dy)
                a = math.radians(round(math.degrees(math.atan2(dy, dx)) / 15) * 15)
                return fitz.Point(start[0] + L * math.cos(a), start[1] + L * math.sin(a))
        return u

    def _stroke_spec(self, preview=False):
        s = self.stroke
        t, P = s["tool"], s["pts"]
        b = dict(color=self.o.color, width=self.o.width, dash=self.o.dash, fill=self.o.fill)
        if t == "pen":
            if s["rec"]:
                return dict(b, **s["rec"])
            return dict(b, kind="ink", strokes=[P if preview else annots.smooth(P)], dash=self.o.dash)
        if t == "marker":
            return dict(kind="ink", strokes=[P if preview else annots.smooth(P)], color=self.o.hcolor, width=14, opacity=.38)
        a, c = P[0], P[-1]
        x0, y0, x1, y1 = min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1])
        if t in ("line", "arrow", "darrow"):
            return dict(b, kind="line", pts=[a, c], end=t != "line", start=t == "darrow")
        if t in ("rect", "oval"):
            return dict(b, kind=t, pts=[a, c])
        if t == "tri":
            return dict(b, kind="poly", pts=[((x0 + x1) / 2, y0), (x0, y1), (x1, y1)])
        if t == "para":
            d = .25 * (x1 - x0)
            return dict(b, kind="poly", pts=[(x0 + d, y0), (x1, y0), (x1 - d, y1), (x0, y1)])
        if t == "star":
            return dict(b, kind="poly", pts=annots.shape_strokes("Ngôi sao", fitz.Rect(x0, y0, x1, y1))[0][:-1])
        st = annots.shape_strokes(t[6:], fitz.Rect(x0, y0, x1, y1))
        return dict(b, kind="ink", strokes=st, dash=False)

    def _finish_stroke(self):
        s = self.stroke
        if len(s["pts"]) < 2:
            if s["tool"] in ("pen", "marker"):
                x, y = s["pts"][0]
                s["pts"].append((x + .4, y + .4))
            else:
                self.stroke = None
                return
        if s["tool"] not in ("pen", "marker") and math.dist(s["pts"][0], s["pts"][-1]) < 3:
            self.stroke = None
            self.viewport().update()
            return
        spec = self._stroke_spec()
        i = s["page"]
        self.add_annot(i, spec)
        # giữ nét xem trước tới khi trang vẽ xong để không nháy
        self.cache[i] = (self._key(i), self._render(i, self._scale(i)))
        self.stroke = None
        self.viewport().update()

    def add_annot(self, i, spec):
        self.doc.begin("Vẽ")
        try:
            annots.create(self.doc.d[i], spec)
        except Exception as ex:
            self.doc.abort()
            self.doc.pagesChanged.emit(None)
            self.message.emit(f"Chưa vẽ được: {ex}")
            return
        self.doc.end([i])

    def _hold(self):
        if self.stroke and self.stroke["tool"] == "pen" and not self.stroke["rec"]:
            r = annots.recognize(self.stroke["pts"])
            if r:
                self.stroke["rec"] = r
                self.viewport().update()
                self.message.emit("Đã nắn nét thành hình chuẩn.")

    def _finish_poly(self, closed=False):
        if not self.poly:
            return
        q, self.poly = self.poly, None
        pts = [p for k, p in enumerate(q["pts"]) if k == 0 or math.dist(p, q["pts"][k - 1]) > .5]
        if len(pts) >= 2:
            self.add_annot(q["page"], dict(kind="poly" if closed and len(pts) > 2 else "polyline", pts=pts, color=self.o.color, width=self.o.width,
                                           dash=self.o.dash, fill=self.o.fill if closed else None))
        self.viewport().update()

    def _erase(self, i, u):
        h = self.annot_hit(i, (u.x, u.y), 9 / self.z)
        if not h:
            return
        d = self.drag
        if not d["begun"]:
            self.doc.begin("Tẩy")
            d["begun"], d["pages"] = True, set()
        pg = self.doc.d[i]
        a = pg.load_annot(h[0])
        if a:
            pg.delete_annot(a)
        d["pages"].add(i)
        self._anc.pop(i, None)
        self.doc.prev[i] = self.doc.prev.get(i, 0) + 1
        self.rt.start(0)

    def _del_annot(self, i, x):
        self.doc.begin("Xoá chú thích")
        a = self.doc.d[i].load_annot(x)
        if a:
            self.doc.d[i].delete_annot(a)
        self.doc.end([i])

    def clear_annots(self, pages):
        todo = [i for i in pages if self.doc.d[i].first_annot]
        giu = {i: self.o_viet(i) for i in todo}
        if any(len(self.annots_of(i)) > len(giu[i]) for i in todo):      # còn nét bút thì chỉ xoá nét, để lại ô ly viết tiếp
            todo = [i for i in todo if len(self.annots_of(i)) > len(giu[i])]
            if any(giu[i] for i in todo):
                self.message.emit("Đã xoá nét vẽ, giữ lại ô viết. Bấm xoá lần nữa để bỏ luôn ô viết.")
        else:
            giu = {}
        if not todo:
            self.message.emit("Không có nét vẽ hay chú thích nào.")
            return
        self.doc.begin("Xoá chú thích")
        for i in todo:
            pg = self.doc.d[i]
            for x in [a.xref for a in pg.annots()]:
                if x not in giu.get(i, ()):
                    pg.delete_annot(pg.load_annot(x))
        self.doc.end(todo)

    def _add_note(self, i, u):
        t, ok = QInputDialog.getMultiLineText(self, "Ghi chú", "Nội dung ghi chú:")
        if ok and t.strip():
            self.doc.begin("Ghi chú")
            a = self.doc.d[i].add_text_annot((u.x, u.y), t, icon="Note")
            a.set_colors(stroke=(.88, .66, .23))
            a.set_info(title="PDF-HT", content=t)
            a.update()
            self.doc.end([i])

    def _edit_note(self, i, x):
        a = self.doc.d[i].load_annot(x)
        if not a or a.type[0] != fitz.PDF_ANNOT_TEXT:
            return
        t, ok = QInputDialog.getMultiLineText(self, "Ghi chú", "Nội dung ghi chú:", a.info.get("content", ""))
        if ok:
            self.doc.begin("Ghi chú")
            a = self.doc.d[i].load_annot(x)
            a.set_info(content=t)
            a.update()
            self.doc.end([i])

    def _laser_tick(self):
        now = time.time()
        self.laser_pts = [q for q in self.laser_pts if now - q[1] < .7]
        self.viewport().update()
        if not self.laser_pts:
            self.lt.stop()

    def leaveEvent(self, e):
        self.hover = None
        self.viewport().update()

    # ------------------------------------------------------------------ chèn
    def center_U(self):
        """Điểm giữa phần đang nhìn thấy, trên trang hiện tại."""
        i = self.cur
        r = self.rects[i]
        o = self._off()
        vis = r.intersected(QRectF(o.x(), o.y(), self.viewport().width(), self.viewport().height()))
        c = vis.center() if not vis.isEmpty() else r.center()
        return i, self.to_U(i, c - o)

    def insert_pdf_object(self, src, w=None):
        """Đặt trang 1 của src (công thức) vào giữa màn hình."""
        i, u = self.center_U()
        k = (w / src[0].rect.width) if w else 1
        src = overlay.turned(src, self.doc.d[i].rotation)
        r = src[0].rect
        box = fitz.Rect(u.x - r.width * k / 2, u.y - r.height * k / 2, u.x + r.width * k / 2, u.y + r.height * k / 2)
        self.doc.begin("Chèn")
        pg = self.doc.d[i]
        try:
            pg.wrap_contents()
        except Exception:
            pass
        pg.show_pdf_page(box, src, 0)
        self.doc.end([i])
        self.set_tool("edit")
        self._reselect(i, [("obj", box)])

    def insert_image(self, path):
        i, u = self.center_U()
        pm = fitz.open(path)
        r = pm[0].rect
        pm.close()
        W, H = self.doc.d[i].rect.width, self.doc.d[i].rect.height
        k = min(1, .5 * W / r.width, .45 * H / r.height)
        w, h = r.width * k, r.height * k
        if self.doc.d[i].rotation % 180:
            w, h = h, w
        box = fitz.Rect(u.x - w / 2, u.y - h / 2, u.x + w / 2, u.y + h / 2)
        self.doc.begin("Chèn ảnh")
        pg = self.doc.d[i]
        try:
            pg.wrap_contents()
        except Exception:
            pass
        x = pg.insert_image(box, filename=path, rotate=pg.rotation)
        for q in (x, int((self.doc.d.xref_get_key(x, "SMask")[1].split() or ["0"])[0]) if self.doc.d.xref_get_key(x, "SMask")[0] == "xref" else 0):
            if q and self.doc.d.xref_get_key(q, "Filter")[0] == "null":      # nén lại để lưu & hoàn tác nhẹ
                self.doc.d.update_stream(q, self.doc.d.xref_stream(q), compress=True)
        self.doc.end([i])
        self.set_tool("edit")
        self._reselect(i, [("obj", box)])

    # ------------------------------------------------------------------ tìm
    def show_hit(self, k):
        if not self.hits:
            return
        self.hit_i = k % len(self.hits)
        h = self.hits[self.hit_i]
        i = h["page"]
        r = self.rect_V(i, h["rect"])
        if r.top() < 60 or r.bottom() > self.viewport().height() - 60 or r.left() < 0 or r.right() > self.viewport().width():
            o = self._off()
            self.verticalScrollBar().setValue(int(r.center().y() + o.y() - self.viewport().height() * .4))
            if r.left() < 0 or r.right() > self.viewport().width():
                self.horizontalScrollBar().setValue(int(r.center().x() + o.x() - self.viewport().width() / 2))
        self._set_cur(i)
        self.viewport().update()
        self.hitChanged.emit()
