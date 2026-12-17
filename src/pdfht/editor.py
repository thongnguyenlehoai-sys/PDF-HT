"""Ô sửa chữ ngay trên trang. Công thức hiện dạng ảnh nên không thể bị vỡ."""
from PySide6.QtCore import Qt, QRectF, Signal, QUrl, QTimer, QPoint
from PySide6.QtGui import (QTextCharFormat, QTextCursor, QFont, QColor, QTextImageFormat, QTextDocument, QFontDatabase,
                           QTextFormat, QKeySequence, QImage, QPainter)
from PySide6.QtWidgets import QTextEdit, QFrame, QVBoxLayout, QHBoxLayout, QWidget
from . import theme, fonts
from .theme import PopButton
from .textmodel import Item, Style

PROP = QTextFormat.Property.UserProperty + 7
_fam = {}


def qt_family(path):
    if path not in _fam:
        i = QFontDatabase.addApplicationFont(path) if path.startswith(fonts.LM) else -1
        fs = QFontDatabase.applicationFontFamilies(i) if i >= 0 else []
        _fam[path] = fs[0] if fs else None
    return _fam[path]


def family_for(tok):
    p = fonts.match(tok.font, tok.bold, tok.italic, serif=bool(tok.flags & 4))
    f = qt_family(p)
    if f:
        return f
    n = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    for k in ("Times New Roman", "Arial Narrow", "Arial", "Courier New", "Verdana", "Tahoma", "Georgia", "Calibri"):
        if n.startswith(k):
            return k
    return "Times New Roman" if tok.flags & 4 else "Arial"


class _Edit(QTextEdit):
    def __init__(self, owner):
        super().__init__(owner)
        self.o = owner

    def keyPressEvent(self, e):
        c = e.modifiers() & Qt.KeyboardModifier.ControlModifier
        if e.key() == Qt.Key.Key_Escape:
            self.o.cancel()
            return
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and c:
            self.o.commit()
            return
        if c and e.key() == Qt.Key.Key_B:
            self.o.toggle("bold")
            return
        if c and e.key() == Qt.Key.Key_I:
            self.o.toggle("italic")
            return
        if c and e.key() == Qt.Key.Key_U:
            self.o.toggle("underline")
            return
        super().keyPressEvent(e)

    def insertFromMimeData(self, src):
        if src.hasFormat("text/html") and "pdfht-tok" not in src.html():
            self.textCursor().insertText(src.text())
        else:
            self.textCursor().insertText(src.text())

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.o.lost_focus(e.reason())


class InlineEditor(QFrame):
    done = Signal(object)        # list[list[Item]] hoặc None

    def __init__(self, view, rectf, px_per_pt, para=None, crop=None, style=None):
        super().__init__(view.viewport())
        self.para, self.z, self.finished = para, px_per_pt, False
        self.style0 = style or Style(size=13)
        self.setStyleSheet(f"InlineEditor{{background:#fff; border:2px solid {theme.BUR}; border-radius:10px;}}")
        v = QVBoxLayout(self)
        v.setContentsMargins(3, 3, 3, 3)
        v.setSpacing(2)
        self.e = _Edit(self)
        self.e.setStyleSheet("QTextEdit{border:0; border-radius:6px; padding:0; background:#fff; font-size:unset;}")
        self.e.document().setDocumentMargin(3)
        self.e.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self.e.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        v.addWidget(self.e)
        h = QHBoxLayout()
        h.setSpacing(0)
        h.addStretch()
        for t, ic, k, tip, fn in (("", "close", "icon", "Huỷ (Esc)", self.cancel), ("Xong", "check", "primary", "Xong (⌘↩ hoặc bấm ra ngoài)", self.commit)):
            b = PopButton(t, ic, k, tip, fn)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            h.addWidget(b)
        v.addLayout(h)
        self.toks = []
        self.init = {}
        if para is not None:
            self._fill(crop)
        else:
            f = QTextCharFormat()
            ft = QFont(qt_family(fonts.family_file(self.style0.family or "Times New Roman", False, False)) or self.style0.family or "Times New Roman")
            ft.setPixelSize(max(8, int(self.style0.size * self.z)))
            ft.setBold(self.style0.bold)
            ft.setItalic(self.style0.italic)
            f.setFont(ft)
            if self.style0.color:
                f.setForeground(QColor.fromRgbF(*self.style0.color))
            self.e.setCurrentCharFormat(f)
            self.fmt0 = f
        doc = self.e.document()
        w = max(rectf.width() + 60, doc.idealWidth() + 30, 240)
        hgt = max(min(rectf.height() + 14, doc.size().height() * 1.6 + 40), doc.size().height() + 10, 38)
        vw, vh = view.viewport().width(), view.viewport().height()
        w, hgt = min(w, vw - 20), min(hgt, vh - 80)
        x = max(4, min(rectf.x() - 8, vw - w - 10))
        y = max(4, min(rectf.y() - 8, vh - hgt - 60))
        self.setGeometry(int(x), int(y), int(w + 8), int(hgt + 52))
        sh = theme.QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(26)
        sh.setOffset(0, 5)
        sh.setColor(QColor(90, 11, 34, 110))
        self.setGraphicsEffect(sh)
        self.show()
        self.raise_()
        self.e.setFocus()
        QTimer.singleShot(0, self.e.setFocus)

    def _fill(self, crop):
        cur = self.e.textCursor()
        doc = self.e.document()
        for ri, r in enumerate(self.para.rows):
            if ri:
                cur.insertBlock()
            for t in r.toks:
                k = len(self.toks)
                self.toks.append(t)
                if t.math and t.subs:
                    img = crop(t.rect) if crop else None
                    if img is not None:
                        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(f"m:{k}"), img)
                        f = QTextImageFormat()
                        f.setName(f"m:{k}")
                        f.setWidth(t.rect.width * self.z)
                        f.setHeight(t.rect.height * self.z)
                        f.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
                        f.setProperty(PROP, k)
                        f.setToolTip("Công thức – giữ nguyên khi sửa. Nháy đúp vào công thức trên trang để sửa từng kí hiệu.")
                        cur.insertImage(f)
                        continue
                f = QTextCharFormat()
                ft = QFont(family_for(t))
                ft.setPixelSize(max(6, round(t.size * self.z)))
                ft.setBold(t.bold)
                ft.setItalic(t.italic)
                f.setFont(ft)
                f.setForeground(QColor(t.color))
                f.setProperty(PROP, k)
                cur.insertText(t.ch, f)
                self.init[k] = self._sig(f)
        cur.movePosition(QTextCursor.MoveOperation.End)
        self.e.setTextCursor(cur)
        doc.clearUndoRedoStacks()

    @staticmethod
    def _sig(f):
        ft = f.font()
        return (ft.family(), ft.pixelSize(), ft.bold(), ft.italic(), ft.underline(), f.foreground().color().rgb() & 0xFFFFFF)

    def _merge(self, f):
        self.e.mergeCurrentCharFormat(f)
        self.e.setFocus()

    def toggle(self, what):
        c = self.e.currentCharFormat()
        f = QTextCharFormat()
        if what == "bold":
            f.setFontWeight(QFont.Weight.Normal if c.fontWeight() >= 600 else QFont.Weight.Bold)
        elif what == "italic":
            f.setFontItalic(not c.fontItalic())
        else:
            f.setFontUnderline(not c.fontUnderline())
        self._merge(f)

    def set_style(self, family=None, size=None, color=None):
        f = QTextCharFormat()
        if family:
            f.setFontFamilies([qt_family(fonts.family_file(family)) or family])
            f.setProperty(PROP + 1, family)
        if size:
            f.setProperty(QTextFormat.Property.FontPixelSize, int(round(size * self.z)))
            f.setProperty(PROP + 2, float(size))
        if color is not None:
            f.setForeground(QColor.fromRgbF(*color))
        self._merge(f)

    def lost_focus(self, reason):
        if reason in (Qt.FocusReason.MouseFocusReason,) and not self.finished:
            QTimer.singleShot(0, lambda: None)

    def items(self):
        rows = []
        used = set()
        blk = self.e.document().begin()
        first = next((t for t in self.toks if not t.space), None)
        while blk.isValid():
            row = []
            it = blk.begin()
            while not it.atEnd():
                fr = it.fragment()
                f = fr.charFormat()
                idx = f.property(PROP)
                if f.isImageFormat():
                    n = f.toImageFormat().name()
                    for _ in fr.text():
                        k = int(n.split(":")[1])
                        if k not in used:
                            used.add(k)
                            row.append(Item(self.toks[k]))
                else:
                    sig = self._sig(f)
                    for ch in fr.text():
                        ch = " " if ch in "  " else ch
                        k = idx if isinstance(idx, int) and 0 <= idx < len(self.toks) else None
                        if k is not None and k not in used and self.toks[k].ch == ch and self.init.get(k) == sig:
                            used.add(k)
                            row.append(Item(self.toks[k]))
                            continue
                        src = self.toks[k] if k is not None else first
                        if src is not None and src.space:
                            src = next((t for t in reversed(self.toks[:k]) if not t.space), first) if k is not None else first
                        s0 = self.init.get(k)
                        st = src.style() if src is not None else Style(self.style0.family, self.style0.size)
                        if s0 is None or src is None:
                            st = Style(f.property(PROP + 1) or self.style0.family, f.property(PROP + 2) or (src.size if src else self.style0.size),
                                       sig[2], sig[3], sig[4], (QColor(sig[5]).redF(), QColor(sig[5]).greenF(), QColor(sig[5]).blueF())
                                       if src is None else None)
                        else:
                            if f.property(PROP + 1):
                                st.family = f.property(PROP + 1)
                            if f.property(PROP + 2) and sig[1] != s0[1]:
                                st.size = float(f.property(PROP + 2))
                            st.bold, st.italic, st.underline = sig[2], sig[3], sig[4]
                            if sig[5] != s0[5]:
                                c = QColor(sig[5])
                                st.color = (c.redF(), c.greenF(), c.blueF())
                        row.append(Item(None, ch, st, src))
                it += 1
            rows.append(row)
            blk = blk.next()
        # các ký tự mới liền nhau, cùng font gốc → dùng chung token nguồn để ghi thành một cụm
        for row in rows:
            p = None
            for x in row:
                if x.tok is None:
                    if p is not None and p.tok is None and p.src is not None and x.src is not None and \
                            (p.src.font, p.src.color, p.src.y, p.src.size) == (x.src.font, x.src.color, x.src.y, x.src.size):
                        x.src = p.src
                p = x
        while len(rows) > 1 and not rows[-1]:
            rows.pop()
        return rows

    def changed(self, rows):
        if self.para is None:
            return any(x.ch.strip() for r in rows for x in r)
        old = [[t for t in r.toks] for r in self.para.rows]
        return [[x.tok for x in r] for r in rows] != old

    def commit(self):
        if self.finished:
            return
        self.finished = True
        rows = self.items()
        res = rows if self.changed(rows) else None
        self.hide()
        self.done.emit(res)
        self.deleteLater()

    def cancel(self):
        if self.finished:
            return
        self.finished = True
        self.hide()
        self.done.emit(None)
        self.deleteLater()
